from collections.abc import Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar

import httpx
from opentelemetry.trace import Span, SpanKind
from opentelemetry.util.types import AttributeValue

from tasksnipper_api.observability.telemetry import DURATION_BUCKETS, meter, observe

_INFERENCE_DURATION = meter.create_histogram(
    "gen_ai.client.inference.duration",
    unit="s",
    explicit_bucket_boundaries_advisory=DURATION_BUCKETS,
)
_EMBEDDING_DURATION = meter.create_histogram(
    "gen_ai.client.embeddings.duration",
    unit="s",
    explicit_bucket_boundaries_advisory=DURATION_BUCKETS,
)
_FIRST_CHUNK = meter.create_histogram(
    "gen_ai.client.inference.time_to_first_chunk",
    unit="s",
    explicit_bucket_boundaries_advisory=DURATION_BUCKETS,
)
_TOKEN_METRICS = {
    ("chat", "input"): meter.create_histogram(
        "gen_ai.client.inference.operation.input_tokens", unit="{token}"
    ),
    ("chat", "output"): meter.create_histogram(
        "gen_ai.client.inference.operation.output_tokens", unit="{token}"
    ),
    ("embeddings", "input"): meter.create_histogram(
        "gen_ai.client.embeddings.operation.input_tokens", unit="{token}"
    ),
}
AGENT_DURATION = meter.create_histogram(
    "gen_ai.invoke_agent.duration",
    unit="s",
    explicit_bucket_boundaries_advisory=(
        0.1,
        0.25,
        0.5,
        1,
        2.5,
        5,
        10,
        30,
        60,
        120,
        300,
        600,
        1800,
        3600,
        7200,
        21600,
        43200,
        86400,
    ),
)
TOOL_DURATION = meter.create_histogram(
    "gen_ai.execute_tool.duration",
    unit="s",
    explicit_bucket_boundaries_advisory=DURATION_BUCKETS,
)


_turn_attributes = ContextVar[Mapping[str, str] | None]("gen_ai_turn_attributes", default=None)


@contextmanager
def bind_turn(conversation_id: str, turn_id: str) -> Generator[Mapping[str, str]]:
    attributes = {
        "gen_ai.conversation.id": conversation_id,
        "tasksnipper.assistant.turn.id": turn_id,
    }
    token = _turn_attributes.set(attributes)
    try:
        yield attributes
    finally:
        _turn_attributes.reset(token)


def turn_attributes() -> Mapping[str, str]:
    return _turn_attributes.get() or {}


def dimensions(operation: str, model: str) -> dict[str, str]:
    return {
        "gen_ai.operation.name": operation,
        "gen_ai.provider.name": "ollama",
        "gen_ai.request.model": model,
    }


@contextmanager
def model_call(
    operation: str,
    model: str,
    endpoint: httpx.URL,
    *,
    streaming: bool = False,
    temperature: float | None = None,
) -> Generator[Span]:
    labels = dimensions(operation, model)
    attributes: dict[str, AttributeValue] = {**turn_attributes(), **labels}
    if endpoint.host:
        attributes["server.address"] = endpoint.host
    if endpoint.port is not None:
        attributes["server.port"] = endpoint.port
    if streaming:
        attributes["gen_ai.request.stream"] = True
    if temperature is not None:
        attributes["gen_ai.request.temperature"] = temperature
    with observe(
        f"{operation} {model}",
        _EMBEDDING_DURATION if operation == "embeddings" else _INFERENCE_DURATION,
        dimensions=labels,
        attributes=attributes,
        kind=SpanKind.CLIENT,
    ) as span:
        yield span


def record_usage(
    span: Span,
    labels: Mapping[str, str],
    *,
    response_model: str | None,
    input_tokens: int | None,
    output_tokens: int | None = None,
    finish_reason: str | None = None,
) -> None:
    if response_model:
        span.set_attribute("gen_ai.response.model", response_model)
        labels = {**labels, "gen_ai.response.model": response_model}
    if finish_reason:
        span.set_attribute("gen_ai.response.finish_reasons", [finish_reason])
    for token_type, count in (("input", input_tokens), ("output", output_tokens)):
        if count is not None:
            span.set_attribute(f"gen_ai.usage.{token_type}_tokens", count)
            _TOKEN_METRICS[(labels["gen_ai.operation.name"], token_type)].record(count, labels)


def record_first_chunk(model: str, delay: float) -> None:
    _FIRST_CHUNK.record(delay, dimensions("chat", model))
