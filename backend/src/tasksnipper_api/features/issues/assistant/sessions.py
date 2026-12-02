from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.access import Workspace
from tasksnipper_api.database import fetch_page
from tasksnipper_api.generated import models as api
from tasksnipper_api.observability.telemetry import (
    trace_carrier,
    trace_context,
    trace_links,
    tracer,
)
from tasksnipper_api.tables.assistant import AssistantSessionRow, TurnEvent, TurnRow

Status = api.AssistantTurnStatus
Stage = api.AssistantTurnStage
ACTIVE = (Status.queued, Status.running)
STATUS_EVENT = "assistant.turn.status"
DELTA_EVENT = "assistant.reply.delta"
SNAPSHOT_EVENT = "assistant.snapshot.required"


class SessionConflict(ValueError):
    pass


class ClaimLost(RuntimeError):
    pass


@dataclass(frozen=True)
class Claim:
    id: int
    turn_id: UUID
    session_id: UUID
    token: UUID
    scope: Workspace
    request: api.AssistantChatRequest
    trace_context: dict[str, str]
    created_at: datetime


@dataclass(frozen=True)
class TurnResult:
    text: str
    issues: list[api.AssistantIssueReference]
    pending: api.AssistantIssueDraft | None = None
    blocks: list[api.AssistantTurnBlock] = field(default_factory=list[api.AssistantTurnBlock])


@dataclass(frozen=True)
class TurnHistory:
    messages: list[dict[str, object]]
    pending_draft: api.AssistantIssueDraft | None


class AssistantSessions:
    def __init__(self, engine: AsyncEngine) -> None:
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def submit(
        self, scope: Workspace, idempotency_key: UUID, request: api.AssistantChatRequest
    ) -> TurnRow:
        payload = request.model_dump(mode="json", by_alias=True, exclude_none=True)
        async with self.sessions.begin() as session:
            # Serialize retries even if the request has no session ID yet.
            await session.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                {"key": f"assistant:{scope.organization_id}:{scope.user_id}:{idempotency_key}"},
            )
            previous = await session.scalar(
                select(TurnRow).where(
                    TurnRow.organization_id == scope.organization_id,
                    TurnRow.user_id == scope.user_id,
                    TurnRow.idempotency_key == idempotency_key,
                )
            )
            if previous is not None:
                if previous.request != payload:
                    raise SessionConflict("The idempotency key has different input")
                return previous

            links = trace_links(trace_carrier())
            if request.session_id is None:
                if request.confirmed_issue is not None:
                    raise SessionConflict("An existing session is required to confirm a draft")
                chat = AssistantSessionRow(
                    id=uuid4(),
                    organization_id=scope.organization_id,
                    user_id=scope.user_id,
                    project_id=scope.project_id,
                    title=request.message[:120],
                )
                session.add(chat)
                await session.flush()
            else:
                chat = await self._owned(session, scope, request.session_id, lock=True)
                if request.project_id is not None and request.project_id != chat.project_id:
                    raise ValueError("The project is fixed for this assistant session")
                if (
                    await session.scalar(
                        select(TurnRow.id).where(
                            TurnRow.session_id == chat.id, TurnRow.status.in_(ACTIVE)
                        )
                    )
                    is not None
                ):
                    raise SessionConflict("A turn is already running for this assistant session")
                if request.confirmed_issue is not None:
                    latest = await session.scalar(
                        select(TurnRow)
                        .where(TurnRow.session_id == chat.id, TurnRow.status == Status.succeeded)
                        .order_by(TurnRow.id.desc())
                        .limit(1)
                    )
                    if (
                        latest is None
                        or latest.pending_issue is None
                        or latest.pending_issue.get("draftId")
                        != str(request.confirmed_issue.draft_id)
                    ):
                        raise SessionConflict("This assistant draft is no longer pending")
                    links.extend(trace_links(latest.trace_context))

            if not chat.trace_context:
                with tracer.start_as_current_span(
                    "assistant.session.start",
                    attributes={"gen_ai.conversation.id": str(chat.id)},
                    record_exception=False,
                ):
                    chat.trace_context = trace_carrier()

            turn_id = uuid4()
            with tracer.start_as_current_span(
                "assistant.turn.accept",
                context=trace_context(chat.trace_context) if chat.trace_context else None,
                links=links,
                attributes={
                    "gen_ai.conversation.id": str(chat.id),
                    "tasksnipper.assistant.turn.id": str(turn_id),
                },
                record_exception=False,
            ):
                row = TurnRow(
                    turn_id=turn_id,
                    session_id=chat.id,
                    organization_id=scope.organization_id,
                    user_id=scope.user_id,
                    idempotency_key=idempotency_key,
                    request=payload,
                    trace_context=trace_carrier(),
                )
                session.add(row)
                await session.flush()
                chat.updated_at = row.created_at
                _event(session, row, STATUS_EVENT, status=Status.queued)
                return row

    async def get(self, scope: Workspace, session_id: UUID) -> AssistantSessionRow:
        async with self.sessions() as session:
            return await self._owned(session, scope, session_id)

    async def list(
        self, scope: Workspace, page: int, page_size: int
    ) -> tuple[Sequence[AssistantSessionRow], bool]:
        async with self.sessions() as session:
            return await fetch_page(
                session,
                select(AssistantSessionRow)
                .where(
                    AssistantSessionRow.organization_id == scope.organization_id,
                    AssistantSessionRow.user_id == scope.user_id,
                )
                .order_by(AssistantSessionRow.updated_at.desc(), AssistantSessionRow.id),
                page=page,
                page_size=page_size,
            )

    async def turns(self, session_id: UUID) -> list[api.AssistantSessionTurn]:
        async with self.sessions() as session:
            rows = await session.scalars(
                select(TurnRow).where(TurnRow.session_id == session_id).order_by(TurnRow.id)
            )
            return [snapshot(row) for row in rows]

    async def history(self, claim: Claim) -> TurnHistory:
        async with self.sessions() as session:
            rows = list(
                await session.scalars(
                    select(TurnRow)
                    .where(
                        TurnRow.session_id == claim.session_id,
                        TurnRow.id < claim.id,
                        TurnRow.status == Status.succeeded,
                    )
                    .order_by(TurnRow.id.desc())
                    .limit(6)
                )
            )
        messages: list[dict[str, object]] = []
        for prior in reversed(rows):
            messages.extend(
                (
                    {"role": "user", "content": str(prior.request["message"])[:1500]},
                    {"role": "assistant", "content": prior.reply[:1500]},
                )
            )
        pending = rows[0].pending_issue if rows else None
        return TurnHistory(
            messages, api.AssistantIssueDraft.model_validate(pending) if pending else None
        )

    async def turn(self, session_id: UUID, turn_id: UUID) -> TurnRow:
        async with self.sessions() as session:
            result = await session.scalar(
                select(TurnRow).where(TurnRow.session_id == session_id, TurnRow.turn_id == turn_id)
            )
            if result is None:
                raise LookupError("Assistant turn not found")
            return result

    async def events(self, row: TurnRow, after: int) -> list[TurnEvent]:
        async with self.sessions() as session:
            return list(
                await session.scalars(
                    select(TurnEvent)
                    .where(
                        TurnEvent.turn_id == row.id,
                        TurnEvent.sequence > after,
                        TurnEvent.sequence <= row.last_event_id,
                    )
                    .order_by(TurnEvent.sequence)
                )
            )

    async def claim_next(self, timeout: float) -> Claim | None:
        async with self.sessions.begin() as session:
            row = await session.scalar(
                select(TurnRow)
                .where(
                    or_(
                        TurnRow.status == Status.queued,
                        (TurnRow.status == Status.running) & (TurnRow.claim_until <= func.now()),
                    )
                )
                .order_by(TurnRow.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if row is None:
                return None
            if row.status == Status.running:
                row.replay_floor = row.last_event_id
                await session.execute(delete(TurnEvent).where(TurnEvent.turn_id == row.id))
                row.reply = ""
                _event(session, row, SNAPSHOT_EVENT)
            token = uuid4()
            row.status = Status.running
            row.stage = None
            row.claim_token = token
            row.claim_until = datetime.now(UTC) + timedelta(seconds=timeout + 15)
            chat = await session.get(AssistantSessionRow, row.session_id)
            if chat is None:
                return None
            _event(session, row, STATUS_EVENT, status=Status.running)
            return Claim(
                row.id,
                row.turn_id,
                row.session_id,
                token,
                Workspace(row.user_id, row.organization_id, chat.project_id),
                api.AssistantChatRequest.model_validate(row.request),
                row.trace_context,
                row.created_at,
            )

    async def stage(self, claim: Claim, stage: Stage) -> None:
        async with self.sessions.begin() as session:
            row = await self._claimed(session, claim)
            if row.stage != stage:
                row.stage = stage
                _event(session, row, STATUS_EVENT, status=Status.running, stage=stage)

    async def delta(self, claim: Claim, delta: str) -> None:
        async with self.sessions.begin() as session:
            row = await self._claimed(session, claim)
            row.reply += delta
            _event(session, row, DELTA_EVENT, delta=delta)

    async def complete(
        self, claim: Claim, commit: Callable[[AsyncSession], Awaitable[TurnResult]]
    ) -> TurnResult:
        async with self.sessions.begin() as session:
            row = await self._claimed(session, claim)
            result = await commit(session)
            if not row.reply and result.text:
                _event(session, row, DELTA_EVENT, delta=result.text)
            row.reply = result.text
            row.issues = [issue.model_dump(mode="json", by_alias=True) for issue in result.issues]
            row.blocks = [block.model_dump(mode="json", by_alias=True) for block in result.blocks]
            row.pending_issue = (
                result.pending.model_dump(mode="json", by_alias=True) if result.pending else None
            )
            self._terminal(session, row, Status.succeeded)
            chat = await session.get(AssistantSessionRow, row.session_id)
            if chat is not None:
                chat.updated_at = row.updated_at
        return result

    async def fail(self, claim: Claim, reason: str) -> None:
        async with self.sessions.begin() as session:
            row = await self._claimed(session, claim)
            row.failure_reason = reason
            self._terminal(session, row, Status.failed)

    @staticmethod
    def _terminal(session: AsyncSession, row: TurnRow, status: Status) -> None:
        row.status = status
        row.stage = None
        row.claim_token = None
        row.claim_until = None
        _event(session, row, STATUS_EVENT, status=status)

    @staticmethod
    async def _owned(
        session: AsyncSession, scope: Workspace, session_id: UUID, *, lock: bool = False
    ) -> AssistantSessionRow:
        query = select(AssistantSessionRow).where(
            AssistantSessionRow.id == session_id,
            AssistantSessionRow.organization_id == scope.organization_id,
            AssistantSessionRow.user_id == scope.user_id,
        )
        row = await session.scalar(query.with_for_update() if lock else query)
        if row is None:
            raise LookupError("Assistant session not found")
        return row

    @staticmethod
    async def _claimed(session: AsyncSession, claim: Claim) -> TurnRow:
        row = await session.get(TurnRow, claim.id, with_for_update=True)
        if row is None or row.claim_token != claim.token:
            raise ClaimLost("Assistant turn is no longer claimed")
        return row


def event_ids(row: TurnRow) -> dict[str, object]:
    return {
        "organizationId": row.organization_id,
        "sessionId": str(row.session_id),
        "turnId": str(row.turn_id),
    }


def _event(session: AsyncSession, row: TurnRow, name: str, **data: object) -> None:
    row.last_event_id += 1
    row.updated_at = datetime.now(UTC)
    session.add(
        TurnEvent(
            turn_id=row.id,
            sequence=row.last_event_id,
            name=name,
            data=event_ids(row) | data,
        )
    )


def snapshot(row: TurnRow) -> api.AssistantSessionTurn:
    return api.AssistantSessionTurn.model_validate(
        {
            "sessionId": row.session_id,
            "turnId": row.turn_id,
            "message": row.request["message"],
            "status": row.status,
            "stage": row.stage,
            "reply": row.reply,
            "issues": row.issues,
            "blocks": row.blocks,
            "pendingIssue": row.pending_issue,
            "failureReason": row.failure_reason,
            "lastEventId": str(row.last_event_id),
            "createdAt": row.created_at,
            "updatedAt": row.updated_at,
        }
    )
