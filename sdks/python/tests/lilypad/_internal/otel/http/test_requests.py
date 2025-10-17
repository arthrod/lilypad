"""Tests for requests instrumentation."""

from __future__ import annotations

import requests
from inline_snapshot import snapshot
from opentelemetry import trace

from lilypad._internal.otel.http.requests import (
    RequestsInstrumentor,
    instrument_requests,
    uninstrument_requests,
)

from .conftest import HeaderCaptureSetup, SingleHeaderCaptureSetup
from .utils import (
    MockDictHeaders,
    normalize_headers,
    trace_id_from_traceparent,
)


def test_requests_handles_none_headers(
    single_header_capture_fixture: SingleHeaderCaptureSetup,
) -> None:
    """Normalize headers=None to empty dict before injecting context."""
    captured_headers, url = single_header_capture_fixture("/test")

    instrument_requests()

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"), requests.Session() as session:
        response = session.get(url, headers=None)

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


def test_requests_instrumentation(
    header_capture_fixture: HeaderCaptureSetup,
) -> None:
    """Verify instrumentation can be enabled and disabled, affecting header injection."""
    capture = header_capture_fixture("test")

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"), requests.Session() as session:
        response = session.get(capture.urls[0])

    assert response.status_code == 200
    normalized_before = normalize_headers(capture.captured_headers[0])
    assert "Traceparent" not in normalized_before

    instrument_requests()

    with (
        tracer.start_as_current_span("test-span") as span,
        requests.Session() as session,
    ):
        response = session.get(capture.urls[1])

    assert response.status_code == 200
    normalized_instrumented = normalize_headers(capture.captured_headers[1])
    assert "Traceparent" in normalized_instrumented

    parent_trace_id = span.get_span_context().trace_id
    traceparent_header = capture.captured_headers[1]["Traceparent"]
    assert trace_id_from_traceparent(traceparent_header) == parent_trace_id

    assert normalized_instrumented.pop("Traceparent") == "<traceparent>"
    assert normalized_instrumented == normalized_before

    uninstrument_requests()

    with tracer.start_as_current_span("test-span"), requests.Session() as session:
        response = session.get(capture.urls[2])

    assert response.status_code == 200
    normalized_after = normalize_headers(capture.captured_headers[2])
    assert normalized_after == normalized_before


def test_requests_instrumentor_dependencies() -> None:
    """Return correct instrumentation dependencies."""
    instrumentor = RequestsInstrumentor()

    dependencies = instrumentor.instrumentation_dependencies()

    assert dependencies == snapshot(["requests"])


def test_requests_handles_dict_like_headers(
    single_header_capture_fixture: SingleHeaderCaptureSetup,
) -> None:
    """Convert dict-like headers to dict before injection."""
    captured_headers, url = single_header_capture_fixture("/test")

    instrument_requests()

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"), requests.Session() as session:
        response = session.get(url, headers=MockDictHeaders())

    assert response.status_code == 200

    normalized_headers = normalize_headers(captured_headers)
    assert normalized_headers == snapshot(
        {
            "Host": "<host>",
            "User-Agent": "<user-agent-requests>",
            "Accept-Encoding": "gzip, deflate",
            "Accept": "*/*",
            "Connection": "keep-alive",
            "X-Custom-Header": "value",
            "Traceparent": "<traceparent>",
        }
    )
