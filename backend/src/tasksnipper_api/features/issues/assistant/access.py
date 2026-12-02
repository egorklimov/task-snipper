from tasksnipper_api.access import Workspace
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.service import UserService


class AssistantAccess:
    def __init__(self, users: UserService, projects: ProjectService) -> None:
        self.users = users
        self.projects = projects

    async def workspace(
        self, user_id: int, organization_id: int | None, project_id: int | None
    ) -> Workspace:
        try:
            user = await self.users.get_user(user_id)
        except LookupError as error:
            raise PermissionError("Assistant actor does not belong to this organization") from error
        if organization_id is not None and user.organization_id != organization_id:
            raise PermissionError("Assistant actor does not belong to this organization")

        workspace = Workspace(user.id, user.organization_id, project_id)
        if project_id is not None and not await self.projects.list_visible_projects(workspace):
            raise PermissionError("Assistant actor does not have access to this project")
        return workspace
