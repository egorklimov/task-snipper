from dataclasses import dataclass

PROJECT_MEMBERSHIP = """
    u.roles @> '["admin"]'::jsonb
    OR EXISTS (
        SELECT 1 FROM project_members m
        WHERE m.project_id = p.id AND m.user_id = u.id
    )
"""
PROJECT_SCOPE = f"""
    p.organization_id = :organization_id
    AND u.access_revoked_at IS NULL
    AND (u.account_id IS NULL OR EXISTS (
        SELECT 1 FROM auth_accounts a WHERE a.id = u.account_id AND a.disabled_at IS NULL
    ))
    AND (CAST(:project_id AS bigint) IS NULL OR p.id = :project_id)
    AND ({PROJECT_MEMBERSHIP})
"""
VISIBLE_ISSUES = f"""
    FROM issues i
    JOIN projects p ON p.id = i.project_id AND p.organization_id = i.organization_id
    JOIN users u ON u.id = :user_id AND u.organization_id = p.organization_id
    WHERE {PROJECT_SCOPE}
      AND (
        NOT EXISTS (SELECT 1 FROM issue_access_policies a WHERE a.issue_id = i.id)
        OR EXISTS (
            SELECT 1 FROM issue_access_policies a WHERE a.issue_id = i.id AND a.user_id = u.id
        )
      )
"""


@dataclass(frozen=True)
class Workspace:
    user_id: int
    organization_id: int
    project_id: int | None = None

    def params(self) -> dict[str, int | None]:
        return {
            "user_id": self.user_id,
            "organization_id": self.organization_id,
            "project_id": self.project_id,
        }
