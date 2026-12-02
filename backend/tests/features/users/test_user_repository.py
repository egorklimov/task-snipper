import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from tasksnipper_api.features.users.repository import PostgresUserRepository


def test_get_checks_user_id_and_access_for_linked_accounts(postgres: PostgresContainer) -> None:
    async def verify() -> None:
        engine = create_async_engine(postgres.get_connection_url())
        try:
            # Given profiles with active, revoked, and disabled accounts
            async with engine.begin() as connection:
                org_id = await connection.scalar(
                    text("INSERT INTO organizations (title) VALUES ('User lookup') RETURNING id")
                )
                user_ids = []
                for access in ("active", "other", "revoked", "disabled"):
                    account_id = await connection.scalar(
                        text("""
                            INSERT INTO auth_accounts (disabled_at)
                            VALUES (CASE WHEN :access = 'disabled' THEN now() END)
                            RETURNING id
                        """),
                        {"access": access},
                    )
                    user_id = await connection.scalar(
                        text("""
                            INSERT INTO users (organization_id, account_id, name, email,
                                               account_type, access_revoked_at)
                            VALUES (:org_id, :account_id, :name, :email, 'person',
                                    CASE WHEN :name = 'revoked' THEN now() END)
                            RETURNING id
                        """),
                        {
                            "org_id": org_id,
                            "account_id": account_id,
                            "name": access,
                            "email": f"{access}@user-lookup.example",
                        },
                    )
                    assert user_id is not None
                    user_ids.append(user_id)

            active, other, revoked, disabled = user_ids
            repository = PostgresUserRepository(engine)
            # When profiles are looked up by ID
            for user_id in (active, other):
                user = await repository.get(user_id)
                # Then the active profile matching the ID is returned
                assert user is not None
                assert user.id == user_id

            # Then revoked, disabled, and unknown profiles stay hidden
            for user_id in (revoked, disabled, -1):
                assert await repository.get(user_id) is None
        finally:
            await engine.dispose()

    asyncio.run(verify())
