from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass(frozen=True)
class Organization:
    id: str
    name: str


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str


@dataclass(frozen=True)
class Project:
    id: str
    key: str
    name: str
    member_ids: tuple[str, ...]


@dataclass(frozen=True)
class Issue:
    id: str
    project_id: str
    number: str
    title: str
    description: str
    state: int
    created_at: str
    updated_at: str
    reporter_id: str
    assignee_id: str | None


ORGANIZATIONS = (
    ("alpha", "Demo Workspace Alpha"),
    ("beta", "Demo Workspace Beta"),
    ("gamma", "Demo Workspace Gamma"),
    ("sandbox", "Import Sandbox"),
)
PROJECTS = (
    ("DATA", "Data platform"),
    ("OPS", "Operations"),
    ("SEARCH", "Search"),
    ("BILL", "Billing"),
    ("SUP", "Customer support"),
    ("MOB", "Mobile"),
    ("INFRA", "Infrastructure"),
    ("SEC", "Security"),
)
ISSUE_TITLES = (
    "Review failed jobs",
    "Add export filters",
    "Update notifications",
    "Investigate slow search",
    "Validate imported records",
    "Document on-call handover",
)


class Dataset:
    def __init__(self, provider: str) -> None:
        self.organizations = [
            Organization(f"{provider}-{key}", name) for key, name in ORGANIZATIONS
        ]
        self.users: dict[str, list[User]] = {}
        self.projects: dict[str, list[Project]] = {}
        self.issues: dict[tuple[str, str], list[Issue]] = {}
        self.users_by_id: dict[tuple[str, str], User] = {}

        for organization, (key, _) in zip(
            self.organizations, ORGANIZATIONS, strict=True
        ):
            users = [
                User(
                    f"{organization.id}-u{index:02}",
                    f"Demo teammate {index:02}",
                    f"{key}.teammate{index:02}@example.com",
                )
                for index in range(1, 37)
            ]
            self.users[organization.id] = users
            self.users_by_id.update(
                {(organization.id, user.id): user for user in users}
            )
            self.projects[organization.id] = projects = [
                Project(
                    f"{organization.id}-{project_key.lower()}",
                    project_key,
                    name,
                    tuple(users[(index * 5 + j) % len(users)].id for j in range(14)),
                )
                for index, (project_key, name) in enumerate(PROJECTS)
            ]
            for index, project in enumerate(projects):
                self.issues[organization.id, project.id] = [
                    make_issue(project, users, index, number) for number in range(1, 81)
                ]


def make_issue(project: Project, users: list[User], offset: int, number: int) -> Issue:
    created = datetime(2026, 9, 1, 9, tzinfo=UTC) + timedelta(
        days=number % 70, hours=offset
    )
    key = f"{project.key}-{number}"
    return Issue(
        id=f"{project.id}-i{number:03}",
        project_id=project.id,
        number=key,
        title=f"{ISSUE_TITLES[(offset + number) % len(ISSUE_TITLES)]} ({key})",
        description=f"Synthetic migration fixture for {project.name}.",
        state=(offset + number) % 4,
        created_at=created.isoformat().replace("+00:00", "Z"),
        updated_at=(created + timedelta(days=number % 5))
        .isoformat()
        .replace("+00:00", "Z"),
        reporter_id=users[(number + offset) % len(users)].id,
        assignee_id=None if number % 9 == 0 else project.member_ids[number % 14],
    )
