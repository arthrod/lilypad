"""Shared test fixtures for OTEL exporters tests."""

import time
from unittest.mock import Mock

import pytest
from opentelemetry.trace import SpanContext, Status, StatusCode, SpanKind
from opentelemetry.sdk.trace import ReadableSpan


@pytest.fixture
def span():
    """Create a mock ReadableSpan for testing."""
    span = Mock(spec=ReadableSpan)
    span.name = "test_span"

    context = Mock(spec=SpanContext)
    context.trace_id = 0x0102030405060708090A0B0C0D0E0F10
    context.span_id = 0x0102030405060708
    context.is_remote = False
    context.trace_flags = 1
    context.trace_state = None

    span.context = context
    span.get_span_context = Mock(return_value=context)

    span.parent = None
    span.kind = SpanKind.SERVER
    span.start_time = int(time.time() * 1e9)
    span.end_time = int(time.time() * 1e9) + 1000000
    span.status = Mock(spec=Status)
    span.status.status_code = StatusCode.OK
    span.status.description = None
    span.attributes = {}
    span.events = []
    span.links = []
    span.resource = Mock()
    span.resource.attributes = {"service.name": "test-service"}
    span.instrumentation_scope = Mock()
    span.instrumentation_scope.name = "test-scope"
    span.instrumentation_scope.version = "1.0.0"
    return span
