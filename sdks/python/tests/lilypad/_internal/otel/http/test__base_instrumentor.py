"""Tests for the base HTTP context instrumentor."""

from __future__ import annotations

import logging

import pytest
import requests
from inline_snapshot import snapshot
from opentelemetry import trace

from lilypad._internal.otel.http._base_instrumentor import (
    ContextInjectionSpec,
    HttpContextInstrumentor,
)
from lilypad._internal.otel.propagation import ContextPropagator

from .conftest import SingleHeaderCaptureSetup
from .utils import normalize_headers


class _TestInstrumentor(HttpContextInstrumentor):
    """Test implementation of HttpContextInstrumentor for requests."""

    @property
    def wrap_specs(self) -> tuple[ContextInjectionSpec, ...]:
        """Return specifications for wrapping requests.Session.request."""
        return (
            ContextInjectionSpec(
                target_cls=requests.Session,
                method_name="request",
                is_async=False,
                error_log_level=logging.WARNING,
                error_log_message_template="Failed to inject context: {exception_type}: {exception}",
            ),
        )

    @property
    def logger(self) -> logging.Logger:
        """Return test logger."""
        return logging.getLogger(__name__)

    @property
    def instrumented_log_message(self) -> str:
        """Return instrumented log message."""
        return "Test instrumentor enabled"

    @property
    def uninstrumented_log_message(self) -> str:
        """Return uninstrumented log message."""
        return "Test instrumentor disabled"

    def instrumentation_dependencies(self) -> list[str]:
        """Return instrumentation dependencies."""
        return ["requests"]


@pytest.fixture
def test_instrumentor() -> _TestInstrumentor:
    """Create a test instrumentor instance."""
    return _TestInstrumentor()


def test_custom_propagator(
    single_header_capture_fixture: SingleHeaderCaptureSetup,
    test_instrumentor: _TestInstrumentor,
) -> None:
    """Inject trace context using a custom propagator."""
    captured_headers, url = single_header_capture_fixture("/test")

    custom_propagator = ContextPropagator(set_global=False)
    test_instrumentor.instrument(propagator=custom_propagator)

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"), requests.Session() as session:
        response = session.get(url)

    assert response.status_code == 200

    normalized_headers = normalize_headers(captured_headers)
    assert normalized_headers == snapshot(
        {
            "Host": "<host>",
            "User-Agent": "<user-agent-requests>",
            "Accept-Encoding": "gzip, deflate",
            "Accept": "*/*",
            "Connection": "keep-alive",
            "Traceparent": "<traceparent>",
        }
    )

    test_instrumentor.uninstrument()
