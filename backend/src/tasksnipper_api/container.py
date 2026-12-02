from dataclasses import dataclass

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from tasksnipper_api.event_stream import EventStream
from tasksnipper_api.features.issues.comments.repository import CommentRepository
from tasksnipper_api.features.issues.comments.service import CommentService
from tasksnipper_api.features.issues.links.repository import IssueLinkRepository
from tasksnipper_api.features.issues.links.service import IssueLinkService
from tasksnipper_api.features.issues.repository import IssueRepository
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.issues.updates.models import ISSUE_EVENTS_CHANNEL, IssueEvent
from tasksnipper_api.features.organizations.analytics.broker import ReportDispatcher
from tasksnipper_api.features.organizations.analytics.events import (
    REPORT_EVENTS_CHANNEL,
    ReportReadyEvent,
)
from tasksnipper_api.features.organizations.analytics.repository import AnalyticsRepository
from tasksnipper_api.features.organizations.analytics.service import AnalyticsService
from tasksnipper_api.features.organizations.repository import OrganizationRepository
from tasksnipper_api.features.organizations.service import OrganizationService
from tasksnipper_api.features.projects.repository import ProjectRepository
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.repository import PostgresUserRepository
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.settings import Settings


@dataclass(frozen=True)
class ApplicationContainer:
    organizations: OrganizationService
    users: UserService
    projects: ProjectService
    issues: IssueService
    issue_comments: CommentService
    issue_links: IssueLinkService
    issue_updates: EventStream[IssueEvent]
    analytics: AnalyticsService
    analytics_updates: EventStream[ReportReadyEvent]
    report_dispatcher: ReportDispatcher

    @classmethod
    def create(cls, engine: AsyncEngine, redis: Redis, settings: Settings) -> ApplicationContainer:
        organization_repository = OrganizationRepository(engine)
        user_repository = PostgresUserRepository(engine)
        projects = ProjectService(ProjectRepository(engine))
        issue_repository = IssueRepository(
            engine,
            embedding_model=settings.assistant.embedding_model
            if settings.assistant.enabled
            else None,
        )
        analytics_repository = AnalyticsRepository(engine)
        return cls(
            organizations=OrganizationService(organization_repository),
            users=UserService(user_repository),
            projects=projects,
            issues=IssueService(issue_repository, projects=projects),
            issue_comments=CommentService(CommentRepository(engine), issues=issue_repository),
            issue_links=IssueLinkService(IssueLinkRepository(engine), issues=issue_repository),
            issue_updates=EventStream(
                engine, ISSUE_EVENTS_CHANNEL, IssueEvent, lambda event: event.organization_id
            ),
            analytics=AnalyticsService(
                analytics_repository, redis, settings.redis_cache.ttl_seconds
            ),
            analytics_updates=EventStream(
                engine, REPORT_EVENTS_CHANNEL, ReportReadyEvent, lambda event: event.organization_id
            ),
            report_dispatcher=ReportDispatcher(analytics_repository, settings),
        )
