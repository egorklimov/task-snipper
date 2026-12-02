"""Implement IngestionService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Ingestion from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IngestionService


class Ingestion(IngestionService):
    """Implement the ingestion operations."""

    async def list_ingestion_source_organizations(
        self,
        *,
        provider: models.IngestionProvider,
        page_size: int,
        page_token: str | None,
    ) -> (
        models.IngestionSourceOrganizationPage
        | HTTPResult[models.IngestionSourceOrganizationPage]
        | Response
    ):
        """
        Handle GET /ingestion/sources/{provider}/organizations.
        """
        raise NotImplementedError

    async def list_ingestion_source_projects(
        self,
        *,
        provider: models.IngestionProvider,
        source_organization_id: str,
        page_size: int,
        page_token: str | None,
    ) -> (
        models.IngestionSourceProjectPage | HTTPResult[models.IngestionSourceProjectPage] | Response
    ):
        """
        Handle GET /ingestion/sources/{provider}/organizations/{sourceOrganizationId}/projects.
        """
        raise NotImplementedError

    async def start_ingestion_import(
        self,
        *,
        idempotency_key: UUID | None,
        body: models.IngestionImportCreate,
    ) -> models.IngestionImportAccepted | HTTPResult[models.IngestionImportAccepted] | Response:
        """
        Handle POST /ingestion/imports.
        """
        raise NotImplementedError

    async def get_ingestion_import(
        self,
        *,
        import_id: int,
    ) -> models.IngestionImport | HTTPResult[models.IngestionImport] | Response:
        """
        Handle GET /ingestion/imports/{importId}.
        """
        raise NotImplementedError
