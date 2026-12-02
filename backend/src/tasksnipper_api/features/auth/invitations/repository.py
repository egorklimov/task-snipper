from typing import cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from tasksnipper_api.features.auth.models import InvalidCredentials, Invitation, InvitationConflict
from tasksnipper_api.features.auth.sessions.repository import insert_session

_INVITATION_COLUMNS = "id, email, role, expires_at, target_user_id, accepted_at, revoked_at"
_ACTIVE_INVITATION = "accepted_at IS NULL AND revoked_at IS NULL AND expires_at > clock_timestamp()"
_VERIFIED_EMAIL = "e.verified_at IS NOT NULL AND e.retired_at IS NULL"


class InvitationRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def create_invitation(
        self,
        org: int,
        email: str,
        role: str,
        token: bytes,
        ttl: int,
        *,
        invited_by: int | None,
        target: int | None,
    ) -> Invitation:
        async with self.engine.begin() as conn:
            await self._lock_organization(conn, org)
            if invited_by is None:
                active_admin = await conn.scalar(
                    text("""
                    SELECT 1 FROM users u JOIN auth_accounts a ON a.id = u.account_id
                    WHERE u.organization_id = :org AND u.access_revoked_at IS NULL
                      AND a.disabled_at IS NULL AND u.roles @> '["admin"]'::jsonb
                    LIMIT 1
                """),
                    {"org": org},
                )
                if active_admin is not None:
                    raise InvitationConflict(
                        "This organization already has a signed-in administrator"
                    )
            else:
                await self._require_admin(conn, org, invited_by)
            profile = (
                await conn.execute(
                    text("""
                SELECT id, account_id, access_revoked_at, account_type FROM users
                WHERE organization_id = :org AND lower(btrim(email)) = :email
                  AND (CAST(:target AS bigint) IS NULL OR id = :target)
                ORDER BY id LIMIT 2
            """),
                    {"org": org, "email": email, "target": target},
                )
            ).all()
            if target is not None and not profile:
                raise LookupError("Invite target does not match this organization and email")
            if target is None and profile:
                raise InvitationConflict("Choose the existing workspace profile explicitly")
            if profile:
                row = profile[0]
                if row.account_type != "person" or (
                    row.account_id is not None and row.access_revoked_at is None
                ):
                    raise InvitationConflict("The selected profile cannot be invited")
            await self._revoke_pending(conn, org, email, target)
            row = (
                await conn.execute(
                    text(f"""
                INSERT INTO organization_invitations
                    (organization_id, email, role, invited_by_user_id, target_user_id,
                     token_hash, expires_at)
                VALUES (:org, :email, :role, :invited_by, :target, :token,
                        clock_timestamp() + :ttl * interval '1 second')
                RETURNING {_INVITATION_COLUMNS}
            """),
                    {
                        "org": org,
                        "email": email,
                        "role": role,
                        "invited_by": invited_by,
                        "target": target,
                        "token": token,
                        "ttl": ttl,
                    },
                )
            ).one()
            return Invitation(*row)

    async def list_invitations(self, org: int, actor: int) -> list[Invitation]:
        async with self.engine.connect() as conn:
            await self._require_admin(conn, org, actor)
            rows = await conn.execute(
                text(f"""
                SELECT {_INVITATION_COLUMNS} FROM organization_invitations
                WHERE organization_id = :org AND {_ACTIVE_INVITATION}
                ORDER BY id
            """),
                {"org": org},
            )
            return [Invitation(*row) for row in rows]

    async def revoke_invitation(self, org: int, invitation_id: int, actor: int) -> None:
        async with self.engine.begin() as conn:
            await self._lock_organization(conn, org)
            await self._require_admin(conn, org, actor)
            updated = await conn.scalar(
                text(f"""
                UPDATE organization_invitations SET revoked_at = clock_timestamp()
                WHERE id = :invitation AND organization_id = :org AND {_ACTIVE_INVITATION}
                RETURNING id
            """),
                {"org": org, "invitation": invitation_id},
            )
            if updated is None:
                raise LookupError("Pending invitation not found")

    async def revoke_membership(self, org: int, user_id: int, actor: int) -> None:
        async with self.engine.begin() as conn:
            await self._lock_organization(conn, org)
            await self._require_admin(conn, org, actor)
            target = (
                await conn.execute(
                    text("""
                SELECT email, access_revoked_at, roles @> '["admin"]'::jsonb AS admin
                FROM users WHERE id = :user AND organization_id = :org FOR UPDATE
            """),
                    {"org": org, "user": user_id},
                )
            ).one_or_none()
            if target is None:
                raise LookupError("Member not found")
            if target.access_revoked_at is not None:
                return
            if (
                target.admin
                and await conn.scalar(
                    text("""
                SELECT 1 FROM users u JOIN auth_accounts a ON a.id = u.account_id
                WHERE u.organization_id = :org AND u.id <> :user
                  AND u.access_revoked_at IS NULL AND a.disabled_at IS NULL
                  AND u.roles @> '["admin"]'::jsonb LIMIT 1
            """),
                    {"org": org, "user": user_id},
                )
                is None
            ):
                raise InvitationConflict(
                    "Transfer administrator access before removing this member"
                )
            await conn.execute(
                text("""
                UPDATE users SET access_revoked_at = clock_timestamp(),
                                 updated_at = clock_timestamp()
                WHERE id = :user AND organization_id = :org
            """),
                {"org": org, "user": user_id},
            )
            await self._revoke_pending(conn, org, str(target.email).strip().lower(), user_id)

    async def accept_invitation(
        self,
        token: bytes,
        account_id: int | None,
        name: str | None,
        password_hash: str | None,
        session_token: bytes,
        ttl: int,
    ) -> tuple[int, int]:
        async with self.engine.begin() as conn:
            org = cast(
                "int | None",
                await conn.scalar(
                    text(f"""
                SELECT organization_id FROM organization_invitations
                WHERE token_hash = :token AND {_ACTIVE_INVITATION}
            """),
                    {"token": token},
                ),
            )
            if org is None:
                raise LookupError("Invitation is invalid or expired")
            await self._lock_organization(conn, org)
            invite = (
                await conn.execute(
                    text(f"""
                SELECT id, email, role, target_user_id FROM organization_invitations
                WHERE token_hash = :token AND {_ACTIVE_INVITATION}
                FOR UPDATE
            """),
                    {"token": token},
                )
            ).one_or_none()
            if invite is None:
                raise LookupError("Invitation is invalid or expired")
            email = str(invite.email)
            await conn.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:email, 0))"),
                {"email": "auth-email:" + email},
            )
            verified_account = await conn.scalar(
                text(f"""
                SELECT e.account_id FROM auth_account_emails e
                WHERE lower(btrim(e.email)) = :email AND {_VERIFIED_EMAIL}
            """),
                {"email": email},
            )
            new_account = account_id is None
            if new_account:
                if verified_account is not None:
                    raise InvitationConflict("Sign in with the invited email first")
                if not name or not password_hash:
                    raise InvalidCredentials("Provide a name and a password to register")
                account_id = int(
                    (
                        await conn.execute(
                            text("""
                    INSERT INTO auth_accounts (password_hash) VALUES (:password)
                    RETURNING id
                """),
                            {"password": password_hash},
                        )
                    ).scalar_one()
                )
                await conn.execute(
                    text("""
                    INSERT INTO auth_account_emails (account_id, email, verified_at)
                    VALUES (:account, :email, clock_timestamp())
                """),
                    {"account": account_id, "email": email},
                )
            elif verified_account != account_id:
                raise InvalidCredentials("Sign in with the invited email to accept")
            assert account_id is not None
            if (
                await conn.scalar(
                    text("""
                SELECT id FROM auth_accounts WHERE id = :account AND disabled_at IS NULL FOR UPDATE
            """),
                    {"account": account_id},
                )
                is None
            ):
                raise InvalidCredentials("Account is unavailable")
            target = cast("int | None", invite.target_user_id)
            membership = await conn.scalar(
                text("""
                SELECT id FROM users WHERE account_id = :account AND organization_id = :org
            """),
                {"account": account_id, "org": org},
            )
            if membership is not None and membership != target:
                raise InvitationConflict("You already have a profile in this organization")
            values = {
                "account": account_id,
                "org": org,
                "email": email,
                "role": str(invite.role),
                "name": name or email.split("@", 1)[0],
                "target": target,
            }
            if target is None:
                if (
                    await conn.scalar(
                        text("""
                    SELECT 1 FROM users WHERE organization_id = :org
                    AND lower(btrim(email)) = :email LIMIT 1
                """),
                        values,
                    )
                    is not None
                ):
                    raise InvitationConflict("Ask an administrator to invite your existing profile")
                user_id = (
                    await conn.execute(
                        text("""
                    INSERT INTO users
                        (organization_id, account_id, name, email, account_type, roles)
                    VALUES (:org, :account, :name, :email, 'person',
                            jsonb_build_array(CAST(:role AS text)))
                    RETURNING id
                """),
                        values,
                    )
                ).scalar_one()
            else:
                user_id = await conn.scalar(
                    text("""
                    UPDATE users SET account_id = :account, access_revoked_at = NULL,
                        roles = jsonb_build_array(CAST(:role AS text)),
                        updated_at = clock_timestamp()
                    WHERE id = :target AND organization_id = :org AND account_type = 'person'
                      AND lower(btrim(email)) = :email
                      AND (account_id IS NULL OR (account_id = :account
                                                AND access_revoked_at IS NOT NULL))
                    RETURNING id
                """),
                    values,
                )
                if user_id is None:
                    raise InvitationConflict("The invited profile is already linked or has changed")
            accepted = await conn.scalar(
                text(f"""
                UPDATE organization_invitations SET accepted_at = clock_timestamp()
                WHERE id = :id AND {_ACTIVE_INVITATION} RETURNING id
            """),
                {"id": invite.id},
            )
            if accepted is None:
                raise LookupError("Invitation is invalid or expired")
            if new_account:
                await insert_session(conn, account_id, session_token, ttl)
            return account_id, int(user_id)

    @staticmethod
    async def _lock_organization(conn: AsyncConnection, org: int) -> None:
        if (
            await conn.scalar(
                text("""
            SELECT id FROM organizations WHERE id = :org FOR UPDATE
        """),
                {"org": org},
            )
            is None
        ):
            raise LookupError("Organization not found")

    @staticmethod
    async def _require_admin(conn: AsyncConnection, org: int, actor: int) -> None:
        if (
            await conn.scalar(
                text("""
            SELECT u.id FROM users u JOIN auth_accounts a ON a.id = u.account_id
            WHERE u.id = :actor AND u.organization_id = :org AND u.access_revoked_at IS NULL
              AND a.disabled_at IS NULL AND u.roles @> '["admin"]'::jsonb
        """),
                {"org": org, "actor": actor},
            )
            is None
        ):
            raise PermissionError("Organization administrator access required")

    @staticmethod
    async def _revoke_pending(
        conn: AsyncConnection, org: int, email: str, target: int | None
    ) -> None:
        await conn.execute(
            text(f"""
            UPDATE organization_invitations SET revoked_at = clock_timestamp()
            WHERE organization_id = :org AND {_ACTIVE_INVITATION}
              AND (lower(btrim(email)) = :email OR target_user_id = :target)
        """),
            {"org": org, "email": email, "target": target},
        )
