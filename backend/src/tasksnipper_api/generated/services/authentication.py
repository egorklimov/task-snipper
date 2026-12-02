"""Implement AuthenticationService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Authentication from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import AuthenticationService


class Authentication(AuthenticationService[object]):
    """Implement the authentication operations."""

    async def create_auth_session(
        self,
        *,
        body: models.PasswordSignIn,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle POST /auth/sessions.
        """
        raise NotImplementedError

    async def delete_current_auth_session(
        self,
        *,
        principal: object | None,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /auth/sessions/current.
        """
        raise NotImplementedError

    async def get_current_account(
        self,
        *,
        principal: object,
    ) -> models.CurrentAccount | HTTPResult[models.CurrentAccount] | Response:
        """
        Handle GET /auth/me.
        """
        raise NotImplementedError

    async def accept_organization_invitation(
        self,
        *,
        principal: object | None,
        body: models.InvitationAcceptance,
    ) -> models.Membership | HTTPResult[models.Membership] | Response:
        """
        Handle POST /auth/invitations/accept.
        """
        raise NotImplementedError

    async def list_organization_invitations(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> (
        models.OrganizationsOrganizationIdInvitationsGetResponse
        | HTTPResult[models.OrganizationsOrganizationIdInvitationsGetResponse]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/invitations.
        """
        raise NotImplementedError

    async def create_organization_invitation(
        self,
        *,
        principal: object,
        organization_id: int,
        body: models.InvitationCreate,
    ) -> models.IssuedInvitation | HTTPResult[models.IssuedInvitation] | Response:
        """
        Handle POST /organizations/{organizationId}/invitations.
        """
        raise NotImplementedError

    async def revoke_organization_invitation(
        self,
        *,
        principal: object,
        organization_id: int,
        invitation_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /organizations/{organizationId}/invitations/{invitationId}.
        """
        raise NotImplementedError

    async def revoke_organization_membership(
        self,
        *,
        principal: object,
        organization_id: int,
        user_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /organizations/{organizationId}/members/{userId}.
        """
        raise NotImplementedError
