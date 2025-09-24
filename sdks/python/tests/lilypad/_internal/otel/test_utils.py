"""Common test utilities for OpenTelemetry instrumentation tests."""

from typing import TypedDict

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.util.types import AttributeValue


class SpanStatus(TypedDict):
    """Span status information."""

    status_code: str
    description: str | None


class SpanEvent(TypedDict):
    """Span event information."""

    name: str
    attributes: dict[str, AttributeValue]


class SpanData(TypedDict):
    """Complete span data for testing."""

    name: str
    attributes: dict[str, AttributeValue]
    status: SpanStatus
    events: list[SpanEvent]


def extract_span_data(span: ReadableSpan) -> SpanData:
    """Extract serializable data from a span for snapshot testing.

    Args:
        span: The span to extract data from

    Returns:
        Dictionary containing span name, attributes, status, and events
    """
    return {
        "name": span.name,
        "attributes": dict(span.attributes) if span.attributes else {},
        "status": {
            "status_code": span.status.status_code.name,
            "description": span.status.description,
        },
        "events": [
            {
                "name": event.name,
                "attributes": dict(event.attributes) if event.attributes else {},
            }
            for event in span.events
        ],
    }
