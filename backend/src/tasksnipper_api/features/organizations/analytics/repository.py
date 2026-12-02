from collections.abc import AsyncGenerator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

from opentelemetry.trace import SpanKind
from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.database import fetch_page
from tasksnipper_api.features.organizations.analytics.events import (
    REPORT_EVENTS_CHANNEL,
    ReportReadyEvent,
)
from tasksnipper_api.generated import models as api
from tasksnipper_api.observability.telemetry import (
    trace_carrier,
    trace_context,
    tracer,
)
from tasksnipper_api.outbox import record_event
from tasksnipper_api.tables.organizations import OrganizationRow, ReportRow
from tasksnipper_api.tables.projects import ProjectRow


class ReportKeyConflict(ValueError):
    pass


type PublishReport = Callable[[str, int, dict[str, str]], Awaitable[None]]


class AnalyticsRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine)

    async def organization_exists(self, organization_id: int) -> bool:
        async with self._sessions() as session:
            return (
                await session.scalar(
                    select(OrganizationRow.id).where(OrganizationRow.id == organization_id)
                )
                is not None
            )

    async def create(
        self,
        organization_id: int,
        report_type: api.OrganizationAnalyticsReportType,
        filters: api.OrganizationAnalyticsReportCreate,
        key: UUID | None,
        *,
        account_id: int | None = None,
    ) -> int:
        payload = filters.model_dump(mode="json", by_alias=True, exclude_none=True)
        existing = select(ReportRow).where(
            ReportRow.organization_id == organization_id, ReportRow.idempotency_key == key
        )
        async with self._sessions.begin() as session:
            organization = select(OrganizationRow.id).where(OrganizationRow.id == organization_id)
            if (
                await session.scalar(organization.with_for_update(read=True, key_share=True))
                is None
            ):
                raise LookupError("Organization not found")
            if key is not None and (row := await session.scalar(existing)) is not None:
                return _replay(row, payload)
            if filters.project_ids:
                ids = [item.root for item in filters.project_ids]
                projects = select(ProjectRow.id).where(
                    ProjectRow.organization_id == organization_id, ProjectRow.id.in_(ids)
                )
                if len((await session.scalars(projects)).all()) != len(ids):
                    raise LookupError("Selected project not found in this organization")

            statement = (
                pg_insert(ReportRow)
                .values(
                    organization_id=organization_id,
                    idempotency_key=key,
                    requested_by_account_id=account_id,
                    report_type=report_type.value,
                    filters=payload,
                    trace_context=trace_carrier(),
                )
                .on_conflict_do_nothing(index_elements=["organization_id", "idempotency_key"])
                .returning(ReportRow.id)
            )
            inserted = await session.scalar(statement)
            if inserted is not None:
                return inserted
            return _replay((await session.scalars(existing)).one(), payload)

    async def list(
        self, organization_id: int, *, page: int, page_size: int
    ) -> tuple[Sequence[api.OrganizationAnalyticsReportSummary], bool]:
        query = (
            select(ReportRow)
            .where(ReportRow.organization_id == organization_id)
            .order_by(ReportRow.created_at.desc(), ReportRow.id.desc())
        )
        async with self._sessions() as session:
            rows, has_next = await fetch_page(session, query, page=page, page_size=page_size)
            return [_summary(row) for row in rows], has_next

    async def get(
        self, organization_id: int, report_id: int
    ) -> api.OrganizationAnalyticsReport | None:
        async with self._sessions() as session:
            row = await session.scalar(
                select(ReportRow).where(
                    ReportRow.organization_id == organization_id, ReportRow.id == report_id
                )
            )
            if row is None:
                return None
            data = _summary(row).model_dump(by_alias=True, exclude_none=True)
            if row.result is not None:
                data["result"] = row.result
            if row.failure_reason is not None:
                data["failureReason"] = row.failure_reason
            return api.OrganizationAnalyticsReport.model_validate(data)

    async def dispatch_next(self, publish: PublishReport) -> bool:
        async with self._sessions.begin() as session:
            row = await session.scalar(
                select(ReportRow)
                .where(ReportRow.dispatched_at.is_(None))
                .order_by(ReportRow.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if row is None:
                return False
            with tracer.start_as_current_span(
                "analytics publish",
                context=trace_context(row.trace_context),
                kind=SpanKind.PRODUCER,
                attributes={
                    "messaging.destination.name": "analytics",
                    "messaging.operation.type": "send",
                    "tasksnipper.analytics.report.id": row.id,
                },
                record_exception=False,
            ):
                await publish(row.report_type, row.id, trace_carrier())
            row.dispatched_at = datetime.now(UTC)
        return True

    @asynccontextmanager
    async def running_report(
        self, report_id: int, report_type: api.OrganizationAnalyticsReportType
    ) -> AsyncGenerator[tuple[AsyncSession, ReportRow] | None]:
        async with self._sessions.begin() as session:
            await session.execute(
                update(ReportRow)
                .where(
                    ReportRow.id == report_id,
                    ReportRow.report_type == report_type.value,
                    ReportRow.status == "queued",
                )
                .values(status="running")
            )
        async with self._sessions.begin() as session:
            row = await session.get(ReportRow, report_id, with_for_update=True)
            if row is None or row.report_type != report_type.value or row.status != "running":
                yield None
            else:
                yield session, row

    async def requester_can_run(self, session: AsyncSession, row: ReportRow) -> bool:
        if row.requested_by_account_id is None:
            return True
        active = await session.scalar(
            text("""
            SELECT 1 FROM users u JOIN auth_accounts a ON a.id = u.account_id
            WHERE a.id = :account AND a.disabled_at IS NULL
              AND u.organization_id = :org AND u.access_revoked_at IS NULL
              AND u.roles @> '["admin"]'::jsonb
            FOR SHARE OF u, a
            """),
            {"account": row.requested_by_account_id, "org": row.organization_id},
        )
        return active is not None

    async def save_result(
        self, session: AsyncSession, row: ReportRow, result: dict[str, object]
    ) -> None:
        row.result = result
        row.status = "succeeded"
        event = ReportReadyEvent(
            event_id=uuid4(),
            occurred_at=datetime.now(UTC),
            organization_id=row.organization_id,
            report_id=row.id,
        )
        await record_event(
            session,
            event_id=event.event_id,
            event_type=event.event_type,
            occurred_at=event.occurred_at,
            payload=event.model_dump_json(by_alias=True),
            channel=REPORT_EVENTS_CHANNEL,
        )

    async def fail(self, report_id: int) -> None:
        async with self._sessions.begin() as session:
            await session.execute(
                update(ReportRow)
                .where(ReportRow.id == report_id, ReportRow.status.in_(("queued", "running")))
                .values(status="failed", failure_reason="Report generation failed. Try again.")
            )


def _summary(row: ReportRow) -> api.OrganizationAnalyticsReportSummary:
    return api.OrganizationAnalyticsReportSummary.model_validate(
        {
            "reportId": row.id,
            "reportType": row.report_type,
            "status": row.status,
            "createdAt": row.created_at,
            "filters": row.filters,
        }
    )


def _replay(row: ReportRow, filters: dict[str, object]) -> int:
    if row.filters != filters:
        raise ReportKeyConflict(
            "Idempotency-Key has already been used for different report filters"
        )
    return row.id
