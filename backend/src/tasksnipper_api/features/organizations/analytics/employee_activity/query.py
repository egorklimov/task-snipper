from datetime import UTC, datetime

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tasksnipper_api.generated import models as api
from tasksnipper_api.tables.issues import CommentRow, IssueRow
from tasksnipper_api.tables.users import UserRow


async def calculate(
    session: AsyncSession,
    organization_id: int,
    filters: api.OrganizationAnalyticsReportCreate,
) -> api.OrganizationAnalyticsEmployeeActivityResult:
    as_of = datetime.now(UTC)
    issues_in_period = (
        select(IssueRow.created_by)
        .where(
            IssueRow.organization_id == organization_id,
            IssueRow.created_at >= filters.created_from,
            IssueRow.created_at < filters.created_before,
        )
        .cte()
    )
    created = (
        select(issues_in_period.c.created_by, func.count().label("count"))
        .group_by(issues_in_period.c.created_by)
        .subquery()
    )
    commented = (
        select(CommentRow.author_id, func.count(distinct(CommentRow.issue_id)).label("count"))
        .join(IssueRow, IssueRow.id == CommentRow.issue_id)
        .where(
            IssueRow.organization_id == organization_id,
            CommentRow.created_at >= filters.created_from,
            CommentRow.created_at < filters.created_before,
        )
        .group_by(CommentRow.author_id)
        .subquery()
    )
    issue_count = func.coalesce(created.c.count, 0)
    comment_count = func.coalesce(commented.c.count, 0)
    query = (
        select(UserRow.id, UserRow.name, issue_count, comment_count)
        .outerjoin(created, created.c.created_by == UserRow.id)
        .outerjoin(commented, commented.c.author_id == UserRow.id)
        .where(UserRow.organization_id == organization_id, UserRow.account_type == "person")
        .order_by((issue_count + comment_count).desc(), UserRow.name, UserRow.id)
    )
    employees = [
        api.AnalyticsEmployeeActivity(
            userId=user,
            name=name,
            issuesCreated=opened,
            issuesCommentedOn=commented_on,
            activityIndex=opened + commented_on,
        )
        for user, name, opened, commented_on in (await session.execute(query)).tuples()
    ]
    return api.OrganizationAnalyticsEmployeeActivityResult(
        reportType="employee_activity",
        asOf=as_of,
        employees=employees,
    )
