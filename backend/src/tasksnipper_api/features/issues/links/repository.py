from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from tasksnipper_api.features.issues.links.models import InvalidIssueLink, IssueLinkCreate
from tasksnipper_api.tables.issues import IssueLinkRow, IssueLinkTypeRow


class IssueLinkRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine)

    async def create(self, data: IssueLinkCreate, *, project_id: int) -> None:
        async with self._sessions.begin() as session:
            link_type_id = await session.scalar(
                select(IssueLinkTypeRow.id).where(
                    IssueLinkTypeRow.project_id == project_id,
                    IssueLinkTypeRow.name == data.link_type,
                )
            )
            if link_type_id is None:
                raise InvalidIssueLink("Link type is unavailable for this project")

            query = insert(IssueLinkRow).values(
                project_id=project_id,
                source_issue_id=data.source_issue_id,
                target_issue_id=data.target_issue_id,
                link_type_id=link_type_id,
                comment=data.comment,
            )
            try:
                await session.execute(query)
            except IntegrityError as error:
                driver_error = error.orig.__cause__ if error.orig is not None else None
                constraint = getattr(driver_error, "constraint_name", None)
                if constraint in {
                    "issue_links_project_id_fkey",
                    "issue_links_source_issue_id_project_id_fkey",
                    "issue_links_target_issue_id_project_id_fkey",
                }:
                    raise LookupError("Issue not found") from error
                if constraint == "issue_links_link_type_id_project_id_fkey":
                    raise InvalidIssueLink("Link type is unavailable for this project") from error
                raise
