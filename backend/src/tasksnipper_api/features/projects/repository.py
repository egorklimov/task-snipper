from contextlib import nullcontext
from uuid import UUID

from sqlalchemy import (
    delete,
    func,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.access import PROJECT_SCOPE, Workspace
from tasksnipper_api.database import fetch_page
from tasksnipper_api.features.projects.models import (
    Project,
    ProjectCreate,
    ProjectIdempotencyKeyConflict,
    ProjectOrganizationNotFound,
    ProjectUpdate,
)
from tasksnipper_api.tables.projects import (
    PROJECT_IDS,
    PROJECT_MEMBERS,
    ProjectCreateRequestRow,
    ProjectRow,
)

_VISIBLE_PROJECTS_SQL = f"""
    SELECT p.* FROM projects p
    JOIN users u ON u.id = :user_id AND u.organization_id = p.organization_id
    WHERE {PROJECT_SCOPE}
    AND (CAST(:title AS text) IS NULL OR lower(p.title) = lower(:title))
    ORDER BY p.title, p.id
"""
_VISIBLE_PROJECTS = text(_VISIBLE_PROJECTS_SQL)


class ProjectRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine)

    async def list_for_organization(
        self,
        *,
        organization_id: int,
        page: int,
        page_size: int,
        workspace: Workspace | None = None,
    ) -> tuple[list[Project], bool]:
        if workspace is not None:
            statement = select(ProjectRow).from_statement(
                text(_VISIBLE_PROJECTS_SQL + " LIMIT :limit OFFSET :offset")
            )
            async with self._sessions() as session:
                rows = (
                    await session.scalars(
                        statement,
                        {
                            **workspace.params(),
                            "title": None,
                            "limit": page_size + 1,
                            "offset": (page - 1) * page_size,
                        },
                    )
                ).all()
                return [_to_project(row) for row in rows[:page_size]], len(rows) > page_size
        query = (
            select(ProjectRow)
            .where(ProjectRow.organization_id == organization_id)
            .order_by(ProjectRow.title, ProjectRow.id)
        )
        async with self._sessions() as session:
            rows, has_next = await fetch_page(session, query, page=page, page_size=page_size)
            return [_to_project(row) for row in rows], has_next

    async def list_visible(
        self,
        workspace: Workspace,
        *,
        title: str | None = None,
        session: AsyncSession | None = None,
    ) -> list[Project]:
        query = select(ProjectRow).from_statement(_VISIBLE_PROJECTS)
        async with self._sessions() if session is None else nullcontext(session) as connection:
            rows = await connection.scalars(query, {**workspace.params(), "title": title})
            return [_to_project(row) for row in rows]

    async def get(self, project_id: int) -> Project | None:
        async with self._sessions() as session:
            row = await session.get(ProjectRow, project_id)
            return _to_project(row) if row is not None else None

    async def find_ids_in_organization(
        self,
        organization_id: int,
        project_ids: set[int],
        *,
        session: AsyncSession,
        lock: bool = False,
    ) -> set[int]:
        query = (
            select(ProjectRow.id)
            .where(ProjectRow.organization_id == organization_id, ProjectRow.id.in_(project_ids))
            .order_by(ProjectRow.id)
        )
        if lock:
            query = query.with_for_update(read=True, key_share=True)
        return set(await session.scalars(query))

    async def add_members(
        self,
        organization_id: int,
        project_id: int,
        member_ids: set[int],
        *,
        session: AsyncSession,
    ) -> None:
        if not member_ids:
            return
        await session.execute(
            pg_insert(PROJECT_MEMBERS)
            .values(
                [
                    {
                        "project_id": project_id,
                        "user_id": member_id,
                        "organization_id": organization_id,
                    }
                    for member_id in sorted(member_ids)
                ]
            )
            .on_conflict_do_nothing(index_elements=["project_id", "user_id"])
        )

    async def create(
        self,
        data: ProjectCreate,
        *,
        idempotency_key: UUID | None = None,
        session: AsyncSession | None = None,
    ) -> Project:
        allowed_tags = list(dict.fromkeys(data.allowed_tags))
        query = insert(ProjectRow).values(
            organization_id=data.organization_id,
            title=data.title,
            description=data.description,
            allowed_tags=allowed_tags,
        )
        async with self._sessions.begin() if session is None else nullcontext(session) as session:
            if idempotency_key is not None:
                claim = (
                    pg_insert(ProjectCreateRequestRow)
                    .values(
                        idempotency_key=idempotency_key,
                        project_id=PROJECT_IDS.next_value(),
                        organization_id=data.organization_id,
                        title=data.title,
                        description=data.description,
                        allowed_tags=allowed_tags,
                    )
                    .on_conflict_do_nothing(
                        index_elements=[ProjectCreateRequestRow.idempotency_key]
                    )
                    .returning(ProjectCreateRequestRow)
                )
                claimed = await session.scalar(claim)
                if claimed is None:
                    saved = (
                        await session.scalars(
                            select(ProjectCreateRequestRow).where(
                                ProjectCreateRequestRow.idempotency_key == idempotency_key
                            )
                        )
                    ).one()
                    if (
                        saved.organization_id,
                        saved.title,
                        saved.description,
                        saved.allowed_tags,
                    ) != (
                        data.organization_id,
                        data.title,
                        data.description,
                        allowed_tags,
                    ):
                        raise ProjectIdempotencyKeyConflict
                    return Project(
                        id=saved.project_id,
                        organization_id=saved.organization_id,
                        title=saved.title,
                        description=saved.description,
                        created_at=saved.created_at,
                        updated_at=saved.created_at,
                        allowed_tags=tuple(saved.allowed_tags),
                    )
                query = query.values(
                    id=claimed.project_id,
                    created_at=claimed.created_at,
                    updated_at=claimed.created_at,
                )

            try:
                result = await session.scalars(query.returning(ProjectRow))
            except IntegrityError as error:
                driver_error = error.orig.__cause__ if error.orig is not None else None
                if (
                    getattr(driver_error, "constraint_name", None)
                    == "projects_organization_id_fkey"
                ):
                    raise ProjectOrganizationNotFound from error
                raise
            return _to_project(result.one())

    async def update(self, project_id: int, data: ProjectUpdate) -> Project | None:
        values = {
            key: value
            for key, value in {
                "title": data.title,
                "description": data.description,
                "allowed_tags": list(dict.fromkeys(data.allowed_tags))
                if data.allowed_tags is not None
                else None,
            }.items()
            if value is not None
        }
        if not values:
            return await self.get(project_id)

        async with self._sessions.begin() as session:
            result = await session.scalars(
                update(ProjectRow)
                .where(ProjectRow.id == project_id)
                .values(**values, updated_at=func.now())
                .returning(ProjectRow)
            )
            row = result.one_or_none()
            return _to_project(row) if row is not None else None

    async def delete(self, project_id: int) -> bool:
        async with self._sessions.begin() as session:
            result = await session.scalars(
                delete(ProjectRow).where(ProjectRow.id == project_id).returning(ProjectRow.id)
            )
            return result.first() is not None


def _to_project(row: ProjectRow) -> Project:
    return Project(
        id=row.id,
        organization_id=row.organization_id,
        title=row.title,
        description=row.description,
        created_at=row.created_at,
        updated_at=row.updated_at,
        allowed_tags=tuple(row.allowed_tags),
    )
