"""Tests for aiohttp instrumentation."""

from __future__ import annotations

import logging

import aiohttp
import pytest
from inline_snapshot import snapshot
from opentelemetry import trace
from pytest_httpserver import HTTPServer

from lilypad._internal.otel.http.aiohttp import (
    AiohttpInstrumentor,
    instrument_aiohttp,
    uninstrument_aiohttp,
)

from .conftest import HeaderCaptureSetup, SingleHeaderCaptureSetup
from .utils import (
    MockDictHeaders,
    normalize_headers,
    trace_id_from_traceparent,
)


@pytest.mark.asyncio
async def test_aiohttp_handles_none_headers(
    single_header_capture_fixture: SingleHeaderCaptureSetup,
) -> None:
    """Normalize headers=None to empty dict before injecting context."""
    captured_headers, url = single_header_capture_fixture("/test")

    instrument_aiohttp()

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"):
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=None,
            ) as response:
                assert response.status == 200

    normalized_headers = normalize_headers(captured_headers)
    assert normalized_headers == snapshot(
        {
            "Host": "<host>",
            "Accept": "*/*",
            "Accept-Encoding": "gzip, deflate",
            "User-Agent": "<user-agent-aiohttp>",
            "Traceparent": "<traceparent>",
        }
    )


@pytest.mark.asyncio
async def test_aiohttp_instrumentation(
    header_capture_fixture: HeaderCaptureSetup,
) -> None:
    """Verify instrumentation can be enabled and disabled, affecting header injection."""
    capture = header_capture_fixture("test")

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"):
        async with aiohttp.ClientSession() as session:
            async with session.get(capture.urls[0]) as response:
                assert response.status == 200

    normalized_before = normalize_headers(capture.captured_headers[0])
    assert "Traceparent" not in normalized_before

    instrument_aiohttp()

    with tracer.start_as_current_span("test-span") as span:
        async with aiohttp.ClientSession() as session:
            async with session.get(capture.urls[1]) as response:
                assert response.status == 200

    normalized_instrumented = normalize_headers(capture.captured_headers[1])
    assert "Traceparent" in normalized_instrumented

    parent_trace_id = span.get_span_context().trace_id
    traceparent_header = capture.captured_headers[1]["Traceparent"]
    assert trace_id_from_traceparent(traceparent_header) == parent_trace_id

    assert normalized_instrumented.pop("Traceparent") == "<traceparent>"
    assert normalized_instrumented == normalized_before

    uninstrument_aiohttp()

    with tracer.start_as_current_span("test-span"):
        async with aiohttp.ClientSession() as session:
            async with session.get(capture.urls[2]) as response:
                assert response.status == 200

    normalized_after = normalize_headers(capture.captured_headers[2])
    assert normalized_after == normalized_before


@pytest.mark.asyncio
async def test_aiohttp_propagator_error_logs_warning(
    httpserver: HTTPServer,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Log warning when propagator initialization fails but continue with request."""
    httpserver.expect_request("/test").respond_with_data("ok")

    instrument_aiohttp()

    monkeypatch.setenv("LILYPAD_PROPAGATOR", "invalid-format")

    tracer = trace.get_tracer(__name__)

    with caplog.at_level(logging.WARNING), tracer.start_as_current_span("test-span"):
        async with (
            aiohttp.ClientSession() as session,
            session.get(httpserver.url_for("/test")) as response,
        ):
            assert response.status == 200

        assert caplog.record_tuples == snapshot(
            [
                (
                    "lilypad._internal.otel.propagation",
                    logging.ERROR,
                    "Invalid propagator format: invalid-format. "
                    "Valid options: tracecontext, b3, b3multi, jaeger, composite",
                ),
                (
                    "lilypad._internal.otel.http.aiohttp",
                    logging.WARNING,
                    "Failed to inject context into aiohttp request: "
                    "ConfigurationError: Invalid propagator format: invalid-format. "
                    "Valid options: tracecontext, b3, b3multi, jaeger, composite",
                ),
            ]
        )


def test_aiohttp_instrumentor_dependencies() -> None:
    """Return correct instrumentation dependencies."""
    instrumentor = AiohttpInstrumentor()

    dependencies = instrumentor.instrumentation_dependencies()

    assert dependencies == snapshot(["aiohttp"])


@pytest.mark.asyncio
async def test_aiohttp_handles_dict_like_headers(
    single_header_capture_fixture: SingleHeaderCaptureSetup,
) -> None:
    """Convert dict-like headers to dict before injection."""
    captured_headers, url = single_header_capture_fixture("/test")

    instrument_aiohttp()

    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("test-span"):
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=MockDictHeaders(),
            ) as response:
                assert response.status == 200

    normalized_headers = normalize_headers(captured_headers)
    assert normalized_headers == snapshot(
        {
            "Host": "<host>",
            "Accept": "*/*",
            "Accept-Encoding": "gzip, deflate",
            "User-Agent": "<user-agent-aiohttp>",
            "X-Custom-Header": "value",
            "Traceparent": "<traceparent>",
        }
    )
