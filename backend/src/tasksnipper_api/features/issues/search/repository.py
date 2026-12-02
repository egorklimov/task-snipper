from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from tasksnipper_api.access import VISIBLE_ISSUES, Workspace
from tasksnipper_api.features.issues.search.embeddings import OllamaEmbeddings, vector_parameter

_EXACT = text(f"""
    SELECT i.id, i.project_id, i.short_id, i.title
    {VISIBLE_ISSUES}
      AND (lower(i.short_id) = lower(:query) OR lower(i.title) = lower(:query))
    ORDER BY (i.project_id IS NOT DISTINCT FROM CAST(:preferred_project AS bigint)) DESC, i.id
    LIMIT 5
""")
_SEMANTIC = text(f"""
    SELECT i.id, i.project_id, i.short_id, i.title
    {VISIBLE_ISSUES}
      AND EXISTS (
        SELECT 1 FROM issue_embeddings e
        WHERE e.issue_id = i.id AND e.model = :model AND e.text_revision = i.text_revision
      )
    ORDER BY (
        SELECT e.embedding <=> CAST(CAST(:embedding AS text) AS vector)
        FROM issue_embeddings e
        WHERE e.issue_id = i.id AND e.model = :model AND e.text_revision = i.text_revision
    ) - CASE WHEN i.project_id = CAST(:preferred_project AS bigint) THEN 0.05 ELSE 0 END,
    i.id LIMIT 5
""")


@dataclass(frozen=True)
class IssueMatch:
    id: int
    project_id: int
    short_id: str
    title: str


class IssueSearch:
    def __init__(self, engine: AsyncEngine, embeddings: OllamaEmbeddings) -> None:
        self.sessions = async_sessionmaker(engine)
        self.embeddings = embeddings

    async def find(self, scope: Workspace, query: str) -> list[IssueMatch]:
        if not query:
            return []
        params = scope.params() | {"project_id": None, "preferred_project": scope.project_id}
        async with self.sessions() as session:
            exact = (await session.execute(_EXACT, params | {"query": query})).all()
        if exact:
            return [IssueMatch(*row) for row in exact]
        embedding = await self.embeddings.embed(query, query=True)
        async with self.sessions() as session:
            result = await session.execute(
                _SEMANTIC,
                params | {"model": self.embeddings.model, "embedding": vector_parameter(embedding)},
            )
            return [IssueMatch(*row) for row in result]
