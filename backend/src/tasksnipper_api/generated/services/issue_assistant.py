"""Implement IssueAssistantService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueAssistant from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueAssistantService


class IssueAssistant(IssueAssistantService):
    """Implement the issue_assistant operations."""

    async def list_assistant_sessions(
        self,
        *,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> models.AssistantSessionPage | HTTPResult[models.AssistantSessionPage] | Response:
        """
        Handle GET /organizations/{organizationId}/assistant/sessions.
        """
        raise NotImplementedError

    async def get_assistant_session(
        self,
        *,
        organization_id: int,
        session_id: UUID,
    ) -> models.AssistantSessionDetail | HTTPResult[models.AssistantSessionDetail] | Response:
        """
        Handle GET /organizations/{organizationId}/assistant/sessions/{sessionId}.
        """
        raise NotImplementedError

    async def chat_with_issue_assistant(
        self,
        *,
        organization_id: int,
        body: models.AssistantChatRequest,
    ) -> models.AssistantChatResponse | HTTPResult[models.AssistantChatResponse] | Response:
        """
        Handle POST /organizations/{organizationId}/assistant/chat.
        """
        raise NotImplementedError
