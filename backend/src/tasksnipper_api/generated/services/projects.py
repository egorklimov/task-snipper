"""Implement ProjectsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Projects from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import ProjectsService


class Projects(ProjectsService):
    """Implement the projects operations."""

    async def list_projects(
        self,
        *,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> models.ProjectPage | HTTPResult[models.ProjectPage] | Response:
        """
        Handle GET /projects.
        """
        raise NotImplementedError

    async def create_project(
        self,
        *,
        idempotency_key: UUID | None,
        body: models.ProjectCreate,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle POST /projects.
        """
        raise NotImplementedError

    async def get_project(
        self,
        *,
        project_id: int,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle GET /projects/{projectId}.
        """
        raise NotImplementedError

    async def replace_project(
        self,
        *,
        project_id: int,
        body: models.ProjectReplace,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle PUT /projects/{projectId}.
        """
        raise NotImplementedError

    async def update_project(
        self,
        *,
        project_id: int,
        body: models.ProjectUpdate,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle PATCH /projects/{projectId}.
        """
        raise NotImplementedError

    async def delete_project(
        self,
        *,
        project_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /projects/{projectId}.
        """
        raise NotImplementedError
