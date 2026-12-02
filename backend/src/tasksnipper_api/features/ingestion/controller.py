from typing import override
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError

from tasksnipper_api.event_stream import EventStream
from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.ingestion.events import ImportEvent
from tasksnipper_api.features.ingestion.providers import Providers
from tasksnipper_api.features.ingestion.repository import (
    IdempotencyConflict,
    ImportRepository,
    InvalidProjectMapping,
)
from tasksnipper_api.features.ingestion.source import (
    InvalidPageToken,
    SourceMissing,
    SourceUnavailable,
)
from tasksnipper_api.generated import models as api
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IngestionService


class IngestionController(IngestionService[AuthenticatedSession | None]):
    def __init__(
        self,
        repository: ImportRepository,
        providers: Providers,
        updates: EventStream[ImportEvent],
        prefix: str,
        authorization: Authorization,
    ) -> None:
        self.authorization = authorization
        self.repository = repository
        self.providers = providers
        self.updates = updates
        self.prefix = prefix

    @override
    async def list_ingestion_source_organizations(
        self,
        *,
        principal: AuthenticatedSession | None,
        provider: api.IngestionProvider,
        page_size: int,
        page_token: str | None,
    ) -> api.IngestionSourceOrganizationPage:
        await self.authorization.any_admin(principal)
        try:
            page = await self.providers.get(provider).organizations(page_size, page_token)
        except InvalidPageToken as error:
            raise HTTPException(422, str(error)) from error
        except (SourceUnavailable, RedisError) as error:
            raise HTTPException(503, "Tracker temporarily unavailable") from error
        return api.IngestionSourceOrganizationPage(
            items=[api.IngestionSourceOrganization(id=org.id, name=org.name) for org in page.items],
            nextPageToken=page.next_token,
        )

    @override
    async def list_ingestion_source_projects(
        self,
        *,
        principal: AuthenticatedSession | None,
        provider: api.IngestionProvider,
        source_organization_id: str,
        page_size: int,
        page_token: str | None,
    ) -> api.IngestionSourceProjectPage:
        await self.authorization.any_admin(principal)
        try:
            page = await self.providers.get(provider).projects(
                source_organization_id, page_size, page_token
            )
        except InvalidPageToken as error:
            raise HTTPException(422, str(error)) from error
        except SourceMissing as error:
            raise HTTPException(404, "Source organization not found") from error
        except (SourceUnavailable, RedisError) as error:
            raise HTTPException(503, "Tracker temporarily unavailable") from error
        return api.IngestionSourceProjectPage(
            items=[
                api.IngestionSourceProject(id=project.id, name=project.name)
                for project in page.items
            ],
            nextPageToken=page.next_token,
        )

    @override
    async def start_ingestion_import(
        self,
        *,
        principal: AuthenticatedSession | None,
        idempotency_key: UUID | None,
        body: api.IngestionImportCreate,
    ) -> HTTPResult[api.IngestionImportAccepted]:
        destination = body.destination.root
        if isinstance(destination, api.IngestionExistingOrganization):
            await self.authorization.organization(
                principal, destination.organization_id, admin=True
            )
        try:
            import_id = await self.repository.create(
                body, idempotency_key, account_id=principal.account_id if principal else None
            )
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        except IdempotencyConflict as error:
            raise HTTPException(409, str(error)) from error
        except InvalidProjectMapping as error:
            raise HTTPException(422, str(error)) from error
        return HTTPResult(
            status_code=202,
            body=api.IngestionImportAccepted(importId=import_id),
            headers={"Location": f"{self.prefix}/ingestion/imports/{import_id}"},
        )

    @override
    async def get_ingestion_import(
        self,
        *,
        principal: AuthenticatedSession | None,
        import_id: int,
    ) -> api.IngestionImport:
        try:
            return await self.repository.get(
                import_id, account_id=principal.account_id if principal else None
            )
        except LookupError as error:
            raise HTTPException(404, str(error)) from error

    @override
    async def subscribe_to_import_events(
        self,
        *,
        principal: AuthenticatedSession | None,
        import_id: int,
    ) -> StreamingResponse:
        async def check() -> object:
            return await self.get_ingestion_import(principal=principal, import_id=import_id)

        await check()
        return StreamingResponse(
            self.authorization.stream(self.updates.subscribe(import_id), principal, check),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
