from typing import cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from tasksnipper_api.features.auth.models import InvalidCredentials


class SessionRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def account_for_session(self, token: bytes) -> int | None:
        async with self.engine.connect() as conn:
            value = await conn.scalar(
                text("""
                SELECT a.id FROM auth_sessions s JOIN auth_accounts a ON a.id = s.account_id
                WHERE s.token_hash = :token AND s.revoked_at IS NULL
                  AND s.expires_at > clock_timestamp() AND a.disabled_at IS NULL
            """),
                {"token": token},
            )
        return cast("int | None", value)

    async def create_session(self, account_id: int, token: bytes, ttl: int) -> None:
        async with self.engine.begin() as conn:
            await insert_session(conn, account_id, token, ttl)

    async def revoke_session(self, token: bytes) -> None:
        async with self.engine.begin() as conn:
            await conn.execute(
                text("""
                UPDATE auth_sessions SET revoked_at = clock_timestamp()
                WHERE token_hash = :token AND revoked_at IS NULL
            """),
                {"token": token},
            )


async def insert_session(conn: AsyncConnection, account_id: int, token: bytes, ttl: int) -> None:
    saved = await conn.scalar(
        text("""
        INSERT INTO auth_sessions (token_hash, account_id, expires_at)
        SELECT :token, id, clock_timestamp() + :ttl * interval '1 second'
        FROM auth_accounts WHERE id = :account_id AND disabled_at IS NULL
        RETURNING account_id
    """),
        {"account_id": account_id, "token": token, "ttl": ttl},
    )
    if saved is None:
        raise InvalidCredentials("Account is unavailable")


async def revoke_account_sessions(conn: AsyncConnection, account_id: int) -> None:
    await conn.execute(
        text("""
        UPDATE auth_sessions SET revoked_at = clock_timestamp()
        WHERE account_id = :account_id AND revoked_at IS NULL
    """),
        {"account_id": account_id},
    )
