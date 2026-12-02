from uuid import UUID

from sqlalchemy import func, insert, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.features.users.models import User, UserCreate
from tasksnipper_api.tables.users import USER_IDS, UserCreateRequestRow, UserRow


class PostgresUserRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine)

    async def get(self, user_id: int) -> User | None:
        async with self._sessions() as session:
            row = await session.scalar(
                select(UserRow).where(
                    UserRow.id == user_id,
                    UserRow.access_revoked_at.is_(None),
                    text("""
                    (users.account_id IS NULL OR EXISTS (
                        SELECT 1 FROM auth_accounts a
                        WHERE a.id = users.account_id AND a.disabled_at IS NULL
                    ))
                """),
                )
            )
            return _to_user(row) if row is not None else None

    async def find_by_email(self, organization_id: int, email: str) -> User | None:
        async with self._sessions() as session:
            row = (
                await session.scalars(
                    select(UserRow).where(
                        UserRow.organization_id == organization_id, UserRow.email == email
                    )
                )
            ).one_or_none()
            return _to_user(row) if row is not None else None

    async def import_person(
        self,
        organization_id: int,
        *,
        name: str,
        email: str,
        linked_id: int | None,
        session: AsyncSession,
    ) -> int:
        if (
            linked_id is not None
            and await session.scalar(
                select(UserRow.id).where(
                    UserRow.id == linked_id, UserRow.organization_id == organization_id
                )
            )
            is not None
        ):
            return linked_id
        email = email.casefold()
        query = (
            select(UserRow.id)
            .where(UserRow.organization_id == organization_id, func.lower(UserRow.email) == email)
            .order_by(UserRow.id)
            .limit(1)
        )
        if (user_id := await session.scalar(query)) is not None:
            return user_id
        inserted = await session.scalar(
            pg_insert(UserRow)
            .values(
                organization_id=organization_id,
                name=name,
                email=email,
                account_type="person",
                roles=[],
            )
            .on_conflict_do_nothing(index_elements=["organization_id", "email"])
            .returning(UserRow.id)
        )
        return inserted if inserted is not None else (await session.scalars(query)).one()

    async def create(self, user: UserCreate, *, idempotency_key: UUID | None = None) -> User:
        async with self._sessions.begin() as session:
            values = dict(
                organization_id=user.organization_id,
                name=user.name,
                email=user.email,
                avatar_url=user.avatar_url,
                account_type=user.account_type,
                roles=list(user.roles),
            )
            query = insert(UserRow).values(**values)
            if idempotency_key is not None:
                claim = (
                    pg_insert(UserCreateRequestRow)
                    .values(
                        idempotency_key=idempotency_key, user_id=USER_IDS.next_value(), **values
                    )
                    .on_conflict_do_nothing(index_elements=[UserCreateRequestRow.idempotency_key])
                    .returning(UserCreateRequestRow.user_id)
                )
                user_id = await session.scalar(claim)
                if user_id is None:
                    saved = (
                        await session.scalars(
                            select(UserCreateRequestRow).where(
                                UserCreateRequestRow.idempotency_key == idempotency_key
                            )
                        )
                    ).one()
                    if any(getattr(saved, field) != value for field, value in values.items()):
                        raise UserIdempotencyKeyConflict
                    return User(
                        id=saved.user_id,
                        organization_id=saved.organization_id,
                        name=saved.name,
                        email=saved.email,
                        avatar_url=saved.avatar_url,
                        account_type=saved.account_type,
                        roles=tuple(saved.roles),
                    )
                query = query.values(id=user_id)

            result = await session.scalars(query.returning(UserRow))
            return _to_user(result.one())


class UserIdempotencyKeyConflict(Exception):
    """A user creation key was reused with a different payload."""


def _to_user(row: UserRow) -> User:
    return User(
        id=row.id,
        organization_id=row.organization_id,
        name=row.name,
        email=row.email,
        avatar_url=row.avatar_url,
        account_type=row.account_type,
        roles=tuple(row.roles),
    )
