from contextlib import nullcontext
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import (
    delete,
    func,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.database import fetch_page
from tasksnipper_api.features.organizations.models import (
    IdempotencyKeyConflict,
    Organization,
    OrganizationCreate,
)
from tasksnipper_api.tables.organizations import (
    ORGANIZATION_IDS,
    OrganizationCreateRequestRow,
    OrganizationRow,
)


class OrganizationRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine)

    async def list(
        self, *, page: int, page_size: int, account_id: int | None = None
    ) -> tuple[list[Organization], bool]:
        query = select(OrganizationRow).order_by(OrganizationRow.title, OrganizationRow.id)
        if account_id is not None:
            query = query.where(
                text("""
                EXISTS (
                    SELECT 1 FROM users u JOIN auth_accounts a ON a.id = u.account_id
                    WHERE u.organization_id = organizations.id AND u.account_id = :account
                      AND u.access_revoked_at IS NULL AND a.disabled_at IS NULL
                )
            """)
            ).params(account=account_id)
        async with self._sessions() as session:
            organizations, has_next = await fetch_page(
                session, query, page=page, page_size=page_size
            )
            items = [
                Organization(
                    id=organization.id,
                    title=organization.title,
                    created_at=organization.created_at,
                    updated_at=organization.updated_at,
                )
                for organization in organizations
            ]
            return items, has_next

    async def create(
        self,
        data: OrganizationCreate,
        *,
        idempotency_key: UUID | None = None,
        account_id: int | None = None,
        session: AsyncSession | None = None,
    ) -> Organization:
        if idempotency_key is not None and account_id is not None:
            idempotency_key = uuid5(
                NAMESPACE_URL, f"tasksnipper:organization:{account_id}:{idempotency_key}"
            )
        query = insert(OrganizationRow).values(title=data.title)
        async with self._sessions.begin() if session is None else nullcontext(session) as session:
            if idempotency_key is not None:
                claim = (
                    pg_insert(OrganizationCreateRequestRow)
                    .values(
                        idempotency_key=idempotency_key,
                        organization_id=ORGANIZATION_IDS.next_value(),
                        title=data.title,
                    )
                    .on_conflict_do_nothing(
                        index_elements=[OrganizationCreateRequestRow.idempotency_key]
                    )
                    .returning(OrganizationCreateRequestRow)
                )
                claimed = await session.scalar(claim)
                if claimed is None:
                    saved = (
                        await session.scalars(
                            select(OrganizationCreateRequestRow).where(
                                OrganizationCreateRequestRow.idempotency_key == idempotency_key
                            )
                        )
                    ).one()
                    if saved.title != data.title:
                        raise IdempotencyKeyConflict
                    return Organization(
                        id=saved.organization_id,
                        title=saved.title,
                        created_at=saved.created_at,
                        updated_at=saved.created_at,
                    )
                query = query.values(
                    id=claimed.organization_id,
                    created_at=claimed.created_at,
                    updated_at=claimed.created_at,
                )

            result = await session.scalars(query.returning(OrganizationRow))
            row = result.one()
            if account_id is not None:
                await add_organization_owner(session, row.id, account_id)
            return Organization(
                id=row.id,
                title=row.title,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )

    async def lock(
        self, organization_id: int, *, session: AsyncSession, for_write: bool = False
    ) -> bool:
        query = (
            select(OrganizationRow.id)
            .where(OrganizationRow.id == organization_id)
            .with_for_update(read=not for_write, key_share=True)
        )
        return await session.scalar(query) is not None

    async def get(
        self, organization_id: int, *, session: AsyncSession | None = None
    ) -> Organization | None:
        if session is None:
            async with self._sessions() as owned_session:
                return await self.get(organization_id, session=owned_session)
        row = await session.get(OrganizationRow, organization_id)
        if row is None:
            return None
        return Organization(
            id=row.id,
            title=row.title,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def update(self, organization_id: int, data: OrganizationCreate) -> Organization | None:
        async with self._sessions.begin() as session:
            result = await session.scalars(
                update(OrganizationRow)
                .where(OrganizationRow.id == organization_id)
                .values(title=data.title, updated_at=func.now())
                .returning(OrganizationRow)
            )
            row = result.one_or_none()
            if row is None:
                return None
            return Organization(
                id=row.id,
                title=row.title,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )

    async def delete(self, organization_id: int) -> bool:
        async with self._sessions.begin() as session:
            result = await session.scalars(
                delete(OrganizationRow)
                .where(OrganizationRow.id == organization_id)
                .returning(OrganizationRow.id)
            )
            return result.first() is not None


async def add_organization_owner(
    session: AsyncSession, organization_id: int, account_id: int
) -> None:
    added = await session.scalar(
        text("""
        INSERT INTO users (organization_id, account_id, name, email, account_type, roles)
        SELECT :org, a.id, split_part(e.email, '@', 1), e.email, 'person', '["admin"]'::jsonb
        FROM auth_accounts a JOIN auth_account_emails e ON e.account_id = a.id
        WHERE a.id = :account AND a.disabled_at IS NULL
          AND e.verified_at IS NOT NULL AND e.retired_at IS NULL
        ORDER BY e.id LIMIT 1 RETURNING id
    """),
        {"org": organization_id, "account": account_id},
    )
    if added is None:
        raise PermissionError("An active verified email is required to create a workspace")
