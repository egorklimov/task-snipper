from tasksnipper_api.features.issues.comments.models import Comment, CommentCreate, CommentUpdate
from tasksnipper_api.features.issues.comments.repository import CommentRepository
from tasksnipper_api.features.issues.repository import IssueRepository


class CommentService:
    def __init__(self, repository: CommentRepository, *, issues: IssueRepository) -> None:
        self.repository = repository
        self._issues = issues

    async def list_comments(self, issue_id: int) -> list[Comment]:
        if await self._issues.get(issue_id) is None:
            raise LookupError("Issue not found")
        return await self.repository.list_for_issue(issue_id)

    async def get_comment(self, issue_id: int, comment_id: int) -> Comment:
        comment = await self.repository.get(issue_id, comment_id)
        if comment is None:
            raise LookupError("Comment not found")
        return comment

    async def add_comment(self, data: CommentCreate) -> Comment:
        return await self.repository.create(data)

    async def update_comment(self, issue_id: int, comment_id: int, data: CommentUpdate) -> Comment:
        comment = await self.repository.update(issue_id, comment_id, data)
        if comment is None:
            raise LookupError("Comment not found")
        return comment

    async def delete_comment(self, issue_id: int, comment_id: int) -> None:
        if not await self.repository.delete(issue_id, comment_id):
            raise LookupError("Comment not found")
