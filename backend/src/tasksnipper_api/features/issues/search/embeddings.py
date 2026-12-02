import json
from collections.abc import Sequence

import httpx
from pydantic import BaseModel, FiniteFloat

from tasksnipper_api.observability.genai import dimensions, model_call, record_usage


class _EmbeddingResponse(BaseModel):
    embeddings: list[list[FiniteFloat]]
    model: str | None = None
    prompt_eval_count: int | None = None


class OllamaEmbeddings:
    def __init__(self, client: httpx.AsyncClient, model: str) -> None:
        self.client = client
        self.model = model

    async def embed(self, value: str, *, query: bool = False) -> list[float]:
        if query and self.model.startswith("qwen3-embedding"):
            value = (
                f"Instruct: Retrieve issue reports that describe the same problem\nQuery: {value}"
            )
        with model_call("embeddings", self.model, self.client.base_url) as span:
            span.set_attribute("tasksnipper.embedding.purpose", "query" if query else "index")
            response = await self.client.post(
                "/api/embed", json={"model": self.model, "input": value}
            )
            span.set_attribute("http.response.status_code", response.status_code)
            response.raise_for_status()
            payload = _EmbeddingResponse.model_validate_json(response.content)
            if len(payload.embeddings) != 1 or not any(payload.embeddings[0]):
                raise ValueError("Ollama returned an invalid embedding")
            record_usage(
                span,
                dimensions("embeddings", self.model),
                response_model=payload.model,
                input_tokens=payload.prompt_eval_count,
            )
            return payload.embeddings[0]


def vector_parameter(embedding: Sequence[float]) -> str:
    return json.dumps(list(embedding), allow_nan=False, separators=(",", ":"))
