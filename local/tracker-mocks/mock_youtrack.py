import asyncio
import binascii
from base64 import b64decode, urlsafe_b64encode
from dataclasses import asdict
from math import ceil
from os import getenv
from signal import SIGINT, SIGTERM

import mock_youtrack_pb2 as pb
import mock_youtrack_pb2_grpc as rpc
import grpc
from fixtures import Dataset, Issue
from google.protobuf.json_format import MessageToDict
from pydantic import ValidationError
from traffic import MockSettings, QuotaExceeded, TemporaryFailure, Traffic

data = Dataset("yt")
traffic = Traffic()
YOUTRACK_STATES = ("Open", "InProgress", "Review", "Resolved")

type PageRequest = (
    pb.ListOrganizationsRequest
    | pb.ListUsersRequest
    | pb.ListProjectsRequest
    | pb.ListIssuesRequest
)


async def admit(context: grpc.aio.ServicerContext, operation: str) -> None:
    account = next(
        (
            value
            for name, value in context.invocation_metadata()
            if name == "x-mock-account"
        ),
        "default",
    )
    try:
        await traffic.admit(account or "default", operation)
    except QuotaExceeded as exc:
        await context.abort(
            grpc.StatusCode.RESOURCE_EXHAUSTED,
            "Provider quota exceeded",
            trailing_metadata=(("retry-after-ms", str(ceil(exc.retry_after * 1_000))),),
        )
    except TemporaryFailure as exc:
        await context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))


async def require[T](context: grpc.aio.ServicerContext, value: T | None) -> T:
    if value is None:
        await context.abort(
            grpc.StatusCode.NOT_FOUND, "Resource not found in this organization"
        )
    return value


def paginate[T](
    values: list[T], page_size: int, token: str, scope: str
) -> tuple[list[T], str]:
    if page_size > 100:
        raise ValueError("page_size must be at most 100")
    offset = 0
    if token:
        try:
            decoded = b64decode(token, altchars=b"-_", validate=True).decode()
            token_scope, _, raw_offset = decoded.rpartition(":")
            offset = int(raw_offset)
            if token_scope != scope or not 0 < offset < len(values):
                raise ValueError
        except (binascii.Error, UnicodeError, ValueError) as exc:
            raise ValueError("Invalid page_token for this collection") from exc
    end = offset + (page_size or 20)
    next_token = (
        urlsafe_b64encode(f"{scope}:{end}".encode()).decode()
        if end < len(values)
        else ""
    )
    return values[offset:end], next_token


async def read_page[T](
    context: grpc.aio.ServicerContext,
    request: PageRequest,
    operation: str,
    scope: str,
    values: list[T] | None,
) -> tuple[list[T], str]:
    await admit(context, operation)
    try:
        return paginate(
            await require(context, values), request.page_size, request.page_token, scope
        )
    except ValueError as exc:
        await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))


def serialize_issue(issue: Issue) -> pb.Issue:
    result = pb.Issue(
        id=issue.id,
        project_id=issue.project_id,
        number=issue.number,
        title=issue.title,
        description=issue.description,
        state=YOUTRACK_STATES[issue.state],
        created_at=issue.created_at,
        updated_at=issue.updated_at,
        reporter_user_id=issue.reporter_id,
    )
    if issue.assignee_id is not None:
        result.assignee_user_id = issue.assignee_id
    return result


class Tracker(rpc.TrackerServicer):
    async def ListOrganizations(self, request, context):
        values, token = await read_page(
            context,
            request,
            "list_organizations",
            "organizations",
            data.organizations,
        )
        return pb.OrganizationPage(
            items=[pb.Organization(**asdict(value)) for value in values],
            next_page_token=token,
        )

    async def ListUsers(self, request, context):
        organization = request.organization_id
        values, token = await read_page(
            context,
            request,
            "list_users",
            f"users:{organization}",
            data.users.get(organization),
        )
        return pb.UserPage(
            items=[pb.User(**asdict(value)) for value in values], next_page_token=token
        )

    async def GetUser(self, request, context):
        await admit(context, "get_user")
        user = await require(
            context, data.users_by_id.get((request.organization_id, request.user_id))
        )
        return pb.User(**asdict(user))

    async def ListProjects(self, request, context):
        organization = request.organization_id
        values, token = await read_page(
            context,
            request,
            "list_projects",
            f"projects:{organization}",
            data.projects.get(organization),
        )
        return pb.ProjectPage(
            items=[pb.Project(**asdict(value)) for value in values],
            next_page_token=token,
        )

    async def ListIssues(self, request, context):
        organization, project = request.organization_id, request.project_id
        values, token = await read_page(
            context,
            request,
            "list_issues",
            f"issues:{organization}:{project}",
            data.issues.get((organization, project)),
        )
        return pb.IssuePage(
            items=[serialize_issue(value) for value in values], next_page_token=token
        )


class MockControl(rpc.MockControlServicer):
    async def GetConfig(self, request, context):
        return pb.MockSettings(**traffic.config.model_dump())

    async def Configure(self, request, context):
        try:
            config = MockSettings.model_validate(
                MessageToDict(request, preserving_proto_field_name=True)
            )
        except ValidationError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
        return pb.MockSettings(**traffic.configure(config).model_dump())


async def serve() -> None:
    traffic.configure(
        MockSettings.model_validate(
            {"failure_probability": getenv("YOUTRACK_FAILURE_PROBABILITY", "0")}
        )
    )
    server = grpc.aio.server()
    rpc.add_TrackerServicer_to_server(Tracker(), server)
    rpc.add_MockControlServicer_to_server(MockControl(), server)
    server.add_insecure_port("[::]:50051")
    stopping = asyncio.Event()
    for sig in (SIGINT, SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig, stopping.set)
    await server.start()
    try:
        await stopping.wait()
    finally:
        await server.stop(3)


if __name__ == "__main__":
    asyncio.run(serve())
