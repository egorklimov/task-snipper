from typing import override

from fastapi import HTTPException, Request, Response

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.models import (
    InvalidCredentials,
    Invitation,
    InvitationConflict,
    Membership,
)
from tasksnipper_api.features.auth.service import AuthenticatedSession, AuthService
from tasksnipper_api.generated import models as api
from tasksnipper_api.generated.server import Credentials, HTTPResult, RequirementSets
from tasksnipper_api.generated.server.services import AuthenticationService

_COOKIE = "tasksnipper_session"
_NO_STORE = {"Cache-Control": "no-store"}
_TEST_SESSION = "integration-test-only"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class SessionSecurity:
    def __init__(self, service: AuthService, *, required: bool) -> None:
        self.service = service
        self.required = required

    async def authorize(
        self, _: RequirementSets, credentials: Credentials
    ) -> AuthenticatedSession | None:
        value = credentials.get("SessionCookie")
        if not self.required and value == _TEST_SESSION:
            return None
        return await self.authenticate(value if isinstance(value, str) else None)

    async def authenticate(self, token: str | None) -> AuthenticatedSession | None:
        if not self.required and token == _TEST_SESSION:
            return None
        try:
            if token is None:
                raise InvalidCredentials("Sign in to continue")
            return await self.service.resolve(token)
        except InvalidCredentials as error:
            raise HTTPException(401, str(error), headers={"WWW-Authenticate": "APIKey"}) from error

    async def require_same_origin(self, request: Request) -> None:
        if not self.required or request.method in _SAFE_METHODS:
            return
        origin = request.headers.get("origin")
        expected = self.service.settings.origin or f"{request.url.scheme}://{request.url.netloc}"
        if origin is not None:
            allowed = origin == expected.rstrip("/")
        else:
            allowed = request.headers.get("x-csrf-protection") == "1"
        if not allowed:
            raise HTTPException(403, "Request origin was not accepted")


def integration_test_cookie() -> str:
    return _TEST_SESSION


class AuthController(AuthenticationService[AuthenticatedSession | None]):
    def __init__(self, service: AuthService, authorization: Authorization) -> None:
        self.service = service
        self.authorization = authorization

    def _session_response(self, token: str | None) -> Response:
        response = Response(status_code=204, headers=_NO_STORE)
        options = self.service.settings
        if token is None:
            response.delete_cookie(_COOKIE, secure=options.secure_cookie, httponly=True)
        else:
            response.set_cookie(
                _COOKIE,
                token,
                max_age=options.session_seconds,
                secure=options.secure_cookie,
                httponly=True,
                samesite="lax",
            )
        return response

    @override
    async def create_auth_session(self, *, body: api.PasswordSignIn) -> Response:
        try:
            token = await self.service.sign_in(str(body.email), body.password.get_secret_value())
        except InvalidCredentials as error:
            raise HTTPException(401, str(error)) from error
        return self._session_response(token)

    @override
    async def delete_current_auth_session(self, *, tasksnipper_session: str | None) -> Response:
        await self.service.sign_out(tasksnipper_session)
        return self._session_response(None)

    @override
    async def get_current_account(
        self, *, principal: AuthenticatedSession | None
    ) -> HTTPResult[api.CurrentAccount]:
        account = _account_id(principal)
        memberships = await self.authorization.memberships(account)
        return HTTPResult(
            status_code=200,
            body=api.CurrentAccount(
                accountId=account, memberships=list(map(_to_membership, memberships))
            ),
            headers=_NO_STORE,
        )

    @override
    async def accept_organization_invitation(
        self,
        *,
        principal: AuthenticatedSession | None,
        body: api.InvitationAcceptance,
    ) -> HTTPResult[api.Membership]:
        if principal is None and (not body.name or not body.name.strip() or body.password is None):
            raise HTTPException(422, "Provide a name and a password to register")
        try:
            account, user, token = await self.service.accept(
                body.token,
                principal,
                body.name,
                body.password.get_secret_value() if body.password is not None else None,
            )
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        except InvitationConflict as error:
            raise HTTPException(409, str(error)) from error
        except InvalidCredentials as error:
            raise HTTPException(403, str(error)) from error
        memberships = await self.authorization.memberships(account)
        membership = next((member for member in memberships if member.user_id == user), None)
        if membership is None:
            raise HTTPException(403, "Workspace access was revoked")
        headers = dict(_NO_STORE)
        if token is not None:
            headers["Set-Cookie"] = self._session_response(token).headers["set-cookie"]
        return HTTPResult(status_code=200, body=_to_membership(membership), headers=headers)

    async def _admin(self, principal: AuthenticatedSession | None, org: int) -> int:
        _account_id(principal)
        member = await self.authorization.organization(principal, org, admin=True)
        assert member is not None
        return member.user_id

    @override
    async def list_organization_invitations(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
    ) -> api.OrganizationsOrganizationIdInvitationsGetResponse:
        actor = await self._admin(principal, organization_id)
        try:
            invitations = await self.service.list_invitations(organization_id, actor)
        except PermissionError as error:
            raise HTTPException(403, str(error)) from error
        return api.OrganizationsOrganizationIdInvitationsGetResponse(
            root=list(map(_to_invitation, invitations))
        )

    @override
    async def create_organization_invitation(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        body: api.InvitationCreate,
    ) -> HTTPResult[api.IssuedInvitation]:
        actor = await self._admin(principal, organization_id)
        try:
            invitation, token = await self.service.invite(
                organization_id,
                str(body.email),
                str(body.role or "member"),
                invited_by=actor,
                target=body.target_user_id,
            )
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        except InvitationConflict as error:
            raise HTTPException(409, str(error)) from error
        except PermissionError as error:
            raise HTTPException(403, str(error)) from error
        return HTTPResult(
            status_code=201,
            body=api.IssuedInvitation(invitation=_to_invitation(invitation), token=token),
            headers=_NO_STORE,
        )

    @override
    async def revoke_organization_invitation(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        invitation_id: int,
    ) -> None:
        actor = await self._admin(principal, organization_id)
        try:
            await self.service.revoke_invitation(organization_id, invitation_id, actor)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        except PermissionError as error:
            raise HTTPException(403, str(error)) from error

    @override
    async def revoke_organization_membership(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        user_id: int,
    ) -> None:
        actor = await self._admin(principal, organization_id)
        try:
            await self.service.revoke_membership(organization_id, user_id, actor)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        except InvitationConflict as error:
            raise HTTPException(409, str(error)) from error
        except PermissionError as error:
            raise HTTPException(403, str(error)) from error


def _account_id(principal: AuthenticatedSession | None) -> int:
    if principal is None:
        raise HTTPException(401, "Sign in to continue")
    return principal.account_id


def _to_membership(member: Membership) -> api.Membership:
    return api.Membership(
        userId=member.user_id,
        organizationId=member.organization_id,
        roles=member.roles,
    )


def _to_invitation(item: Invitation) -> api.OrganizationInvitation:
    return api.OrganizationInvitation(
        id=item.id,
        email=item.email,
        role=item.role,
        expiresAt=item.expires_at,
        targetUserId=item.target_user_id,
    )
