from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import BigInteger, cast, func, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.access import VISIBLE_ISSUES, Workspace
from tasksnipper_api.database import fetch_page
from tasksnipper_api.features.issues.models import (
    ImportedIssue,
    Issue,
    IssueConflict,
    IssueCreate,
    IssueUpdate,
    ProjectIssueProgress,
)
from tasksnipper_api.features.issues.search.queue import enqueue_embedding
from tasksnipper_api.features.issues.tagging.jobs import enqueue_tagging
from tasksnipper_api.features.issues.updates.publisher import issue_audience, record_issue_event
from tasksnipper_api.tables.issues import IssueRow

_VISIBLE_ISSUE = text(f"SELECT i.* {VISIBLE_ISSUES} AND i.id = :issue_id")
_PROJECT_COUNTS = text(f"""
    SELECT i.status, count(*) AS issue_count
    {VISIBLE_ISSUES}
    GROUP BY i.status ORDER BY i.status
""")
_PROJECT_RECENT = text(f"""
    SELECT i.* {VISIBLE_ISSUES}
    ORDER BY i.updated_at DESC, i.id DESC LIMIT 5
""")


class IssueRepository:
    def __init__(self, engine: AsyncEngine, *, embedding_model: str | None = None) -> None:
        self._sessions = async_sessionmaker(engine)
        self._embedding_model = embedding_model

    async def list(
        self,
        *,
        project_id: int,
        title: str | None,
        page: int,
        page_size: int,
        workspace: Workspace | None = None,
    ) -> tuple[list[Issue], bool]:
        query = (
            select(IssueRow)
            .where(IssueRow.project_id == project_id)
            .order_by(IssueRow.title, IssueRow.id)
        )
        if workspace is not None:
            query = query.where(IssueRow.id.in_(text(f"SELECT i.id {VISIBLE_ISSUES}"))).params(
                **workspace.params()
            )
        if title:
            query = query.where(IssueRow.title.icontains(title, autoescape=True))
        async with self._sessions() as session:
            rows, has_next = await fetch_page(session, query, page=page, page_size=page_size)
            return [_to_issue(row) for row in rows], has_next

    async def get(self, issue_id: int, *, workspace: Workspace | None = None) -> Issue | None:
        async with self._sessions() as session:
            if workspace is None:
                row = await session.get(IssueRow, issue_id)
            else:
                row = await session.scalar(
                    select(IssueRow).from_statement(_VISIBLE_ISSUE),
                    workspace.params() | {"issue_id": issue_id},
                )
            return _to_issue(row) if row is not None else None

    async def project_progress(self, workspace: Workspace) -> ProjectIssueProgress:
        async with self._sessions() as session:
            params = workspace.params()
            counts = await session.execute(_PROJECT_COUNTS, params)
            recent = await session.scalars(select(IssueRow).from_statement(_PROJECT_RECENT), params)
            return ProjectIssueProgress(
                counts_by_status={row.status: row.issue_count for row in counts},
                recently_updated=[_to_issue(row) for row in recent],
            )

    async def create(self, data: IssueCreate, *, organization_id: int) -> Issue:
        async with self._sessions.begin() as session:
            return await self.create_in_session(session, data, organization_id=organization_id)

    async def create_in_session(
        self, session: AsyncSession, data: IssueCreate, *, organization_id: int
    ) -> Issue:
        number = await next_issue_number(session, data.project_id, organization_id)
        query = (
            insert(IssueRow)
            .values(
                project_id=data.project_id,
                organization_id=organization_id,
                short_id=str(number),
                created_by=data.creator_id,
                title=data.title,
                description=data.description,
                status="open",
                manual_tags=list(dict.fromkeys(data.tags)),
            )
            .returning(IssueRow)
        )
        try:
            result = await session.scalars(query)
        except IntegrityError as error:
            driver_error = error.orig.__cause__ if error.orig is not None else None
            constraint = getattr(driver_error, "constraint_name", None)
            if constraint == "issues_project_id_organization_id_fkey":
                raise LookupError(f"Project {data.project_id} was not found") from error
            if constraint == "issues_creator_title_description_uidx":
                raise IssueConflict(
                    "An issue with this title and description already exists"
                ) from error
            raise
        row = result.one()
        await self._record_issue_creation(session, row)
        return _to_issue(row)

    async def import_in_session(
        self,
        session: AsyncSession,
        issues: Sequence[ImportedIssue],
        *,
        organization_id: int,
        project_id: int,
    ) -> list[int]:
        number = await next_issue_number(session, project_id, organization_id)
        saved: list[int] = []
        for issue in issues:
            row = await session.get(IssueRow, issue.linked_id) if issue.linked_id else None
            if row is not None and row.project_id == project_id:
                saved.append(row.id)
                continue
            existing = await session.scalar(
                select(IssueRow.id).where(
                    IssueRow.project_id == project_id,
                    IssueRow.created_by == issue.creator_id,
                    IssueRow.title == issue.title,
                    IssueRow.description == issue.description,
                )
            )
            if existing is not None:
                saved.append(existing)
                continue
            row = IssueRow(
                organization_id=organization_id,
                project_id=project_id,
                short_id=str(number),
                title=issue.title,
                description=issue.description,
                status=issue.status,
                created_by=issue.creator_id,
                assignee_id=issue.assignee_id,
                created_at=issue.created_at,
                updated_at=issue.updated_at,
            )
            session.add(row)
            await session.flush()
            await self._record_issue_creation(session, row)
            saved.append(row.id)
            number += 1
        return saved

    async def _record_issue_creation(self, session: AsyncSession, row: IssueRow) -> None:
        await self._enqueue_text_jobs(session, row)
        await record_issue_event(session, row, "issue.created")

    async def update(self, issue_id: int, data: IssueUpdate) -> Issue | None:
        async with self._sessions.begin() as session:
            row = await session.get(IssueRow, issue_id, with_for_update={"key_share": True})
            if row is None:
                return None
            previous_text = (row.title, row.description)
            previous_tags = row.manual_tags
            if data.title is not None:
                row.title = data.title
            if data.description is not None:
                row.description = data.description
            if data.tags is not None:
                row.manual_tags = list(dict.fromkeys(data.tags))
            text_changed = (row.title, row.description) != previous_text
            if text_changed:
                row.text_revision += 1
                row.automatic_tags = []
                await self._enqueue_text_jobs(session, row)
            if text_changed or row.manual_tags != previous_tags:
                row.updated_at = datetime.now(UTC)
                await record_issue_event(session, row, "issue.updated")
            return _to_issue(row)

    async def _enqueue_text_jobs(self, session: AsyncSession, row: IssueRow) -> None:
        await enqueue_tagging(session, row.id, row.project_id, row.text_revision)
        if self._embedding_model is not None:
            await enqueue_embedding(session, row.id, row.text_revision, self._embedding_model)

    async def change_status(self, issue_id: int, status: str) -> Issue | None:
        async with self._sessions.begin() as session:
            result = await session.scalars(
                update(IssueRow)
                .where(IssueRow.id == issue_id)
                .values(status=status, updated_at=func.now())
                .returning(IssueRow)
            )
            row = result.one_or_none()
            if row is None:
                return None
            await record_issue_event(session, row, "issue.updated")
            return _to_issue(row)

    async def delete(self, issue_id: int) -> bool:
        async with self._sessions.begin() as session:
            row = await session.get(IssueRow, issue_id, with_for_update=True)
            if row is None:
                return False
            audience = await issue_audience(session, issue_id)
            await session.delete(row)
            await record_issue_event(session, row, "issue.deleted", audience=audience)
            return True


def _to_issue(row: IssueRow) -> Issue:
    return Issue(
        id=row.id,
        project_id=row.project_id,
        short_id=row.short_id,
        title=row.title,
        description=row.description,
        status=row.status,
        created_at=row.created_at,
        updated_at=row.updated_at,
        manual_tags=tuple(row.manual_tags),
        automatic_tags=tuple(row.automatic_tags),
    )


async def next_issue_number(session: AsyncSession, project_id: int, organization_id: int) -> int:
    # Serialize writers for the same project while allowing foreign key checks.
    project = await session.scalar(
        text("""
        SELECT id FROM projects WHERE id = :project AND organization_id = :organization
        FOR NO KEY UPDATE
    """),
        {"project": project_id, "organization": organization_id},
    )
    if project is None:
        raise LookupError(f"Project {project_id} was not found")
    number = await session.scalar(
        select(func.max(cast(IssueRow.short_id, BigInteger))).where(
            IssueRow.project_id == project_id, IssueRow.short_id.op("~")(r"^[0-9]{1,18}$")
        )
    )
    return (number or 0) + 1
