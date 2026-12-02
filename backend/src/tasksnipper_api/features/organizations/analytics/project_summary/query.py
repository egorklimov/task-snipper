from datetime import UTC, datetime

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tasksnipper_api.generated import models as api
from tasksnipper_api.tables.issues import IssueRow
from tasksnipper_api.tables.projects import ProjectRow

CLOSED_STATUSES = ("done", "closed")


async def calculate(
    session: AsyncSession,
    organization_id: int,
    filters: api.OrganizationAnalyticsReportCreate,
) -> api.OrganizationAnalyticsProjectSummaryResult:
    as_of = datetime.now(UTC)
    query = (
        select(
            ProjectRow.id,
            ProjectRow.title,
            func.count(IssueRow.id),
            func.count(IssueRow.id).filter(IssueRow.status.in_(CLOSED_STATUSES)),
        )
        .outerjoin(
            IssueRow,
            and_(
                IssueRow.project_id == ProjectRow.id,
                IssueRow.organization_id == organization_id,
                IssueRow.created_at >= filters.created_from,
                IssueRow.created_at < filters.created_before,
            ),
        )
        .where(ProjectRow.organization_id == organization_id)
        .group_by(ProjectRow.id, ProjectRow.title)
        .order_by(ProjectRow.title, ProjectRow.id)
    )
    if filters.project_ids:
        query = query.where(ProjectRow.id.in_([item.root for item in filters.project_ids]))
    projects = [
        api.AnalyticsProjectTotals(
            projectId=project_id, title=title, issueCount=count, closedIssueCount=closed
        )
        for project_id, title, count, closed in (await session.execute(query)).tuples()
    ]
    return api.OrganizationAnalyticsProjectSummaryResult(
        reportType="project_summary",
        issueCount=sum(project.issue_count for project in projects),
        closedIssueCount=sum(project.closed_issue_count for project in projects),
        asOf=as_of,
        projects=projects,
    )
