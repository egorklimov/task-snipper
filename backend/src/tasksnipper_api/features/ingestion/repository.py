from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.features.ingestion.events import (
    IMPORT_EVENTS_CHANNEL,
    IMPORT_UPDATED,
    ImportEvent,
)
from tasksnipper_api.features.organizations.models import OrganizationCreate
from tasksnipper_api.features.organizations.service import OrganizationService
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.generated import models as api
from tasksnipper_api.outbox import record_event
from tasksnipper_api.tables.ingestion import ImportRow
from tasksnipper_api.temporal_dispatcher import TemporalJob

Status = api.IngestionImportStatus
Phase = api.IngestionImportPhase
INITIAL_COUNTS = {"users": 0, "projects": 0, "issues": 0, "issueProjectsCompleted": 0}


class IdempotencyConflict(ValueError):
    pass


class InvalidProjectMapping(ValueError):
    pass


class ImportRepository:
    def __init__(
        self, engine: AsyncEngine, organizations: OrganizationService, projects: ProjectService
    ) -> None:
        self.sessions = async_sessionmaker(engine)
        self.organizations = organizations
        self.projects = projects

    async def create(
        self,
        request: api.IngestionImportCreate,
        key: UUID | None,
        *,
        account_id: int | None = None,
    ) -> int:
        if account_id is not None and key is not None:
            key = uuid5(NAMESPACE_URL, f"tasksnipper:ingestion:{account_id}:{key}")
        destination = request.destination.root
        mappings: list[api.IngestionProjectMapping] = []
        if isinstance(destination, api.IngestionExistingOrganization):
            mappings = sorted(
                destination.project_mappings or [], key=lambda item: item.source_project_id
            )
            _validate_distinct_projects(mappings)
            destination = destination.model_copy(update={"project_mappings": mappings or None})
        payload: dict[str, object] = {
            "source": request.source.model_dump(mode="json", by_alias=True),
            "destination": destination.model_dump(mode="json", by_alias=True, exclude_none=True),
        }
        existing = select(ImportRow).where(ImportRow.idempotency_key == key)
        async with self.sessions.begin() as session:
            if key is not None and (row := await session.scalar(existing)) is not None:
                return _replay(row, payload)
            organization_id = None
            if isinstance(destination, api.IngestionExistingOrganization):
                organization_id = destination.organization_id
                if not await self.organizations.lock(organization_id, session=session):
                    raise LookupError("Destination organization not found")
                await validate_project_targets(self.projects, session, organization_id, mappings)
            statement = (
                pg_insert(ImportRow)
                .values(
                    request=payload,
                    source_organization_name=request.source_organization_name,
                    idempotency_key=key,
                    organization_id=organization_id,
                    requested_by_account_id=account_id,
                    counts=INITIAL_COUNTS,
                )
                .on_conflict_do_nothing(index_elements=["idempotency_key"])
                .returning(ImportRow.id)
            )
            if (inserted := await session.scalar(statement)) is not None:
                return inserted
            return _replay((await session.scalars(existing)).one(), payload)

    async def get(self, import_id: int, *, account_id: int | None = None) -> api.IngestionImport:
        async with self.sessions() as session:
            row = await session.get(ImportRow, import_id)
            if row is None:
                raise LookupError("Import not found")
            if account_id is not None:
                if row.organization_id is None and account_id != row.requested_by_account_id:
                    raise LookupError("Import not found")
                try:
                    await self._assert_admin(session, account_id, row.organization_id)
                except PermissionError as error:
                    raise LookupError("Import not found") from error
            destination = (
                await self.organizations.get_organization(row.organization_id, session=session)
                if row.organization_id is not None
                else None
            )
            return api.IngestionImport.model_validate(
                {
                    **row.request,
                    "importId": row.id,
                    "status": row.status,
                    "phase": row.phase,
                    "counts": INITIAL_COUNTS | row.counts,
                    "organizationId": row.organization_id,
                    "sourceOrganizationName": row.source_organization_name,
                    "destinationOrganizationName": destination.title if destination else None,
                    "failureReason": row.failure_reason,
                    "createdAt": row.created_at,
                    "updatedAt": row.updated_at,
                }
            )

    async def dispatch_next(self, publish: Callable[[TemporalJob], Awaitable[None]]) -> bool:
        async with self.sessions.begin() as session:
            row = await session.scalar(
                select(ImportRow)
                .where(ImportRow.dispatched_at.is_(None))
                .order_by(ImportRow.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if row is None:
                return False
            await publish(TemporalJob(row.id, _workflow_id(row)))
            row.dispatched_at = datetime.now(UTC)
        return True

    async def owns_workflow(self, import_id: int, workflow_id: str) -> bool:
        async with self.sessions() as session:
            row = await session.get(ImportRow, import_id)
            return row is not None and _workflow_id(row) == workflow_id

    async def prepare(self, import_id: int, source_name: str) -> None:
        async with self.sessions.begin() as session:
            row = await self._required(session, import_id)
            if row.status in (Status.succeeded, Status.failed):
                return
            if row.requested_by_account_id is not None:
                await self._assert_admin(session, row.requested_by_account_id, row.organization_id)
            row.source_organization_name = source_name
            request = api.IngestionImportCreate.model_validate(row.request)
            if row.organization_id is None:
                if isinstance(request.destination.root, api.IngestionExistingOrganization):
                    raise LookupError("Destination organization was deleted")
                organization = await self.organizations.create_organization(
                    OrganizationCreate(title=request.destination.root.name or source_name),
                    account_id=row.requested_by_account_id,
                    session=session,
                )
                row.organization_id = organization.id
            if row.phase in (Phase.queued, Phase.organization):
                await self._change(session, row, Status.running, Phase.organization)

    async def progress(
        self,
        import_id: int,
        phase: Phase,
        counts: dict[str, int] | None = None,
    ) -> None:
        async with self.sessions.begin() as session:
            row = await self._required(session, import_id)
            if row.status in (Status.succeeded, Status.failed):
                return
            if row.requested_by_account_id is not None:
                await self._assert_admin(session, row.requested_by_account_id, row.organization_id)
            phases = list(Phase)
            if phases.index(phase) < phases.index(Phase(row.phase)):
                return
            status = Status.succeeded if phase == Phase.finished else Status.running
            await self._change(session, row, status, phase, counts)

    async def fail(self, import_id: int, reason: str) -> None:
        async with self.sessions.begin() as session:
            row = await self._required(session, import_id)
            if row.status in (Status.succeeded, Status.failed):
                return
            row.failure_reason = reason
            await self._change(session, row, Status.failed, Phase(row.phase))

    async def ensure_actor_active(self, import_id: int) -> None:
        async with self.sessions() as session:
            row = await session.get(ImportRow, import_id)
            if row is None:
                raise LookupError("Import not found")
            if row.requested_by_account_id is not None:
                await self._assert_admin(session, row.requested_by_account_id, row.organization_id)

    @staticmethod
    async def _assert_admin(
        session: AsyncSession, account_id: int, organization_id: int | None
    ) -> None:
        if (
            await session.scalar(
                text("""
            SELECT a.id FROM auth_accounts a WHERE a.id = :account AND a.disabled_at IS NULL
              AND (CAST(:org AS bigint) IS NULL OR EXISTS (
                  SELECT 1 FROM users u WHERE u.account_id = a.id AND u.organization_id = :org
                    AND u.access_revoked_at IS NULL AND u.roles @> '["admin"]'::jsonb
              ))
        """),
                {"account": account_id, "org": organization_id},
            )
            is None
        ):
            raise PermissionError("Import initiator no longer has administrator access")

    async def _required(self, session: AsyncSession, import_id: int) -> ImportRow:
        row = await session.get(ImportRow, import_id, with_for_update=True)
        if row is None:
            raise LookupError("Import not found")
        return row

    async def _change(
        self,
        session: AsyncSession,
        row: ImportRow,
        status: Status,
        phase: Phase,
        counts: dict[str, int] | None = None,
    ) -> None:
        current = INITIAL_COUNTS | row.counts
        # A retried activity may process previously committed pages again.
        updated = current | {key: max(value, current[key]) for key, value in (counts or {}).items()}
        if row.status == status and row.phase == phase and current == updated:
            return
        row.counts = updated
        row.status = status.value
        row.phase = phase.value
        row.updated_at = datetime.now(UTC)
        event = ImportEvent(
            event_id=uuid4(),
            event_type=IMPORT_UPDATED,
            occurred_at=row.updated_at,
            import_id=row.id,
            status=status,
            phase=phase,
            counts=api.IngestionImportCounts.model_validate(updated),
        )
        await record_event(
            session,
            event_id=event.event_id,
            event_type=event.event_type,
            occurred_at=event.occurred_at,
            payload=event.model_dump_json(by_alias=True),
            channel=IMPORT_EVENTS_CHANNEL,
        )


def _workflow_id(row: ImportRow) -> str:
    prefix = f"ingestion-{row.id}"
    return f"{prefix}-{row.workflow_token}" if row.workflow_token else prefix


def _validate_distinct_projects(mappings: Sequence[api.IngestionProjectMapping]) -> None:
    if len({item.source_project_id for item in mappings}) != len(mappings):
        raise InvalidProjectMapping("A source project can be mapped only once")
    if len({item.target_project_id for item in mappings}) != len(mappings):
        raise InvalidProjectMapping("A destination project can be selected only once")


async def validate_project_targets(
    projects: ProjectService,
    session: AsyncSession,
    organization_id: int,
    mappings: Sequence[api.IngestionProjectMapping],
) -> None:
    if not mappings:
        return
    target_ids = {item.target_project_id for item in mappings}
    found = await projects.find_ids_in_organization(
        organization_id, target_ids, session=session, lock=True
    )
    if found != target_ids:
        raise InvalidProjectMapping(
            "Every target project must belong to the destination organization"
        )


def _replay(row: ImportRow, payload: dict[str, object]) -> int:
    if row.request != payload:
        raise IdempotencyConflict("Idempotency-Key has already been used with a different import")
    return row.id
