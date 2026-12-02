"""HTTP handlers for organizations."""

from __future__ import annotations

from typing import override
from uuid import UUID

from fastapi import HTTPException

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.organizations.models import IdempotencyKeyConflict, OrganizationCreate
from tasksnipper_api.features.organizations.service import OrganizationService
from tasksnipper_api.generated import models as api_models
from tasksnipper_api.generated.server.services import OrganizationsService


class OrganizationsController(OrganizationsService[AuthenticatedSession | None]):
    """Implement the organizations operations."""

    def __init__(self, service: OrganizationService, authorization: Authorization) -> None:
        self.authorization = authorization
        self.service = service

    @override
    async def list_organizations(
        self,
        *,
        principal: AuthenticatedSession | None,
        page: int,
        page_size: int,
    ) -> api_models.OrganizationPage:
        items, has_next = await self.service.list_organizations(
            page=page, page_size=page_size, account_id=principal.account_id if principal else None
        )
        return api_models.OrganizationPage(
            items=[api_models.Organization(id=item.id, title=item.title) for item in items],
            page=page,
            pageSize=page_size,
            hasNext=has_next,
        )

    @override
    async def create_organization(
        self,
        *,
        principal: AuthenticatedSession | None,
        body: api_models.OrganizationCreate,
        idempotency_key: UUID | None = None,
    ) -> api_models.Organization:
        try:
            organization = await self.service.create_organization(
                OrganizationCreate(title=body.title),
                idempotency_key=idempotency_key,
                account_id=principal.account_id if principal else None,
            )
        except PermissionError as error:
            raise HTTPException(403, str(error)) from error
        except IdempotencyKeyConflict as error:
            raise HTTPException(
                status_code=409,
                detail="Idempotency-Key has already been used with a different title.",
            ) from error
        return api_models.Organization(id=organization.id, title=organization.title)

    @override
    async def get_organization(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
    ) -> api_models.Organization:
        await self.authorization.organization(principal, organization_id)
        organization = await self.service.get_organization(organization_id)
        if organization is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        return api_models.Organization(id=organization.id, title=organization.title)

    @override
    async def update_organization(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        body: api_models.OrganizationUpdate,
    ) -> api_models.Organization:
        await self.authorization.organization(principal, organization_id, admin=True)
        if body.title is None:
            raise HTTPException(status_code=422, detail="title is required")
        organization = await self.service.update_organization(
            organization_id, OrganizationCreate(title=body.title)
        )
        if organization is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        return api_models.Organization(id=organization.id, title=organization.title)

    @override
    async def delete_organization(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
    ) -> None:
        await self.authorization.organization(principal, organization_id, admin=True)
        if not await self.service.delete_organization(organization_id):
            raise HTTPException(status_code=404, detail="Organization not found")
