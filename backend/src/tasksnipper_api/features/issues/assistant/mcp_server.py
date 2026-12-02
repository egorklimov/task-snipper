import asyncio

import httpx

from tasksnipper_api.database import create_database_engine
from tasksnipper_api.features.issues.assistant.access import AssistantAccess
from tasksnipper_api.features.issues.assistant.tools.registry import AssistantTools
from tasksnipper_api.features.issues.search.embeddings import OllamaEmbeddings
from tasksnipper_api.features.issues.search.repository import IssueSearch
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.settings import Settings


async def run() -> None:
    settings = Settings.load()
    config = settings.assistant
    if not config.enabled or config.user_id is None:
        raise RuntimeError("Enable the assistant and configure ASSISTANT_USER_ID")
    engine = create_database_engine(settings.get_db_url(), settings.api_db)
    try:
        async with httpx.AsyncClient(
            base_url=config.ollama_url, timeout=config.request_timeout
        ) as http:
            projects = ProjectService.from_engine(engine)
            issues = IssueService.from_engine(
                engine,
                embedding_model=config.embedding_model,
                projects=projects,
            )
            access = AssistantAccess(UserService.from_engine(engine), projects)
            search = IssueSearch(engine, OllamaEmbeddings(http, config.embedding_model))
            tools = AssistantTools(projects, issues, search, "/v1")
            workspace = await access.workspace(config.user_id, None, None)
            server = tools.server(workspace)
            await server.run_stdio_async()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run())
