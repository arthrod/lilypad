"""Exporter implementation for OpenTelemetry exporters.

This module provides the export layer for sending OpenTelemetry span
events to the Lilypad ingestion endpoint. It wraps the Fern-generated
LilypadClient to provide the interface needed by OpenTelemetry exporters.
"""

from __future__ import annotations

import logging
import time
import traceback
from collections.abc import Sequence

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.util.types import AttributeValue

from ...._generated import (
    InstrumentationScope,
    KeyValue,
    KeyValueValue,
    Resource,
    ResourceSpans,
    ScopeSpans,
    Span,
    SpanStatus,
)
from ...._generated.client import Lilypad  # noqa: PLC2701
from ....errors import LilypadException

logger = logging.getLogger(__name__)


class ExportError(LilypadException):
    """Base exception for export-related errors."""

    pass


class NetworkError(ExportError):
    """Network-related export errors."""

    pass


class RateLimitError(ExportError):
    """Rate limiting errors from the server.

    Attributes:
        retry_after: Optional seconds to wait before retrying
    """

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class LilypadOTLPExporter(SpanExporter):
    """OTLP/HTTP exporter for completed spans.

    This exporter implements the OpenTelemetry SpanExporter interface
    for exporting completed spans in OTLP format over HTTP. It's
    designed to work with BatchSpanProcessor for efficient batching.

    This uses the Fern auto-generated client for sending converted spans.

    Attributes:
        exporter: Export client for sending events.
        timeout: Request timeout in seconds.
    """

    def __init__(
        self,
        client: Lilypad,
        timeout: float = 30.0,
        max_retry_attempts: int = 3,
    ) -> None:
        """Initialize the telemetry exporter.

        Args:
            client: The Fern-generated Lilypad client instance.
                    In the future, this will accept the enhanced client from lilypad.client
                    that provides error handling and caching capabilities.
            timeout: Request timeout in seconds for telemetry operations.
            max_retry_attempts: Maximum number of retry attempts for failed exports.
        """
        self.client = client
        self.timeout = timeout
        self.max_retry_attempts = max_retry_attempts

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        """Export a batch of spans to the telemetry endpoint.

        This is the standard OpenTelemetry export interface.

        Args:
            spans: Sequence of ReadableSpan objects to export.

        Returns:
            SpanExportResult indicating success or failure.
        """
        if not spans:
            return SpanExportResult.SUCCESS

        attempts = 0
        delay = 0.1

        while attempts < self.max_retry_attempts:
            try:
                otlp_data = self._convert_spans_to_otlp(spans)

                if not hasattr(self.client, "traces"):
                    logger.error(
                        "Lilypad client does not have traces endpoint - spans cannot be exported"
                    )
                    return SpanExportResult.FAILURE

                response = self.client.traces.create(resource_spans=otlp_data)

                if (
                    response
                    and hasattr(response, "partial_success")
                    and response.partial_success
                ):
                    partial_success = response.partial_success
                    if hasattr(partial_success, "rejected_spans"):
                        rejected = partial_success.rejected_spans
                        if rejected is not None and rejected > 0:
                            return SpanExportResult.FAILURE

                return SpanExportResult.SUCCESS

            except Exception as e:
                attempts += 1

                if attempts >= self.max_retry_attempts:
                    logger.error(
                        f"Failed to export spans after {attempts} attempts: {e}"
                    )
                    logger.error(f"Traceback:\n{traceback.format_exc()}")
                    return SpanExportResult.FAILURE

                logger.warning(
                    f"Export attempt {attempts} failed, retrying in {delay}s: {e}"
                )
                time.sleep(delay)
                delay = min(delay * 2, 5.0)

        return SpanExportResult.FAILURE

    def _convert_spans_to_otlp(
        self, spans: Sequence[ReadableSpan]
    ) -> list[ResourceSpans]:
        """Convert OpenTelemetry spans to OTLP format.

        Args:
            spans: Sequence of ReadableSpan objects.

        Returns:
            List of ResourceSpans in OTLP format.
        """
        resource_spans_map = {}

        for span in spans:
            context = span.get_span_context()
            if not context or not context.is_valid:
                logger.warning(f"Skipping span without valid context: {span.name}")
                continue

            resource_key = id(span.resource) if span.resource else "default"

            if resource_key not in resource_spans_map:
                resource = None
                if span.resource:
                    resource_attrs = []
                    for key, value in span.resource.attributes.items():
                        attr_value = self._convert_attribute_value(value)
                        resource_attrs.append(
                            KeyValue(
                                key=key,
                                value=attr_value,
                            )
                        )
                    resource = Resource(attributes=resource_attrs)

                resource_spans_map[resource_key] = {
                    "resource": resource,
                    "scope_spans": {},
                }

            scope_key = (
                span.instrumentation_scope.name
                if span.instrumentation_scope
                else "unknown"
            )

            if scope_key not in resource_spans_map[resource_key]["scope_spans"]:
                scope = None
                if span.instrumentation_scope:
                    scope = InstrumentationScope(
                        name=span.instrumentation_scope.name,
                        version=span.instrumentation_scope.version,
                    )

                resource_spans_map[resource_key]["scope_spans"][scope_key] = {
                    "scope": scope,
                    "spans": [],
                }

            otlp_span = self._convert_span(span)
            resource_spans_map[resource_key]["scope_spans"][scope_key]["spans"].append(
                otlp_span
            )

        result = []
        for resource_data in resource_spans_map.values():
            scope_spans = []
            for scope_data in resource_data["scope_spans"].values():
                scope_spans.append(
                    ScopeSpans(
                        scope=scope_data["scope"],
                        spans=scope_data["spans"],
                    )
                )

            result.append(
                ResourceSpans(
                    resource=resource_data["resource"],
                    scope_spans=scope_spans,
                )
            )

        return result

    def _convert_span(self, span: ReadableSpan) -> Span:
        """Convert a single ReadableSpan to OTLP format."""

        attributes = []
        if span.attributes:
            for key, value in span.attributes.items():
                attr_value = self._convert_attribute_value(value)
                attributes.append(
                    KeyValue(
                        key=key,
                        value=attr_value,
                    )
                )

        status = None
        if span.status:
            status = SpanStatus(
                code=span.status.status_code.value,
                message=span.status.description or "",
            )

        context = span.get_span_context()
        if not context or not context.is_valid:
            raise ValueError(f"Cannot export span without valid context: {span.name}")

        trace_id = format(context.trace_id, "032x")
        span_id = format(context.span_id, "016x")

        return Span(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=(
                format(span.parent.span_id, "016x")
                if span.parent and span.parent.span_id
                else None
            ),
            name=span.name,
            kind=span.kind.value if span.kind else 0,
            start_time_unix_nano=str(span.start_time) if span.start_time else "0",
            end_time_unix_nano=str(span.end_time) if span.end_time else "0",
            attributes=attributes or None,
            status=status,
        )

    def _convert_attribute_value(self, value: AttributeValue) -> KeyValueValue:
        """Convert OpenTelemetry AttributeValue to Lilypad API's KeyValueValue.

        This conversion is necessary because the Fern-generated API client
        expects KeyValueValue objects, not OpenTelemetry's AttributeValue types.

        Args:
            value: An OpenTelemetry AttributeValue (bool, int, float, str, or Sequence)

        Returns:
            A KeyValueValue object for the Lilypad API
        """
        if isinstance(value, bool):
            return KeyValueValue(bool_value=value)
        elif isinstance(value, int):
            return KeyValueValue(int_value=str(value))
        elif isinstance(value, float):
            return KeyValueValue(double_value=value)
        elif isinstance(value, str):
            return KeyValueValue(string_value=value)
        elif isinstance(value, Sequence) and not isinstance(value, str):
            return KeyValueValue(string_value=str(list(value)))
        else:
            return KeyValueValue(string_value=str(value))

    def shutdown(self) -> None:
        """Shutdown the exporter and clean up resources."""
        pass

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Force flush any pending data.

        Args:
            timeout_millis: Maximum time to wait in milliseconds.

        Returns:
            True if flush completed successfully.
        """
        return True
