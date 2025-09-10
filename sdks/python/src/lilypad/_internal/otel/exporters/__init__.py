"""Lilypad OpenTelemetry exporters for two-phase telemetry.

This package provides a two-phase export system for OpenTelemetry tracing:
1. Immediate start event transmission for real-time visibility
2. Batched end event transmission for efficiency
"""

from .processors import LilypadSpanProcessor
from .exporters import ImmediateStartExporter, LilypadOTLPExporter
from .transport import (
    TelemetryTransport,
    TransportError,
    NetworkError,
    RateLimitError,
)
from .types import (
    SpanEvent,
    SpanEventType,
    Status,
    SpanContextDict,
    Link,
)

__all__ = [
    "ImmediateStartExporter",
    "LilypadOTLPExporter",
    "LilypadSpanProcessor",
    "Link",
    "NetworkError",
    "RateLimitError",
    "SpanContextDict",
    "SpanEvent",
    "SpanEventType",
    "Status",
    "TelemetryTransport",
    "TransportError",
]
