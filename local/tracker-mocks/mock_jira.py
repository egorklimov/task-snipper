from math import ceil
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fixtures import Dataset, Issue
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from traffic import MockSettings, QuotaExceeded, TemporaryFailure, Traffic

app = FastAPI(title="mock-jira")
data = Dataset("jira")
traffic = Traffic()
JIRA_STATUSES = ("To Do", "In Progress", "In Review", "Done")


class JiraModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class JiraOrganization(JiraModel):
    id: str
    name: str


class JiraUser(JiraModel):
    account_id: str
    display_name: str
    email_address: str


class JiraProject(JiraModel):
    id: str
    key: str
    name: str
    member_account_ids: list[str]


class JiraIssue(JiraModel):
    id: str
    key: str
    project_id: str
    summary: str
    description: str
    status: str
    created: str
    updated: str
    reporter_account_id: str
    assignee_account_id: str | None


class Pagination(JiraModel):
    start_at: int = Field(default=0, ge=0)
    max_results: int = Field(default=20, ge=1, le=100)


class Page[T](JiraModel):
    start_at: int
    max_results: int
    total: int
    values: list[T]


def paginate[T](values: list[T], options: Pagination) -> Page[T]:
    start = options.start_at
    return Page[T](
        start_at=start,
        max_results=options.max_results,
        total=len(values),
        values=values[start : start + options.max_results],
    )


def require[T](value: T | None) -> T:
    if value is None:
        raise HTTPException(404, "Resource not found in this organization")
    return value


async def admit(request: Request, operation: str) -> None:
    try:
        await traffic.admit(
            request.headers.get("x-mock-account") or "default", operation
        )
    except QuotaExceeded as exc:
        raise HTTPException(
            429,
            "Provider quota exceeded",
            headers={"Retry-After": str(ceil(exc.retry_after))},
        ) from exc
    except TemporaryFailure as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/healthz", include_in_schema=False)
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/_mock/config", tags=["Mock controls"])
async def get_config() -> MockSettings:
    return traffic.config


@app.put("/_mock/config", tags=["Mock controls"])
async def configure(config: MockSettings) -> MockSettings:
    return traffic.configure(config)


@app.get("/organizations")
async def list_organizations(
    request: Request, page: Annotated[Pagination, Query()]
) -> Page[JiraOrganization]:
    await admit(request, "list_organizations")
    return paginate(
        [JiraOrganization(id=org.id, name=org.name) for org in data.organizations], page
    )


@app.get("/organizations/{organization_id}/users")
async def list_users(
    organization_id: str, request: Request, page: Annotated[Pagination, Query()]
) -> Page[JiraUser]:
    await admit(request, "list_users")
    users = require(data.users.get(organization_id))
    return paginate(
        [
            JiraUser(
                account_id=user.id, display_name=user.name, email_address=user.email
            )
            for user in users
        ],
        page,
    )


@app.get("/organizations/{organization_id}/users/{account_id}")
async def get_user(organization_id: str, account_id: str, request: Request) -> JiraUser:
    await admit(request, "get_user")
    user = require(data.users_by_id.get((organization_id, account_id)))
    return JiraUser(
        account_id=user.id, display_name=user.name, email_address=user.email
    )


@app.get("/organizations/{organization_id}/projects")
async def list_projects(
    organization_id: str, request: Request, page: Annotated[Pagination, Query()]
) -> Page[JiraProject]:
    await admit(request, "list_projects")
    projects = require(data.projects.get(organization_id))
    return paginate(
        [
            JiraProject(
                id=project.id,
                name=project.name,
                key=project.key,
                member_account_ids=list(project.member_ids),
            )
            for project in projects
        ],
        page,
    )


def serialize_issue(issue: Issue) -> JiraIssue:
    return JiraIssue(
        id=issue.id,
        key=issue.number,
        project_id=issue.project_id,
        summary=issue.title,
        description=issue.description,
        status=JIRA_STATUSES[issue.state],
        created=issue.created_at,
        updated=issue.updated_at,
        reporter_account_id=issue.reporter_id,
        assignee_account_id=issue.assignee_id,
    )


@app.get("/organizations/{organization_id}/projects/{project_id}/issues")
async def list_issues(
    organization_id: str,
    project_id: str,
    request: Request,
    page: Annotated[Pagination, Query()],
) -> Page[JiraIssue]:
    await admit(request, "list_issues")
    return paginate(
        [
            serialize_issue(issue)
            for issue in require(data.issues.get((organization_id, project_id)))
        ],
        page,
    )
