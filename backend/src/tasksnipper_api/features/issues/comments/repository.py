from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from tasksnipper_api.features.issues.comments.models import Comment, CommentCreate, CommentUpdate
from tasksnipper_api.tables.issues import CommentRow


class CommentRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine)

    async def list_for_issue(self, issue_id: int) -> list[Comment]:
        query = (
            select(CommentRow)
            .where(CommentRow.issue_id == issue_id)
            .order_by(CommentRow.created_at, CommentRow.id)
        )
        async with self._sessions() as session:
            return [_to_comment(row) for row in await session.scalars(query)]

    async def get(self, issue_id: int, comment_id: int) -> Comment | None:
        query = select(CommentRow).where(
            CommentRow.issue_id == issue_id, CommentRow.id == comment_id
        )
        async with self._sessions() as session:
            row = await session.scalar(query)
            return _to_comment(row) if row is not None else None

    async def create(self, data: CommentCreate) -> Comment:
        query = (
            insert(CommentRow)
            .values(issue_id=data.issue_id, body=data.body, author_id=data.author_id)
            .returning(CommentRow)
        )
        async with self._sessions.begin() as session:
            try:
                result = await session.scalars(query)
            except IntegrityError as error:
                driver_error = error.orig.__cause__ if error.orig is not None else None
                if getattr(driver_error, "constraint_name", None) == "issue_comments_issue_id_fkey":
                    raise LookupError("Issue not found") from error
                raise
            return _to_comment(result.one())

    async def update(self, issue_id: int, comment_id: int, data: CommentUpdate) -> Comment | None:
        query = (
            update(CommentRow)
            .where(CommentRow.issue_id == issue_id, CommentRow.id == comment_id)
            .values(body=data.body, updated_at=func.now())
            .returning(CommentRow)
        )
        async with self._sessions.begin() as session:
            row = await session.scalar(query)
            return _to_comment(row) if row is not None else None

    async def delete(self, issue_id: int, comment_id: int) -> bool:
        query = (
            delete(CommentRow)
            .where(CommentRow.issue_id == issue_id, CommentRow.id == comment_id)
            .returning(CommentRow.id)
        )
        async with self._sessions.begin() as session:
            return await session.scalar(query) is not None


def _to_comment(row: CommentRow) -> Comment:
    return Comment(
        id=row.id,
        issue_id=row.issue_id,
        author_id=row.author_id,
        body=row.body,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
