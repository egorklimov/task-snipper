from asyncio import CancelledError
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from time import monotonic

from opentelemetry import metrics, trace
from opentelemetry.context import Context
from opentelemetry.trace import Link, Span, SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.util.types import Attributes

meter = metrics.get_meter("tasksnipper")
tracer = trace.get_tracer("tasksnipper")
_propagator = TraceContextTextMapPropagator()


def trace_carrier() -> dict[str, str]:
    carrier: dict[str, str] = {}
    _propagator.inject(carrier)
    return carrier


def trace_context(carrier: Mapping[str, str]) -> Context:
    return _propagator.extract(carrier, context=Context())


def trace_links(carrier: Mapping[str, str]) -> list[Link]:
    context = trace.get_current_span(trace_context(carrier)).get_span_context()
    return [Link(context)] if context.is_valid else []


@contextmanager
def observe(
    name: str,
    histogram: metrics.Histogram,
    *,
    dimensions: Mapping[str, str],
    context: Context | None = None,
    links: list[Link] | None = None,
    attributes: Attributes = None,
    kind: SpanKind = SpanKind.INTERNAL,
) -> Generator[Span]:
    started = monotonic()
    result = {"tasksnipper.outcome": "ok"}
    with tracer.start_as_current_span(
        name,
        attributes=attributes,
        context=context,
        links=links,
        kind=kind,
        record_exception=False,
        set_status_on_exception=False,
    ) as span:
        try:
            yield span
        except CancelledError:
            result["tasksnipper.outcome"] = "cancelled"
            raise
        except Exception as error:
            error_type = type(error).__name__
            result.update({"tasksnipper.outcome": "error", "error.type": error_type})
            span.set_attribute("error.type", error_type)
            span.set_status(StatusCode.ERROR)
            raise
        finally:
            histogram.record(monotonic() - started, {**dimensions, **result})


DURATION_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60)
ASSISTANT_CONFIRMATION_DURATION = meter.create_histogram(
    "tasksnipper.assistant.confirmation.duration",
    unit="s",
    explicit_bucket_boundaries_advisory=DURATION_BUCKETS,
)
ASSISTANT_QUEUE_DELAY = meter.create_histogram("tasksnipper.assistant.queue.delay", unit="s")
REPORT_DURATION = meter.create_histogram("tasksnipper.analytics.report.duration", unit="s")
REPORT_QUEUE_DELAY = meter.create_histogram("tasksnipper.analytics.queue.delay", unit="s")
RATE_LIMIT_WAIT = meter.create_histogram(
    "tasksnipper.ingestion.rate_limit.wait",
    unit="s",
    explicit_bucket_boundaries_advisory=DURATION_BUCKETS,
)
RATE_LIMIT_DECISIONS = meter.create_counter(
    "tasksnipper.ingestion.rate_limit.decisions", unit="{decision}"
)
PROVIDER_DURATION = meter.create_histogram(
    "tasksnipper.ingestion.provider.request.duration", unit="s"
)
EVENT_LOOP_LAG = meter.create_histogram(
    "tasksnipper.python.event_loop.lag",
    unit="s",
    explicit_bucket_boundaries_advisory=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1),
)
