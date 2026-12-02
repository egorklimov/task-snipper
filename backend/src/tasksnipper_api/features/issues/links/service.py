from tasksnipper_api.features.issues.links.models import InvalidIssueLink, IssueLinkCreate
from tasksnipper_api.features.issues.links.repository import IssueLinkRepository
from tasksnipper_api.features.issues.repository import IssueRepository


class IssueLinkService:
    def __init__(self, repository: IssueLinkRepository, *, issues: IssueRepository) -> None:
        self.repository = repository
        self._issues = issues

    async def link_issues(self, data: IssueLinkCreate) -> None:
        if data.source_issue_id == data.target_issue_id:
            raise InvalidIssueLink("An issue cannot link to itself")

        source = await self._issues.get(data.source_issue_id)
        target = await self._issues.get(data.target_issue_id)
        if source is None or target is None:
            raise LookupError("Issue not found")
        if source.project_id != target.project_id:
            raise InvalidIssueLink("Linked issues must belong to the same project")

        await self.repository.create(data, project_id=source.project_id)
