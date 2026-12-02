# TaskSnipper API

The `tasksnipper_api.generated.server` package serves the TaskSnipper API API with FastAPI.
datamodel-code-generator generated it from the OpenAPI document, together with the `tasksnipper_api.generated.models` models of the `pydantic_v2.BaseModel` backend.
Generation overwrites every file of the package, as it does the models: keep your code outside the package, in the `tasksnipper_api.generated.services` modules of [Next steps](#next-steps), and regenerate the package instead of editing it; see [Regenerating](#regenerating).

FastAPI server generation is experimental.
The server supports the `pydantic_v2.BaseModel` and `pydantic_v2.dataclass` model backends, while client generation supports all five.

## Next steps

`main.py` serves the application: it imports your implementation of each router group and your `authorize` function from the `tasksnipper_api.generated.services` package beside this package, and passes them to `create_app`.
Generation writes each of these modules that is missing, with a stub for each method that raises `NotImplementedError`, and never overwrites or deletes one.

| Module | File | Defines |
| --- | --- | --- |
| `tasksnipper_api.generated.services.authentication` | `../services/authentication.py` | `class Authentication(AuthenticationService[object])` |
| `tasksnipper_api.generated.services.organizations` | `../services/organizations.py` | `class Organizations(OrganizationsService[object])` |
| `tasksnipper_api.generated.services.issue_search` | `../services/issue_search.py` | `class IssueSearch(IssueSearchService[object])` |
| `tasksnipper_api.generated.services.issue_assistant` | `../services/issue_assistant.py` | `class IssueAssistant(IssueAssistantService[object])` |
| `tasksnipper_api.generated.services.organization_analytics` | `../services/organization_analytics.py` | `class OrganizationAnalytics(OrganizationAnalyticsService[object])` |
| `tasksnipper_api.generated.services.users` | `../services/users.py` | `class Users(UsersService[object])` |
| `tasksnipper_api.generated.services.projects` | `../services/projects.py` | `class Projects(ProjectsService[object])` |
| `tasksnipper_api.generated.services.issues` | `../services/issues.py` | `class Issues(IssuesService[object])` |
| `tasksnipper_api.generated.services.issue_links` | `../services/issue_links.py` | `class IssueLinks(IssueLinksService[object])` |
| `tasksnipper_api.generated.services.issue_comments` | `../services/issue_comments.py` | `class IssueComments(IssueCommentsService[object])` |
| `tasksnipper_api.generated.services.ingestion` | `../services/ingestion.py` | `class Ingestion(IngestionService[object])` |
| `tasksnipper_api.generated.services.issue_updates` | `../services/issue_updates.py` | `class IssueUpdates(IssueUpdatesService[object])` |
| `tasksnipper_api.generated.services.authorize` | `../services/authorize.py` | `def authorize(requirement_sets, credentials)` |

The file paths are relative to this README.
Replace each stub with your code, then run the application with an ASGI server, from the directory that holds the top-level package (add `--app-dir src` for a `src` layout):

```console
uv add uvicorn
uv run uvicorn tasksnipper_api.generated.server.main:app --reload
```

`fastapi dev` runs it too: `uv add "fastapi[standard]"`, then `uv run fastapi dev --entrypoint tasksnipper_api.generated.server.main:app` from the same directory, or `uv run --directory src fastapi dev --entrypoint tasksnipper_api.generated.server.main:app` for a `src` layout.
To pass other instances, such as fakes in tests, call `create_app` yourself; see [Implementing the services](#implementing-the-services).

### `tasksnipper_api.generated.services.authentication`

```python
"""Implement AuthenticationService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Authentication from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import AuthenticationService


class Authentication(AuthenticationService[object]):
    """Implement the authentication operations."""

    async def create_auth_session(
        self,
        *,
        body: models.PasswordSignIn,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle POST /auth/sessions.
        """
        raise NotImplementedError

    async def delete_current_auth_session(
        self,
        *,
        tasksnipper_session: str | None,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /auth/sessions/current.
        """
        raise NotImplementedError

    async def get_current_account(
        self,
        *,
        principal: object,
    ) -> models.CurrentAccount | HTTPResult[models.CurrentAccount] | Response:
        """
        Handle GET /auth/me.
        """
        raise NotImplementedError

    async def accept_organization_invitation(
        self,
        *,
        principal: object | None,
        body: models.InvitationAcceptance,
    ) -> models.Membership | HTTPResult[models.Membership] | Response:
        """
        Handle POST /auth/invitations/accept.
        """
        raise NotImplementedError

    async def list_organization_invitations(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> (
        models.OrganizationsOrganizationIdInvitationsGetResponse
        | HTTPResult[models.OrganizationsOrganizationIdInvitationsGetResponse]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/invitations.
        """
        raise NotImplementedError

    async def create_organization_invitation(
        self,
        *,
        principal: object,
        organization_id: int,
        body: models.InvitationCreate,
    ) -> models.IssuedInvitation | HTTPResult[models.IssuedInvitation] | Response:
        """
        Handle POST /organizations/{organizationId}/invitations.
        """
        raise NotImplementedError

    async def revoke_organization_invitation(
        self,
        *,
        principal: object,
        organization_id: int,
        invitation_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /organizations/{organizationId}/invitations/{invitationId}.
        """
        raise NotImplementedError

    async def revoke_organization_membership(
        self,
        *,
        principal: object,
        organization_id: int,
        user_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /organizations/{organizationId}/members/{userId}.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.organizations`

```python
"""Implement OrganizationsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Organizations from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import OrganizationsService


class Organizations(OrganizationsService[object]):
    """Implement the organizations operations."""

    async def list_organizations(
        self,
        *,
        principal: object,
        page: int,
        page_size: int,
    ) -> models.OrganizationPage | HTTPResult[models.OrganizationPage] | Response:
        """
        Handle GET /organizations.
        """
        raise NotImplementedError

    async def create_organization(
        self,
        *,
        principal: object,
        idempotency_key: UUID | None,
        body: models.OrganizationCreate,
    ) -> models.Organization | HTTPResult[models.Organization] | Response:
        """
        Handle POST /organizations.
        """
        raise NotImplementedError

    async def get_organization(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> models.Organization | HTTPResult[models.Organization] | Response:
        """
        Handle GET /organizations/{organizationId}.
        """
        raise NotImplementedError

    async def update_organization(
        self,
        *,
        principal: object,
        organization_id: int,
        body: models.OrganizationUpdate,
    ) -> models.Organization | HTTPResult[models.Organization] | Response:
        """
        Handle PATCH /organizations/{organizationId}.
        """
        raise NotImplementedError

    async def delete_organization(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /organizations/{organizationId}.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.issue_search`

```python
"""Implement IssueSearchService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueSearch from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueSearchService


class IssueSearch(IssueSearchService[object]):
    """Implement the issue_search operations."""

    async def get_issue_index_status(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> models.IssueIndexStatus | HTTPResult[models.IssueIndexStatus] | Response:
        """
        Handle GET /organizations/{organizationId}/search/indexing-status.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.issue_assistant`

```python
"""Implement IssueAssistantService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueAssistant from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueAssistantService


class IssueAssistant(IssueAssistantService[object]):
    """Implement the issue_assistant operations."""

    async def list_assistant_sessions(
        self,
        *,
        principal: object,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> models.AssistantSessionPage | HTTPResult[models.AssistantSessionPage] | Response:
        """
        Handle GET /organizations/{organizationId}/assistant/sessions.
        """
        raise NotImplementedError

    async def get_assistant_session(
        self,
        *,
        principal: object,
        organization_id: int,
        session_id: UUID,
    ) -> models.AssistantSessionDetail | HTTPResult[models.AssistantSessionDetail] | Response:
        """
        Handle GET /organizations/{organizationId}/assistant/sessions/{sessionId}.
        """
        raise NotImplementedError

    async def submit_assistant_turn(
        self,
        *,
        principal: object,
        organization_id: int,
        idempotency_key: UUID,
        body: models.AssistantChatRequest,
    ) -> models.AssistantTurnAccepted | HTTPResult[models.AssistantTurnAccepted] | Response:
        """
        Handle POST /organizations/{organizationId}/assistant/chat.
        """
        raise NotImplementedError

    async def get_assistant_turn(
        self,
        *,
        principal: object,
        organization_id: int,
        session_id: UUID,
        turn_id: UUID,
    ) -> models.AssistantSessionTurn | HTTPResult[models.AssistantSessionTurn] | Response:
        """
        Handle GET /organizations/{organizationId}/assistant/sessions/{sessionId}/turns/{turnId}.
        """
        raise NotImplementedError

    async def subscribe_to_assistant_turn(
        self,
        *,
        principal: object,
        organization_id: int,
        session_id: UUID,
        turn_id: UUID,
        after: str | None,
        last_event_id: str | None,
    ) -> (
        models.OrganizationsOrganizationIdAssistantSessionsSessionIdTurnsTurnIdEventsGetResponse
        | HTTPResult[
            models.OrganizationsOrganizationIdAssistantSessionsSessionIdTurnsTurnIdEventsGetResponse
        ]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/assistant/sessions/{sessionId}/turns/{turnId}/events.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.organization_analytics`

```python
"""Implement OrganizationAnalyticsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports OrganizationAnalytics from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import OrganizationAnalyticsService


class OrganizationAnalytics(OrganizationAnalyticsService[object]):
    """Implement the organization_analytics operations."""

    async def list_organization_analytics_reports(
        self,
        *,
        principal: object,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> (
        models.OrganizationAnalyticsReportPage
        | HTTPResult[models.OrganizationAnalyticsReportPage]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/analytics/reports.
        """
        raise NotImplementedError

    async def create_organization_analytics_report(
        self,
        *,
        principal: object,
        organization_id: int,
        idempotency_key: UUID | None,
        body: models.OrganizationAnalyticsReportCreate,
    ) -> (
        models.OrganizationAnalyticsReportAccepted
        | HTTPResult[models.OrganizationAnalyticsReportAccepted]
        | Response
    ):
        """
        Handle POST /organizations/{organizationId}/analytics/reports.
        """
        raise NotImplementedError

    async def get_organization_analytics_report(
        self,
        *,
        principal: object,
        organization_id: int,
        report_id: int,
    ) -> (
        models.OrganizationAnalyticsReport
        | HTTPResult[models.OrganizationAnalyticsReport]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/analytics/reports/{reportId}.
        """
        raise NotImplementedError

    async def subscribe_to_analytics_events(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> (
        models.OrganizationsOrganizationIdAnalyticsEventsGetResponse
        | HTTPResult[models.OrganizationsOrganizationIdAnalyticsEventsGetResponse]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/analytics/events.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.users`

```python
"""Implement UsersService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Users from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from pydantic import EmailStr
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import UsersService


class Users(UsersService[object]):
    """Implement the users operations."""

    async def create_user(
        self,
        *,
        principal: object,
        idempotency_key: UUID | None,
        body: models.UserCreate,
    ) -> models.User | HTTPResult[models.User] | Response:
        """
        Handle POST /users.
        """
        raise NotImplementedError

    async def find_user_by_email(
        self,
        *,
        principal: object,
        organization_id: int,
        email: EmailStr,
    ) -> models.User | HTTPResult[models.User] | Response:
        """
        Handle GET /users:by-email.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.projects`

```python
"""Implement ProjectsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Projects from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import ProjectsService


class Projects(ProjectsService[object]):
    """Implement the projects operations."""

    async def list_projects(
        self,
        *,
        principal: object,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> models.ProjectPage | HTTPResult[models.ProjectPage] | Response:
        """
        Handle GET /projects.
        """
        raise NotImplementedError

    async def create_project(
        self,
        *,
        principal: object,
        idempotency_key: UUID | None,
        body: models.ProjectCreate,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle POST /projects.
        """
        raise NotImplementedError

    async def get_project(
        self,
        *,
        principal: object,
        project_id: int,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle GET /projects/{projectId}.
        """
        raise NotImplementedError

    async def replace_project(
        self,
        *,
        principal: object,
        project_id: int,
        body: models.ProjectReplace,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle PUT /projects/{projectId}.
        """
        raise NotImplementedError

    async def update_project(
        self,
        *,
        principal: object,
        project_id: int,
        body: models.ProjectUpdate,
    ) -> models.Project | HTTPResult[models.Project] | Response:
        """
        Handle PATCH /projects/{projectId}.
        """
        raise NotImplementedError

    async def delete_project(
        self,
        *,
        principal: object,
        project_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /projects/{projectId}.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.issues`

```python
"""Implement IssuesService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Issues from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssuesService


class Issues(IssuesService[object]):
    """Implement the issues operations."""

    async def list_issues(
        self,
        *,
        principal: object,
        project_id: int,
        title: str | None,
        page: int,
        page_size: int,
    ) -> models.IssuePage | HTTPResult[models.IssuePage] | Response:
        """
        Handle GET /issues.
        """
        raise NotImplementedError

    async def create_issue(
        self,
        *,
        principal: object,
        body: models.IssueCreate,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle POST /issues.
        """
        raise NotImplementedError

    async def get_issue(
        self,
        *,
        principal: object,
        issue_id: int,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle GET /issues/{issueId}.
        """
        raise NotImplementedError

    async def update_issue(
        self,
        *,
        principal: object,
        issue_id: int,
        body: models.IssueUpdate,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle PATCH /issues/{issueId}.
        """
        raise NotImplementedError

    async def delete_issue(
        self,
        *,
        principal: object,
        issue_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /issues/{issueId}.
        """
        raise NotImplementedError

    async def change_issue_status(
        self,
        *,
        principal: object,
        issue_id: int,
        body: models.IssuesIssueIdStatusPatchRequest,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle PATCH /issues/{issueId}/status.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.issue_links`

```python
"""Implement IssueLinksService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueLinks from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueLinksService


class IssueLinks(IssueLinksService[object]):
    """Implement the issue_links operations."""

    async def link_issues(
        self,
        *,
        principal: object,
        issue_id: int,
        body: models.IssuesIssueIdLinksPostRequest,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle POST /issues/{issueId}/links.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.issue_comments`

```python
"""Implement IssueCommentsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueComments from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueCommentsService


class IssueComments(IssueCommentsService[object]):
    """Implement the issue_comments operations."""

    async def list_issue_comments(
        self,
        *,
        principal: object,
        issue_id: int,
    ) -> (
        models.IssuesIssueIdCommentsGetResponse
        | HTTPResult[models.IssuesIssueIdCommentsGetResponse]
        | Response
    ):
        """
        Handle GET /issues/{issueId}/comments.
        """
        raise NotImplementedError

    async def add_issue_comment(
        self,
        *,
        principal: object,
        issue_id: int,
        body: models.CommentCreate,
    ) -> models.Comment | HTTPResult[models.Comment] | Response:
        """
        Handle POST /issues/{issueId}/comments.
        """
        raise NotImplementedError

    async def get_issue_comment(
        self,
        *,
        principal: object,
        issue_id: int,
        comment_id: int,
    ) -> models.Comment | HTTPResult[models.Comment] | Response:
        """
        Handle GET /issues/{issueId}/comments/{commentId}.
        """
        raise NotImplementedError

    async def update_issue_comment(
        self,
        *,
        principal: object,
        issue_id: int,
        comment_id: int,
        body: models.CommentUpdate,
    ) -> models.Comment | HTTPResult[models.Comment] | Response:
        """
        Handle PATCH /issues/{issueId}/comments/{commentId}.
        """
        raise NotImplementedError

    async def delete_issue_comment(
        self,
        *,
        principal: object,
        issue_id: int,
        comment_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /issues/{issueId}/comments/{commentId}.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.ingestion`

```python
"""Implement IngestionService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Ingestion from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IngestionService


class Ingestion(IngestionService[object]):
    """Implement the ingestion operations."""

    async def list_ingestion_source_organizations(
        self,
        *,
        principal: object,
        provider: models.IngestionProvider,
        page_size: int,
        page_token: str | None,
    ) -> (
        models.IngestionSourceOrganizationPage
        | HTTPResult[models.IngestionSourceOrganizationPage]
        | Response
    ):
        """
        Handle GET /ingestion/sources/{provider}/organizations.
        """
        raise NotImplementedError

    async def list_ingestion_source_projects(
        self,
        *,
        principal: object,
        provider: models.IngestionProvider,
        source_organization_id: str,
        page_size: int,
        page_token: str | None,
    ) -> (
        models.IngestionSourceProjectPage | HTTPResult[models.IngestionSourceProjectPage] | Response
    ):
        """
        Handle GET /ingestion/sources/{provider}/organizations/{sourceOrganizationId}/projects.
        """
        raise NotImplementedError

    async def start_ingestion_import(
        self,
        *,
        principal: object,
        idempotency_key: UUID | None,
        body: models.IngestionImportCreate,
    ) -> models.IngestionImportAccepted | HTTPResult[models.IngestionImportAccepted] | Response:
        """
        Handle POST /ingestion/imports.
        """
        raise NotImplementedError

    async def get_ingestion_import(
        self,
        *,
        principal: object,
        import_id: int,
    ) -> models.IngestionImport | HTTPResult[models.IngestionImport] | Response:
        """
        Handle GET /ingestion/imports/{importId}.
        """
        raise NotImplementedError

    async def subscribe_to_import_events(
        self,
        *,
        principal: object,
        import_id: int,
    ) -> (
        models.IngestionImportsImportIdEventsGetResponse
        | HTTPResult[models.IngestionImportsImportIdEventsGetResponse]
        | Response
    ):
        """
        Handle GET /ingestion/imports/{importId}/events.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.issue_updates`

```python
"""Implement IssueUpdatesService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueUpdates from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueUpdatesService


class IssueUpdates(IssueUpdatesService[object]):
    """Implement the issue_updates operations."""

    async def subscribe_to_issue_events(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> (
        models.OrganizationsOrganizationIdIssuesEventsGetResponse
        | HTTPResult[models.OrganizationsOrganizationIdIssuesEventsGetResponse]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/issues/events.
        """
        raise NotImplementedError
```

### `tasksnipper_api.generated.services.authorize`

```python
"""Authorize the secured operations of tasksnipper_api.generated.server; tasksnipper_api.generated.server.main imports authorize from this module.

datamodel-code-generator wrote this module once, with a stub, and never overwrites it.
"""

from __future__ import annotations

from tasksnipper_api.generated.server import Credentials, RequirementSets


def authorize(requirement_sets: RequirementSets, credentials: Credentials) -> object:
    """Return the principal of the credentials, or raise HTTPException to refuse the request.

    A secured operation passes its requirement sets whose every scheme presented a credential, in declaration order,
    and the credentials by scheme name; its service method receives the principal as its principal argument.
    """
    raise NotImplementedError
```

## Dependencies

The package needs these distributions at run time:

- `fastapi>=0.141.1`
- `pydantic>=2.14.0`
- `typing-extensions>=4.16`
- `email-validator>=2.3`

Add them to your project with the command each generation prints:

```console
uv add "fastapi>=0.141.1" "pydantic>=2.14.0" "typing-extensions>=4.16" "email-validator>=2.3"
```

Running the application also needs an ASGI server: `uvicorn`, or `fastapi[standard]` for `fastapi dev`, as in [Next steps](#next-steps).

## Operations

| Service | Method | HTTP method | Path | Operation reference |
| --- | --- | --- | --- | --- |
| `AuthenticationService` | `create_auth_session` | POST | `/auth/sessions` | `/paths/~1auth~1sessions/post` |
| `AuthenticationService` | `delete_current_auth_session` | DELETE | `/auth/sessions/current` | `/paths/~1auth~1sessions~1current/delete` |
| `AuthenticationService` | `get_current_account` | GET | `/auth/me` | `/paths/~1auth~1me/get` |
| `AuthenticationService` | `accept_organization_invitation` | POST | `/auth/invitations/accept` | `/paths/~1auth~1invitations~1accept/post` |
| `AuthenticationService` | `list_organization_invitations` | GET | `/organizations/{organizationId}/invitations` | `/paths/~1organizations~1{organizationId}~1invitations/get` |
| `AuthenticationService` | `create_organization_invitation` | POST | `/organizations/{organizationId}/invitations` | `/paths/~1organizations~1{organizationId}~1invitations/post` |
| `AuthenticationService` | `revoke_organization_invitation` | DELETE | `/organizations/{organizationId}/invitations/{invitationId}` | `/paths/~1organizations~1{organizationId}~1invitations~1{invitationId}/delete` |
| `AuthenticationService` | `revoke_organization_membership` | DELETE | `/organizations/{organizationId}/members/{userId}` | `/paths/~1organizations~1{organizationId}~1members~1{userId}/delete` |
| `OrganizationsService` | `list_organizations` | GET | `/organizations` | `/paths/~1organizations/get` |
| `OrganizationsService` | `create_organization` | POST | `/organizations` | `/paths/~1organizations/post` |
| `OrganizationsService` | `get_organization` | GET | `/organizations/{organizationId}` | `/paths/~1organizations~1{organizationId}/get` |
| `OrganizationsService` | `update_organization` | PATCH | `/organizations/{organizationId}` | `/paths/~1organizations~1{organizationId}/patch` |
| `OrganizationsService` | `delete_organization` | DELETE | `/organizations/{organizationId}` | `/paths/~1organizations~1{organizationId}/delete` |
| `IssueSearchService` | `get_issue_index_status` | GET | `/organizations/{organizationId}/search/indexing-status` | `/paths/~1organizations~1{organizationId}~1search~1indexing-status/get` |
| `IssueAssistantService` | `list_assistant_sessions` | GET | `/organizations/{organizationId}/assistant/sessions` | `/paths/~1organizations~1{organizationId}~1assistant~1sessions/get` |
| `IssueAssistantService` | `get_assistant_session` | GET | `/organizations/{organizationId}/assistant/sessions/{sessionId}` | `/paths/~1organizations~1{organizationId}~1assistant~1sessions~1{sessionId}/get` |
| `IssueAssistantService` | `submit_assistant_turn` | POST | `/organizations/{organizationId}/assistant/chat` | `/paths/~1organizations~1{organizationId}~1assistant~1chat/post` |
| `IssueAssistantService` | `get_assistant_turn` | GET | `/organizations/{organizationId}/assistant/sessions/{sessionId}/turns/{turnId}` | `/paths/~1organizations~1{organizationId}~1assistant~1sessions~1{sessionId}~1turns~1{turnId}/get` |
| `IssueAssistantService` | `subscribe_to_assistant_turn` | GET | `/organizations/{organizationId}/assistant/sessions/{sessionId}/turns/{turnId}/events` | `/paths/~1organizations~1{organizationId}~1assistant~1sessions~1{sessionId}~1turns~1{turnId}~1events/get` |
| `OrganizationAnalyticsService` | `list_organization_analytics_reports` | GET | `/organizations/{organizationId}/analytics/reports` | `/paths/~1organizations~1{organizationId}~1analytics~1reports/get` |
| `OrganizationAnalyticsService` | `create_organization_analytics_report` | POST | `/organizations/{organizationId}/analytics/reports` | `/paths/~1organizations~1{organizationId}~1analytics~1reports/post` |
| `OrganizationAnalyticsService` | `get_organization_analytics_report` | GET | `/organizations/{organizationId}/analytics/reports/{reportId}` | `/paths/~1organizations~1{organizationId}~1analytics~1reports~1{reportId}/get` |
| `OrganizationAnalyticsService` | `subscribe_to_analytics_events` | GET | `/organizations/{organizationId}/analytics/events` | `/paths/~1organizations~1{organizationId}~1analytics~1events/get` |
| `UsersService` | `create_user` | POST | `/users` | `/paths/~1users/post` |
| `UsersService` | `find_user_by_email` | GET | `/users:by-email` | `/paths/~1users:by-email/get` |
| `ProjectsService` | `list_projects` | GET | `/projects` | `/paths/~1projects/get` |
| `ProjectsService` | `create_project` | POST | `/projects` | `/paths/~1projects/post` |
| `ProjectsService` | `get_project` | GET | `/projects/{projectId}` | `/paths/~1projects~1{projectId}/get` |
| `ProjectsService` | `replace_project` | PUT | `/projects/{projectId}` | `/paths/~1projects~1{projectId}/put` |
| `ProjectsService` | `update_project` | PATCH | `/projects/{projectId}` | `/paths/~1projects~1{projectId}/patch` |
| `ProjectsService` | `delete_project` | DELETE | `/projects/{projectId}` | `/paths/~1projects~1{projectId}/delete` |
| `IssuesService` | `list_issues` | GET | `/issues` | `/paths/~1issues/get` |
| `IssuesService` | `create_issue` | POST | `/issues` | `/paths/~1issues/post` |
| `IssuesService` | `get_issue` | GET | `/issues/{issueId}` | `/paths/~1issues~1{issueId}/get` |
| `IssuesService` | `update_issue` | PATCH | `/issues/{issueId}` | `/paths/~1issues~1{issueId}/patch` |
| `IssuesService` | `delete_issue` | DELETE | `/issues/{issueId}` | `/paths/~1issues~1{issueId}/delete` |
| `IssuesService` | `change_issue_status` | PATCH | `/issues/{issueId}/status` | `/paths/~1issues~1{issueId}~1status/patch` |
| `IssueLinksService` | `link_issues` | POST | `/issues/{issueId}/links` | `/paths/~1issues~1{issueId}~1links/post` |
| `IssueCommentsService` | `list_issue_comments` | GET | `/issues/{issueId}/comments` | `/paths/~1issues~1{issueId}~1comments/get` |
| `IssueCommentsService` | `add_issue_comment` | POST | `/issues/{issueId}/comments` | `/paths/~1issues~1{issueId}~1comments/post` |
| `IssueCommentsService` | `get_issue_comment` | GET | `/issues/{issueId}/comments/{commentId}` | `/paths/~1issues~1{issueId}~1comments~1{commentId}/get` |
| `IssueCommentsService` | `update_issue_comment` | PATCH | `/issues/{issueId}/comments/{commentId}` | `/paths/~1issues~1{issueId}~1comments~1{commentId}/patch` |
| `IssueCommentsService` | `delete_issue_comment` | DELETE | `/issues/{issueId}/comments/{commentId}` | `/paths/~1issues~1{issueId}~1comments~1{commentId}/delete` |
| `IngestionService` | `list_ingestion_source_organizations` | GET | `/ingestion/sources/{provider}/organizations` | `/paths/~1ingestion~1sources~1{provider}~1organizations/get` |
| `IngestionService` | `list_ingestion_source_projects` | GET | `/ingestion/sources/{provider}/organizations/{sourceOrganizationId}/projects` | `/paths/~1ingestion~1sources~1{provider}~1organizations~1{sourceOrganizationId}~1projects/get` |
| `IngestionService` | `start_ingestion_import` | POST | `/ingestion/imports` | `/paths/~1ingestion~1imports/post` |
| `IngestionService` | `get_ingestion_import` | GET | `/ingestion/imports/{importId}` | `/paths/~1ingestion~1imports~1{importId}/get` |
| `IngestionService` | `subscribe_to_import_events` | GET | `/ingestion/imports/{importId}/events` | `/paths/~1ingestion~1imports~1{importId}~1events/get` |
| `IssueUpdatesService` | `subscribe_to_issue_events` | GET | `/organizations/{organizationId}/issues/events` | `/paths/~1organizations~1{organizationId}~1issues~1events/get` |

`operation_dependencies` takes the method names, the keys of `OperationDependencies`; the per-operation generation settings, such as `--server-handler-modes`, take the operation references.

## Implementing the services

`services.py` declares a Protocol for each router group, with an abstract method for each operation of the group.
A method takes the operation's arguments as keywords, with `None` for an optional parameter or body the request omits, and returns the value to send, an `HTTPResult` with another declared status, headers, or both, or a `Response` sent as it is.
`main.py` passes an instance of each group's class to `create_app` under the group's name.
Subclass the Protocol, so that type checkers report a missing or mismatched method and Python refuses to create an instance while a method is missing; any other object with the same methods is checked where you pass it.
The package looks each method up when it registers the routes, and refuses a coroutine function where the operation's handler mode needs a plain method, or the reverse, and a method that cannot take the keyword arguments of its operation; type checkers check their types.
The Protocols of groups with secured operations take the type of the principal your `authorize` callback returns.

Call `create_app` yourself to pass other instances.
Tests pass fakes, as this pytest test does with FastAPI's `TestClient`, which needs `httpx2`: each fake subclasses your class of its group and overrides the methods the test calls.
An application that builds its services with arguments, such as a database pool or settings, calls `create_app` in a module of its own and runs that module's application instead of `main.py`'s.

```python
from fastapi.testclient import TestClient

from tasksnipper_api.generated.server import Credentials, RequirementSets, create_app
from tasksnipper_api.generated.services.authentication import Authentication
from tasksnipper_api.generated.services.organizations import Organizations
from tasksnipper_api.generated.services.issue_search import IssueSearch
from tasksnipper_api.generated.services.issue_assistant import IssueAssistant
from tasksnipper_api.generated.services.organization_analytics import OrganizationAnalytics
from tasksnipper_api.generated.services.users import Users
from tasksnipper_api.generated.services.projects import Projects
from tasksnipper_api.generated.services.issues import Issues
from tasksnipper_api.generated.services.issue_links import IssueLinks
from tasksnipper_api.generated.services.issue_comments import IssueComments
from tasksnipper_api.generated.services.ingestion import Ingestion
from tasksnipper_api.generated.services.issue_updates import IssueUpdates


class FakeAuthentication(Authentication):
    """Override the methods the test calls, such as `create_auth_session`."""


class FakeOrganizations(Organizations):
    """Override the methods the test calls, such as `list_organizations`."""


class FakeIssueSearch(IssueSearch):
    """Override the methods the test calls, such as `get_issue_index_status`."""


class FakeIssueAssistant(IssueAssistant):
    """Override the methods the test calls, such as `list_assistant_sessions`."""


class FakeOrganizationAnalytics(OrganizationAnalytics):
    """Override the methods the test calls, such as `list_organization_analytics_reports`."""


class FakeUsers(Users):
    """Override the methods the test calls, such as `create_user`."""


class FakeProjects(Projects):
    """Override the methods the test calls, such as `list_projects`."""


class FakeIssues(Issues):
    """Override the methods the test calls, such as `list_issues`."""


class FakeIssueLinks(IssueLinks):
    """Override the methods the test calls, such as `link_issues`."""


class FakeIssueComments(IssueComments):
    """Override the methods the test calls, such as `list_issue_comments`."""


class FakeIngestion(Ingestion):
    """Override the methods the test calls, such as `list_ingestion_source_organizations`."""


class FakeIssueUpdates(IssueUpdates):
    """Override the methods the test calls, such as `subscribe_to_issue_events`."""


def authorize(requirement_sets: RequirementSets, credentials: Credentials) -> object:
    ...


def test_app() -> None:
    with TestClient(create_app(authentication=FakeAuthentication(), organizations=FakeOrganizations(), issue_search=FakeIssueSearch(), issue_assistant=FakeIssueAssistant(), organization_analytics=FakeOrganizationAnalytics(), users=FakeUsers(), projects=FakeProjects(), issues=FakeIssues(), issue_links=FakeIssueLinks(), issue_comments=FakeIssueComments(), ingestion=FakeIngestion(), issue_updates=FakeIssueUpdates(), authorize=authorize)) as client:
        ...
```

`create_app` passes its other keyword arguments, such as `lifespan`, `middleware`, or `dependencies`, to `FastAPI`, over the title, version, and other metadata of the source document.
To keep your own `FastAPI` application, include the router:

```python
from fastapi import FastAPI

from tasksnipper_api.generated.server import build_router
from tasksnipper_api.generated.services.authentication import Authentication
from tasksnipper_api.generated.services.organizations import Organizations
from tasksnipper_api.generated.services.issue_search import IssueSearch
from tasksnipper_api.generated.services.issue_assistant import IssueAssistant
from tasksnipper_api.generated.services.organization_analytics import OrganizationAnalytics
from tasksnipper_api.generated.services.users import Users
from tasksnipper_api.generated.services.projects import Projects
from tasksnipper_api.generated.services.issues import Issues
from tasksnipper_api.generated.services.issue_links import IssueLinks
from tasksnipper_api.generated.services.issue_comments import IssueComments
from tasksnipper_api.generated.services.ingestion import Ingestion
from tasksnipper_api.generated.services.issue_updates import IssueUpdates
from tasksnipper_api.generated.services.authorize import authorize

app = FastAPI()
app.include_router(build_router(authentication=Authentication(), organizations=Organizations(), issue_search=IssueSearch(), issue_assistant=IssueAssistant(), organization_analytics=OrganizationAnalytics(), users=Users(), projects=Projects(), issues=Issues(), issue_links=IssueLinks(), issue_comments=IssueComments(), ingestion=Ingestion(), issue_updates=IssueUpdates(), authorize=authorize))
```

## Authentication

The secured operations use these security schemes:

- `SessionCookie`: an API key in the `tasksnipper_session` cookie

`security.py` declares one FastAPI dependency for each scheme; replace one with `app.dependency_overrides`, for example to read a scheme no FastAPI class reads.
Each secured operation calls `authorize` once with its requirement sets whose every scheme presented a credential, in declaration order, and the credentials by scheme name, and receives the principal it returns.
`authorize` checks the credentials, tokens, and scopes, and rejects a request by raising `HTTPException`, such as `403`; it may be a coroutine function.
A request that presents no complete requirement set answers `401`, unless the operation also accepts no credentials, in which case it receives `None`.
The package never contacts a token endpoint.

## Served OpenAPI document

`create_app` serves the part of the source document the selected operations use, which generation writes into `_generated/openapi.json`; the application reads it on the first request for it.
`_generated/openapi.json` is package data, so a distribution that holds the package must include it: Hatchling, uv_build, poetry-core, pdm-backend, and flit_core include it by default, while setuptools needs it in `package-data` or `MANIFEST.in`.
`create_app(..., source_openapi=False)` serves FastAPI's own document instead, built from the routes and the models they declare, in which an optional parameter or request body is `anyOf` of its type and `null`.
An application of your own that includes `build_router(...)` serves FastAPI's document unless it calls `serve_source_openapi(app)`, imported from `tasksnipper_api.generated.server`.

## Validation

The models are the contract: FastAPI validates parameters, bodies, and responses with the generated model types, so the model generation settings decide how strictly a value follows the OpenAPI document.
Parameter styles, parameter types, and media types that FastAPI cannot read, such as deepObject parameters or cookie arrays, strict integers, numbers, and booleans, text and binary bodies, and multipart forms, pass through generated adapters.
An adapter parses the HTTP syntax, then validates the value with the model's `TypeAdapter`; it answers `400` for malformed syntax, `415` for an undeclared media type, and `422`, with FastAPI's error records, for an invalid value.
A repeated single value is taken as FastAPI takes it, by adapters too: the last query value, cookie, form field, and object member, and the first header.
A cookie parameter with a single value arrives as the request sent it, without percent-decoding.
Adapters accept integers and numbers as JSON writes them and booleans as `true` or `false`, which is fewer spellings than FastAPI accepts for the parameters it reads.

## Production settings

A request that fails validation answers `422` with FastAPI's `{"detail": [...]}` records.
`create_app` keeps the `type`, `loc`, and `msg` of each record and leaves out the `input` and `ctx` FastAPI adds, and pydantic's `url`, so the response does not return the rejected value as such.
`loc` and `msg` are pydantic's and can still hold text the client chose: a mapping key or an unexpected field name, a discriminator tag, or the message of a validator of your own.
An application of your own that includes `build_router(...)` keeps FastAPI's records; register the same handler with `app.add_exception_handler(RequestValidationError, validation_error_handler)`, importing `validation_error_handler` from `tasksnipper_api.generated.server`.
To send other error bodies, pass FastAPI's `exception_handlers` to `create_app`; its entry for `RequestValidationError` replaces the package's.
A result that fails its response model answers `500` without details, and the error, with the values, goes to the server log, as in any FastAPI application.
`create_app(..., docs_url=None, redoc_url=None, openapi_url=None)` removes `/docs`, `/redoc`, and `/openapi.json`.
The `server` response header belongs to the ASGI server, not to the application: uvicorn leaves it out with `--no-server-header`.

## Regenerating

Run the same generation again whenever the OpenAPI document changes; the `--check` option reports the files it would change without writing them.
Generation overwrites every generated file, restoring any you edited or deleted, and never deletes one: delete the modules of removed operations yourself, which `--check` lists as extra files.
When an operation is added, removed, or changed, its method in `services.py` changes with it, so type checkers point at the implementations to update, and Python refuses to create an instance of a subclass that lacks a new method.
Generation writes only the missing modules of `tasksnipper_api.generated.services`: a new router group gets its module with stubs, and the module of a renamed or removed group stays for you to move or delete.
The `tasksnipper_api.generated.services` package belongs to this server alone, as the docstring of its `__init__.py` records: generation refuses another server package beside this one, in a later run or in the same batch, since that package would import its implementations from it too, whatever the docstring says.
Put each server package under a parent package of its own.
A server package renamed or moved within the parent package, or spelled from another import root, takes the package over while no other generated server package is beside it, and generation rewrites the docstring to name it, as `--check` reports and a notice says.
After a take-over, the modules of `tasksnipper_api.generated.services` still import the server package they were written for, as in `from <old package>.services import ...`: update those imports to `tasksnipper_api.generated.server` yourself, since generation never rewrites them.
Each generation prints the `uv add` command that adds the runtime dependencies of the package to your project;
run it again when a new version of datamodel-code-generator changes them.
