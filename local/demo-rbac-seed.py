"""Load the RBAC lab through the local Compose API container."""

from typing import Any

import psycopg
from pwdlib import PasswordHash
from tasksnipper_api.settings import Settings

RBAC_PASSWORD = "pass"
OVERLORD_PASSWORD = "tasksnipper-demo"
OVERLORD_EMAIL = "lordoverlord@deepstate.com"
OVERLORD_NAME = "Lord Overlord"
PREFIX = "RBAC Lab / "
PROJECT_DESCRIPTION = "Reserved for the local TaskSnipper RBAC demo."
ISSUE_DESCRIPTION = "A fixture for the local TaskSnipper RBAC demo."

PROFILES = {
    "admin": ("admin@org-1.com", "admin@alpha.example.com", "Admin", [("Demo Workspace Alpha", "admin", False)]),
    "editor": ("editor@org-1.com", "editor@alpha.example.com", "Editor", [("Demo Workspace Alpha", "member", False)]),
    "reader": ("reader@org-1.com", "reader@alpha.example.com", "Reader", [("Demo Workspace Alpha", "member", False)]),
    "beta": ("admin@org-2.com", "admin@beta.example.com", "Demo Workspace Beta", [("Demo Workspace Beta", "admin", False)]),
    "gamma": ("admin@org-3.com", "admin@gamma.example.com", "Demo Workspace Gamma", [("Demo Workspace Gamma", "admin", False)]),
    "revoked": (
        "reader@org-2.com", "reader@beta.example.com",
        "Revoked",
        [("Demo Workspace Alpha", "member", True), ("Demo Workspace Beta", "member", False)],
    ),
}


def scalar(db: psycopg.Connection[Any], query: str, *parameters: object) -> int | None:
    result = db.execute(query, parameters).fetchone()
    return int(result[0]) if result is not None else None


def account(
    db: psycopg.Connection[Any],
    email: str,
    previous_emails: tuple[str, ...],
    name: str,
    password: str,
    home: int,
) -> int:
    addresses = [email, *previous_emails]
    logins = dict(db.execute(
        """
        SELECT lower(btrim(email)), account_id FROM auth_account_emails
        WHERE lower(btrim(email)) = ANY(%s)
          AND retired_at IS NULL AND verified_at IS NOT NULL
        """,
        (addresses,),
    ).fetchall())
    password_hasher = PasswordHash.recommended()
    if logins:
        account_ids = set(logins.values())
        if len(account_ids) != 1:
            raise RuntimeError(f"Demo login already belongs to a different account: {email}")
        existing = account_ids.pop()
        owned_profile = db.execute(
            """
            SELECT a.password_hash FROM auth_accounts a
            JOIN users u ON u.account_id = a.id
            WHERE a.id = %s AND u.organization_id = %s AND u.account_type = 'person'
              AND lower(btrim(u.email)) = ANY(%s) AND u.name = %s
            """,
            (existing, home, addresses, name),
        ).fetchone()
        if owned_profile is None:
            raise RuntimeError(f"Demo login already belongs to a different profile: {email}")

        if email not in logins:
            source_email = next(address for address in previous_emails if address in logins)
            db.execute(
                """
                UPDATE auth_account_emails SET email = %s
                WHERE account_id = %s AND lower(btrim(email)) = %s AND retired_at IS NULL
                """,
                (email, existing, source_email),
            )
        if any(address in logins for address in previous_emails):
            db.execute(
                """
                UPDATE auth_account_emails SET retired_at = now()
                WHERE account_id = %s AND lower(btrim(email)) = ANY(%s) AND retired_at IS NULL
                """,
                (existing, list(previous_emails)),
            )
            db.execute(
                """
                UPDATE users SET email = %s
                WHERE account_id = %s AND lower(btrim(email)) = ANY(%s)
                  AND name = %s AND account_type = 'person'
                """,
                (email, existing, list(previous_emails), name),
            )
        old_hash = owned_profile[0]
        if old_hash is None or not password_hasher.verify(password, old_hash):
            db.execute(
                "UPDATE auth_accounts SET password_hash = %s WHERE id = %s",
                (password_hasher.hash(password), existing),
            )
        return existing

    created = scalar(
        db,
        """
        WITH account AS (INSERT INTO auth_accounts (password_hash) VALUES (%s) RETURNING id)
        INSERT INTO auth_account_emails (account_id, email, verified_at)
        SELECT id, %s, now() FROM account
        RETURNING account_id
        """,
        password_hasher.hash(password),
        email,
    )
    assert created is not None
    return created


def member(
    db: psycopg.Connection[Any],
    account_id: int,
    org: int,
    email: str,
    name: str,
    role: str,
    revoked: bool,
) -> int:
    saved = scalar(
        db,
        """
        INSERT INTO users (organization_id, account_id, email, name, account_type, roles,
                           access_revoked_at)
        VALUES (%s, %s, %s, %s, 'person', jsonb_build_array(%s::text),
                CASE WHEN %s THEN now() END)
        ON CONFLICT (organization_id, email) DO UPDATE SET
            roles = EXCLUDED.roles,
            access_revoked_at = CASE WHEN EXCLUDED.access_revoked_at IS NOT NULL
                THEN COALESCE(users.access_revoked_at, EXCLUDED.access_revoked_at) END
        WHERE users.account_id = EXCLUDED.account_id AND users.name = EXCLUDED.name
          AND users.account_type = 'person'
        RETURNING id
    """,
        org,
        account_id,
        email,
        name,
        role,
        revoked,
    )
    if saved is None:
        raise RuntimeError(f"Demo membership collides with an existing user: {email}")
    return saved


def project(db: psycopg.Connection[Any], org: int, label: str) -> int:
    title = PREFIX + label
    db.execute("SELECT id FROM organizations WHERE id = %s FOR UPDATE", (org,))
    matches = db.execute(
        "SELECT id, description FROM projects WHERE organization_id = %s AND title = %s",
        (org, title),
    ).fetchall()
    if matches:
        if len(matches) != 1 or matches[0][1] != PROJECT_DESCRIPTION:
            raise RuntimeError(
                f"Demo project title collides with an existing project: {title}"
            )
        return int(matches[0][0])
    created = scalar(
        db,
        """
        INSERT INTO projects (organization_id, title, description)
        VALUES (%s, %s, %s) RETURNING id
    """,
        org,
        title,
        PROJECT_DESCRIPTION,
    )
    assert created is not None
    return created


def issue(
    db: psycopg.Connection[Any],
    org: int,
    project_id: int,
    creator: int,
    short_id: str,
    title: str,
) -> int:
    db.execute("SELECT id FROM projects WHERE id = %s FOR NO KEY UPDATE", (project_id,))
    matches = db.execute(
        """
        SELECT id, created_by, description FROM issues WHERE project_id = %s AND short_id = %s
    """,
        (project_id, short_id),
    ).fetchone()
    if matches is not None:
        if matches[1] != creator or matches[2] != ISSUE_DESCRIPTION:
            raise RuntimeError(
                f"Demo task number already belongs to a different task: {short_id}"
            )
        return int(matches[0])
    created = scalar(
        db,
        """
        INSERT INTO issues (organization_id, project_id, short_id, title, description, created_by)
        VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
    """,
        org,
        project_id,
        short_id,
        title,
        ISSUE_DESCRIPTION,
        creator,
    )
    assert created is not None
    return created


def seed(db: psycopg.Connection[Any]) -> None:
    db.execute("SELECT pg_advisory_xact_lock(hashtext('tasksnipper.demo-seed'))")
    organizations = {}
    for title in ("Demo Workspace Alpha", "Demo Workspace Beta", "Demo Workspace Gamma"):
        ids = db.execute(
            "SELECT id FROM organizations WHERE title = %s", (title,)
        ).fetchall()
        if len(ids) != 1:
            raise RuntimeError(
                f"Expected one {title} organization. Run demo-seed.sql first."
            )
        organizations[title] = int(ids[0][0])

    users = {}
    for handle, (email, previous_email, label, memberships) in PROFILES.items():
        previous_emails = (previous_email, f"rbac.{handle}@example.com")
        name = f"RBAC Demo {label}"
        account_id = account(
            db, email, previous_emails, name, RBAC_PASSWORD, organizations[memberships[0][0]]
        )
        for org_title, role, revoked in memberships:
            users[handle, org_title] = member(
                db,
                account_id,
                organizations[org_title],
                email,
                name,
                role,
                revoked,
            )

    ds = organizations["Demo Workspace Alpha"]
    beta = organizations["Demo Workspace Beta"]
    overlord = account(db, OVERLORD_EMAIL, (), OVERLORD_NAME, OVERLORD_PASSWORD, ds)
    for (organization_id,) in db.execute("SELECT id FROM organizations ORDER BY id").fetchall():
        member(db, overlord, organization_id, OVERLORD_EMAIL, OVERLORD_NAME, "admin", False)

    admin = users["admin", "Demo Workspace Alpha"]
    shared = project(db, ds, "Shared")
    admin_only = project(db, ds, "Admin Only")
    other = project(db, beta, "Demo Workspace Beta")
    for organization_id, project_id, handles, org_title in (
        (ds, shared, ("editor", "reader", "revoked"), "Demo Workspace Alpha"),
        (beta, other, ("revoked",), "Demo Workspace Beta"),
    ):
        for handle in handles:
            db.execute(
                """
                INSERT INTO project_members (organization_id, project_id, user_id)
                VALUES (%s, %s, %s) ON CONFLICT (project_id, user_id) DO NOTHING
            """,
                (organization_id, project_id, users[handle, org_title]),
            )

    issue(db, ds, shared, admin, "1", "Open to the project")
    restricted = issue(db, ds, shared, admin, "2", "Restricted review")
    hidden = issue(db, ds, shared, admin, "3", "Private admin review")
    issue(db, ds, admin_only, admin, "1", "Admin project example")
    issue(db, beta, other, users["beta", "Demo Workspace Beta"], "1", "Demo Workspace Beta workspace example")
    for issue_id, handle, access in (
        (restricted, "admin", "editor"),
        (restricted, "editor", "editor"),
        (restricted, "reader", "reader"),
        (restricted, "revoked", "editor"),
        (hidden, "admin", "editor"),
    ):
        db.execute(
            """
            INSERT INTO issue_access_policies (issue_id, user_id, access_level)
            VALUES (%s, %s, %s)
            ON CONFLICT (issue_id, user_id) DO UPDATE SET access_level = EXCLUDED.access_level
        """,
            (issue_id, users[handle, "Demo Workspace Alpha"], access),
        )


def main() -> None:
    database = Settings.load().get_db_url().set(drivername="postgresql")
    with psycopg.connect(database.render_as_string(hide_password=False)) as connection:
        seed(connection)
    print(f"Seeded {len(PROFILES) + 1} local demo logins.")


if __name__ == "__main__":
    main()
