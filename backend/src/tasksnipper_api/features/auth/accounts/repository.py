from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tasksnipper_api.features.auth.sessions.repository import revoke_account_sessions

_VERIFIED_EMAIL = "e.verified_at IS NOT NULL AND e.retired_at IS NULL"


class AccountRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def credentials(self, email: str) -> tuple[int, str] | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    text(f"""
                SELECT a.id, a.password_hash
                FROM auth_account_emails e JOIN auth_accounts a ON a.id = e.account_id
                WHERE lower(btrim(e.email)) = :email AND {_VERIFIED_EMAIL}
                  AND a.disabled_at IS NULL AND a.password_hash IS NOT NULL
            """),
                    {"email": email},
                )
            ).one_or_none()
        return (int(row.id), str(row.password_hash)) if row else None

    async def disable_account(self, account_id: int) -> None:
        async with self.engine.begin() as conn:
            if (
                await conn.scalar(
                    text("""
                UPDATE auth_accounts SET disabled_at = COALESCE(disabled_at, clock_timestamp())
                WHERE id = :account_id RETURNING id
            """),
                    {"account_id": account_id},
                )
                is None
            ):
                raise LookupError("Account not found")
            await revoke_account_sessions(conn, account_id)
