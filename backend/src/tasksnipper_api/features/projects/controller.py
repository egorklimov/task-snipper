"""HTTP handlers for projects."""

from __future__ import annotations

from typing import override
from uuid import UUID

from fastapi import HTTPException

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.projects.models import (
    Project,
    ProjectCreate,
    ProjectIdempotencyKeyConflict,
    ProjectOrganizationNotFound,
    ProjectUpdate,
)
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.generated import models as api_models
from tasksnipper_api.generated.server.services import ProjectsService


class ProjectsController(ProjectsService[AuthenticatedSession | None]):
    """Implement the projects operations."""

    def __init__(self, service: ProjectService, authorization: Authorization) -> None:
        self.authorization = authorization
        self.service = service

    @override
    async def list_projects(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> api_models.ProjectPage:
        member = await self.authorization.organization(principal, organization_id)
        items, has_next = await self.service.list_projects(
            organization_id=organization_id,
            page=page,
            page_size=page_size,
            workspace=member.workspace if member else None,
        )
        return api_models.ProjectPage(
            items=[_to_api_project(item) for item in items],
            page=page,
            pageSize=page_size,
            hasNext=has_next,
        )

    @override
    async def create_project(
        self,
        *,
        principal: AuthenticatedSession | None,
        body: api_models.ProjectCreate,
        idempotency_key: UUID | None = None,
    ) -> api_models.Project:
        """
        Handle POST /projects.
        """
        await self.authorization.organization(principal, body.organization_id, admin=True)
        try:
            project = await self.service.create_project(
                ProjectCreate(
                    organization_id=body.organization_id,
                    title=body.title,
                    description=body.description or "",
                    allowed_tags=tuple(tag.root for tag in body.allowed_tags or ()),
                ),
                idempotency_key=idempotency_key,
            )
        except ProjectIdempotencyKeyConflict as error:
            raise HTTPException(
                status_code=409,
                detail="Idempotency-Key has already been used with a different payload.",
            ) from error
        except ProjectOrganizationNotFound as error:
            raise HTTPException(status_code=404, detail="Organization not found") from error
        return _to_api_project(project)

    @override
    async def get_project(
        self,
        *,
        principal: AuthenticatedSession | None,
        project_id: int,
    ) -> api_models.Project:
        """
        Handle GET /projects/{projectId}.
        """
        await self.authorization.project(principal, project_id)
        try:
            return _to_api_project(await self.service.get_project(project_id))
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error

    @override
    async def replace_project(
        self,
        *,
        principal: AuthenticatedSession | None,
        project_id: int,
        body: api_models.ProjectReplace,
    ) -> api_models.Project:
        """
        Handle PUT /projects/{projectId}.
        """
        await self.authorization.project(principal, project_id, admin=True)
        return await self._update(
            project_id,
            ProjectUpdate(
                body.title,
                body.description,
                tuple(tag.root for tag in body.allowed_tags)
                if body.allowed_tags is not None
                else None,
            ),
        )

    @override
    async def update_project(
        self,
        *,
        principal: AuthenticatedSession | None,
        project_id: int,
        body: api_models.ProjectUpdate,
    ) -> api_models.Project:
        """
        Handle PATCH /projects/{projectId}.
        """
        await self.authorization.project(principal, project_id, admin=True)
        if body.title is None and body.description is None and body.allowed_tags is None:
            raise HTTPException(status_code=422, detail="At least one field is required")
        return await self._update(
            project_id,
            ProjectUpdate(
                body.title,
                body.description,
                tuple(tag.root for tag in body.allowed_tags)
                if body.allowed_tags is not None
                else None,
            ),
        )

    @override
    async def delete_project(
        self,
        *,
        principal: AuthenticatedSession | None,
        project_id: int,
    ) -> None:
        """
        Handle DELETE /projects/{projectId}.
        """
        await self.authorization.project(principal, project_id, admin=True)
        try:
            await self.service.delete_project(project_id)
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error

    async def _update(self, project_id: int, data: ProjectUpdate) -> api_models.Project:
        try:
            return _to_api_project(await self.service.update_project(project_id, data))
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error


def _to_api_project(project: Project) -> api_models.Project:
    return api_models.Project(
        id=project.id,
        organizationId=project.organization_id,
        title=project.title,
        description=project.description,
        allowedTags=[api_models.AllowedTag(tag) for tag in project.allowed_tags],
    )
