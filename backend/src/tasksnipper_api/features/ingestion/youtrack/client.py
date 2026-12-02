from collections.abc import Sequence
from typing import Protocol, cast

import grpc  # pyright: ignore[reportMissingTypeStubs]
from google.protobuf.message import Message
from grpc.aio import AioRpcError, Channel, insecure_channel  # pyright: ignore[reportMissingTypeStubs]

from tasksnipper_api.features.ingestion.limiter import ProviderQuotaExceeded
from tasksnipper_api.features.ingestion.source import (
    InvalidPageToken,
    Page,
    SourceIssue,
    SourceMissing,
    SourceOrganization,
    SourceProject,
    SourceUnavailable,
    SourceUser,
)
from tasksnipper_api.features.ingestion.youtrack.failover import (
    YouTrackRouting,
    YouTrackUnavailable,
)
from tasksnipper_api.features.ingestion.youtrack.proto import mock_youtrack_pb2 as pb


class UnaryCall(Protocol):
    async def __call__(
        self,
        data: bytes,
        *,
        timeout: float,
        metadata: Sequence[tuple[str, str]],
    ) -> bytes: ...


class YouTrackClient:
    def __init__(
        self,
        routing: YouTrackRouting,
        account: str,
        timeout: float,
    ) -> None:
        self.routing = routing
        self.account = account
        self.timeout = timeout
        self.channels: dict[str, Channel] = {}

    async def close(self) -> None:
        for channel in self.channels.values():
            await channel.close()

    async def organizations(self, size: int, token: str | None) -> Page[SourceOrganization]:
        response = await self._call(
            "ListOrganizations",
            pb.ListOrganizationsRequest(page_size=size, page_token=token or ""),
            pb.OrganizationPage,
        )
        return Page(
            [SourceOrganization(id=item.id, name=item.name) for item in response.items],
            response.next_page_token or None,
        )

    async def users(self, organization_id: str, size: int, token: str | None) -> Page[SourceUser]:
        response = await self._call(
            "ListUsers",
            pb.ListUsersRequest(
                organization_id=organization_id,
                page_size=size,
                page_token=token or "",
            ),
            pb.UserPage,
        )
        return Page(
            [SourceUser(id=item.id, name=item.name, email=item.email) for item in response.items],
            response.next_page_token or None,
        )

    async def projects(
        self,
        organization_id: str,
        size: int,
        token: str | None,
    ) -> Page[SourceProject]:
        response = await self._call(
            "ListProjects",
            pb.ListProjectsRequest(
                organization_id=organization_id,
                page_size=size,
                page_token=token or "",
            ),
            pb.ProjectPage,
        )
        return Page(
            [
                SourceProject(id=item.id, name=item.name, member_ids=list(item.member_ids))
                for item in response.items
            ],
            response.next_page_token or None,
        )

    async def issues(
        self,
        organization_id: str,
        project_id: str,
        size: int,
        token: str | None,
    ) -> Page[SourceIssue]:
        response = await self._call(
            "ListIssues",
            pb.ListIssuesRequest(
                organization_id=organization_id,
                project_id=project_id,
                page_size=size,
                page_token=token or "",
            ),
            pb.IssuePage,
        )
        statuses = {
            "Open": "open",
            "InProgress": "in_progress",
            "Review": "in_review",
            "Resolved": "done",
        }
        return Page(
            [
                SourceIssue.model_validate(
                    {
                        "id": item.id,
                        "title": item.title,
                        "description": item.description,
                        "status": statuses.get(item.state, item.state),
                        "created_at": item.created_at,
                        "updated_at": item.updated_at,
                        "reporter_id": item.reporter_user_id,
                        "assignee_id": item.assignee_user_id
                        if item.HasField("assignee_user_id")
                        else None,
                    }
                )
                for item in response.items
            ],
            response.next_page_token or None,
        )

    async def _call[T: Message](self, method: str, request: Message, response: type[T]) -> T:
        request_bytes = request.SerializeToString()

        async def send(address: str) -> bytes:
            channel = self.channels.get(address)
            if channel is None:
                channel = insecure_channel(address)
                self.channels[address] = channel
            call = cast("UnaryCall", channel.unary_unary(f"/mock_youtrack.v1.Tracker/{method}"))
            try:
                return await call(
                    request_bytes,
                    timeout=self.timeout,
                    metadata=(("x-mock-account", self.account),),
                )
            except AioRpcError as error:
                status = error.code()
                if status == grpc.StatusCode.INVALID_ARGUMENT:
                    raise InvalidPageToken("Invalid YouTrack page token") from error
                if status == grpc.StatusCode.NOT_FOUND:
                    raise SourceMissing("Resource not found in YouTrack") from error
                if status == grpc.StatusCode.RESOURCE_EXHAUSTED:
                    metadata = dict(
                        cast("Sequence[tuple[str, str]]", error.trailing_metadata() or ())
                    )
                    delay = metadata.get("retry-after-ms", "1000")
                    raise ProviderQuotaExceeded(
                        int(delay) if delay.isdecimal() else 1000
                    ) from error
                if status in (grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED):
                    raise YouTrackUnavailable("YouTrack endpoint unavailable") from error
                raise SourceUnavailable("YouTrack request failed") from error

        payload = await self.routing.request(send)
        data = response()
        data.ParseFromString(payload)
        return data
