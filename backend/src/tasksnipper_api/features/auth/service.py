import re
from dataclasses import dataclass
from hashlib import sha256
from secrets import token_urlsafe

from anyio import CapacityLimiter, to_thread
from pwdlib import PasswordHash
from sqlalchemy.ext.asyncio import AsyncEngine

from tasksnipper_api.features.auth.accounts.repository import AccountRepository
from tasksnipper_api.features.auth.invitations.repository import InvitationRepository
from tasksnipper_api.features.auth.models import InvalidCredentials, Invitation
from tasksnipper_api.features.auth.sessions.repository import SessionRepository
from tasksnipper_api.settings import AuthSettings

_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


@dataclass(frozen=True)
class AuthenticatedSession:
    account_id: int
    token_hash: bytes


def token_hash(token: str) -> bytes | None:
    if _TOKEN.fullmatch(token) is None:
        return None
    return sha256(token.encode("ascii")).digest()


class AuthService:
    def __init__(
        self,
        accounts: AccountRepository,
        sessions: SessionRepository,
        invitations: InvitationRepository,
        settings: AuthSettings,
    ) -> None:
        self.accounts = accounts
        self.sessions = sessions
        self.invitations = invitations
        self.settings = settings
        self.passwords = PasswordHash.recommended()
        self._password_workers = CapacityLimiter(4)
        self._unknown_password_hash = self.passwords.hash(token_urlsafe(32))

    @classmethod
    def from_engine(cls, engine: AsyncEngine, settings: AuthSettings) -> AuthService:
        return cls(
            AccountRepository(engine),
            SessionRepository(engine),
            InvitationRepository(engine),
            settings,
        )

    async def resolve(self, token: str) -> AuthenticatedSession:
        digest = token_hash(token)
        account = await self.sessions.account_for_session(digest) if digest is not None else None
        if digest is None or account is None:
            raise InvalidCredentials("Sign in to continue")
        return AuthenticatedSession(account, digest)

    async def sign_in(self, email: str, password: str) -> str:
        credentials = await self.accounts.credentials(email.strip().lower())
        expected = credentials[1] if credentials is not None else self._unknown_password_hash
        valid = await to_thread.run_sync(
            self.passwords.verify, password, expected, limiter=self._password_workers
        )
        if not valid or credentials is None:
            raise InvalidCredentials("Invalid email or password")
        token = token_urlsafe(32)
        await self.sessions.create_session(
            credentials[0], sha256(token.encode()).digest(), self.settings.session_seconds
        )
        return token

    async def session_is_active(self, session: AuthenticatedSession) -> bool:
        account = await self.sessions.account_for_session(session.token_hash)
        return account == session.account_id

    async def sign_out(self, token: str | None) -> None:
        digest = token_hash(token) if token is not None else None
        if digest is not None:
            await self.sessions.revoke_session(digest)

    async def invite(
        self,
        org: int,
        email: str,
        role: str,
        *,
        invited_by: int | None,
        target: int | None,
    ) -> tuple[Invitation, str]:
        token = token_urlsafe(32)
        invitation = await self.invitations.create_invitation(
            org,
            email.strip().lower(),
            role,
            sha256(token.encode()).digest(),
            self.settings.invitation_seconds,
            invited_by=invited_by,
            target=target,
        )
        return invitation, token

    async def accept(
        self,
        token: str,
        session: AuthenticatedSession | None,
        name: str | None,
        password: str | None,
    ) -> tuple[int, int, str | None]:
        digest = token_hash(token)
        if digest is None:
            raise LookupError("Invitation is invalid or expired")
        raw_session = token_urlsafe(32) if session is None else None
        password_hash = (
            await to_thread.run_sync(self.passwords.hash, password, limiter=self._password_workers)
            if session is None and password and name and name.strip()
            else None
        )
        account, user = await self.invitations.accept_invitation(
            digest,
            session.account_id if session else None,
            name.strip() if name else None,
            password_hash,
            sha256(raw_session.encode()).digest() if raw_session else b"",
            self.settings.session_seconds,
        )
        return account, user, raw_session

    async def list_invitations(self, organization_id: int, actor: int) -> list[Invitation]:
        return await self.invitations.list_invitations(organization_id, actor)

    async def revoke_invitation(self, organization_id: int, invitation_id: int, actor: int) -> None:
        await self.invitations.revoke_invitation(organization_id, invitation_id, actor)

    async def revoke_membership(self, organization_id: int, user_id: int, actor: int) -> None:
        await self.invitations.revoke_membership(organization_id, user_id, actor)
