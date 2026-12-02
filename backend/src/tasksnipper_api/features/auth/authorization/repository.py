from typing import cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tasksnipper_api.access import PROJECT_MEMBERSHIP, Workspace
from tasksnipper_api.features.auth.models import Membership

_AUTHENTICATED_MEMBER = """
    u.account_id = :account AND u.access_revoked_at IS NULL AND a.disabled_at IS NULL
"""


class AuthorizationRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def memberships(self, account_id: int) -> list[Membership]:
        async with self.engine.connect() as conn:
            rows = await conn.execute(
                text(f"""
                SELECT u.id, u.organization_id, u.roles
                FROM users u JOIN auth_accounts a ON a.id = u.account_id
                WHERE {_AUTHENTICATED_MEMBER} ORDER BY u.organization_id
            """),
                {"account": account_id},
            )
            return [
                Membership(int(row.id), int(row.organization_id), cast("list[str]", row.roles))
                for row in rows
            ]

    async def organization(
        self,
        account_id: int,
        org: int,
        *,
        admin: bool = False,
    ) -> Membership | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    text(f"""
                SELECT u.id, u.organization_id, u.roles
                FROM users u JOIN auth_accounts a ON a.id = u.account_id
                WHERE u.organization_id = :org AND {_AUTHENTICATED_MEMBER}
                  AND (NOT :admin OR u.roles @> '["admin"]'::jsonb)
            """),
                    {"account": account_id, "org": org, "admin": admin},
                )
            ).one_or_none()
        if row is None:
            return None
        return Membership(int(row.id), int(row.organization_id), cast("list[str]", row.roles))

    async def project(
        self,
        account_id: int,
        project: int,
        *,
        admin: bool = False,
    ) -> Workspace | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    text(f"""
                SELECT u.id, u.organization_id, p.id AS project_id
                FROM projects p JOIN users u ON u.organization_id = p.organization_id
                JOIN auth_accounts a ON a.id = u.account_id
                WHERE p.id = :project AND {_AUTHENTICATED_MEMBER}
                  AND ({PROJECT_MEMBERSHIP})
                  AND (NOT :admin OR u.roles @> '["admin"]'::jsonb)
            """),
                    {"account": account_id, "project": project, "admin": admin},
                )
            ).one_or_none()
        if row is None:
            return None
        return Workspace(int(row.id), int(row.organization_id), int(row.project_id))

    async def issue(
        self,
        account_id: int,
        issue: int,
        *,
        write: bool = False,
    ) -> Workspace | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    text(f"""
                SELECT u.id, u.organization_id, p.id AS project_id
                FROM issues i JOIN projects p ON p.id = i.project_id
                JOIN users u ON u.organization_id = p.organization_id
                JOIN auth_accounts a ON a.id = u.account_id
                WHERE i.id = :issue AND {_AUTHENTICATED_MEMBER}
                  AND ({PROJECT_MEMBERSHIP})
                  AND (NOT EXISTS (SELECT 1 FROM issue_access_policies acl
                                   WHERE acl.issue_id = i.id)
                       OR EXISTS (
                          SELECT 1 FROM issue_access_policies acl
                          WHERE acl.issue_id = i.id AND acl.user_id = u.id
                            AND (NOT :write OR acl.access_level = 'editor')
                       ))
            """),
                    {"account": account_id, "issue": issue, "write": write},
                )
            ).one_or_none()
        if row is None:
            return None
        return Workspace(int(row.id), int(row.organization_id), int(row.project_id))

    async def issue_exists(self, issue: int) -> bool:
        async with self.engine.connect() as conn:
            return (
                await conn.scalar(text("SELECT 1 FROM issues WHERE id = :issue"), {"issue": issue})
                is not None
            )
