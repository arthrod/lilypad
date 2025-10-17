"""Tests for urllib3 instrumentation."""

from __future__ import annotations

import urllib3
from inline_snapshot import snapshot
from opentelemetry import trace

from lilypad._internal.otel.http.urllib3 import (
    Urllib3Instrumentor,
    instrument_urllib3,
    uninstrument_urllib3,
)

from .conftest import HeaderCaptureSetup, SingleHeaderCaptureSetup
from .utils import (
    MockDictHeaders,
    normalize_headers,
    trace_id_from_traceparent,
)


def test_urllib3_handles_none_headers(
    single_header_capture_fixture: SingleHeaderCaptureSetup,
) -> None:
    """Normalize headers=None to empty dict before injecting context."""
    captured_headers, url = single_header_capture_fixture("/test")

    instrument_urllib3()

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"):
        http = urllib3.PoolManager()
        response = http.request("GET", url, headers=None)

    assert response.status == 200

    normalized_headers = normalize_headers(captured_headers)
    assert normalized_headers == snapshot(
        {
            "Host": "<host>",
            "Accept-Encoding": "identity",
            "User-Agent": "<user-agent-urllib3>",
            "Traceparent": "<traceparent>",
        }
    )


def test_urllib3_instrumentation(
    header_capture_fixture: HeaderCaptureSetup,
) -> None:
    """Verify instrumentation can be enabled and disabled, affecting header injection."""
    capture = header_capture_fixture("test")

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"):
        http = urllib3.PoolManager()
        response = http.request("GET", capture.urls[0])

    assert response.status == 200
    normalized_before = normalize_headers(capture.captured_headers[0])
    assert "Traceparent" not in normalized_before

    instrument_urllib3()

    with tracer.start_as_current_span("test-span") as span:
        http = urllib3.PoolManager()
        response = http.request("GET", capture.urls[1])

    assert response.status == 200
    normalized_instrumented = normalize_headers(capture.captured_headers[1])
    assert "Traceparent" in normalized_instrumented

    parent_trace_id = span.get_span_context().trace_id
    traceparent_header = capture.captured_headers[1]["Traceparent"]
    assert trace_id_from_traceparent(traceparent_header) == parent_trace_id

    assert normalized_instrumented.pop("Traceparent") == "<traceparent>"
    assert normalized_instrumented == normalized_before

    uninstrument_urllib3()

    with tracer.start_as_current_span("test-span"):
        http = urllib3.PoolManager()
        response = http.request("GET", capture.urls[2])

    assert response.status == 200
    normalized_after = normalize_headers(capture.captured_headers[2])
    assert normalized_after == normalized_before


def test_urllib3_instrumentor_dependencies() -> None:
    """Return correct instrumentation dependencies."""
    instrumentor = Urllib3Instrumentor()

    dependencies = instrumentor.instrumentation_dependencies()

    assert dependencies == snapshot(["urllib3"])


def test_urllib3_handles_dict_like_headers(
    single_header_capture_fixture: SingleHeaderCaptureSetup,
) -> None:
    """Convert dict-like headers to dict before injection."""
    captured_headers, url = single_header_capture_fixture("/test")

    instrument_urllib3()

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"):
        http = urllib3.PoolManager()
        response = http.request(
            "GET",
            url,
            headers=MockDictHeaders(),
        )

    assert response.status == 200

    normalized_headers = normalize_headers(captured_headers)
    assert normalized_headers == snapshot(
        {
            "Host": "<host>",
            "Accept-Encoding": "identity",
            "User-Agent": "<user-agent-urllib3>",
            "X-Custom-Header": "value",
            "Traceparent": "<traceparent>",
        }
    )
