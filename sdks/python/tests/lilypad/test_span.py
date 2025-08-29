"""Tests for Span explicit tracing functionality."""

from __future__ import annotations

import pytest
from inline_snapshot import snapshot
from opentelemetry import trace as otel_trace
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import ProxyTracerProvider

import lilypad
from ._internal.otel.test_utils import extract_span_data


def test_noop_span_basic() -> None:
    """Test that no-op span handles all operations safely."""
    with lilypad.span("noop") as span:
        if isinstance(otel_trace.get_tracer_provider(), ProxyTracerProvider):
            assert span.is_noop is True
            assert span.span_id is None
        span.set(a=1, b="x")
        span.event("check", ok=True)
        span.metadata({"team": "core"})
        span.debug("dbg")
        span.info("inf")
        span.warning("warn")
        span.error("err")
        span.critical("crit")


def test_noop_span_with_exception() -> None:
    """Test that no-op span handles exceptions gracefully."""
    with pytest.raises(ValueError), lilypad.span("error-phase") as span:
        span.set(test=True)
        raise ValueError("test error")


def test_span_records_attributes_and_events(
    span_exporter: InMemorySpanExporter,
) -> None:
    """Test that configured span records attributes and events."""
    with lilypad.span("op") as span:
        assert span.is_noop is False
        assert span.span_id is not None
        span.set(a=1, b="x")
        span.event("evt", ok=True)
        span.error("boom", code=500)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    span = spans[0]

    assert extract_span_data(span) == snapshot(
        {
            "name": "op",
            "attributes": {"lilypad.type": "trace", "a": 1, "b": "x"},
            "status": {"status_code": "ERROR", "description": None},
            "events": [
                {"name": "evt", "attributes": {"ok": True}},
                {
                    "name": "error",
                    "attributes": {"message": "boom", "level": "error", "code": 500},
                },
            ],
        }
    )


def test_span_full_lifecycle(span_exporter: InMemorySpanExporter) -> None:
    """Test complete span lifecycle with all logging methods."""
    with lilypad.span("lifecycle") as span:
        span.set(phase="start")
        span.metadata({"version": "1.0", "env": "test"})
        span.debug("Starting process", step=1)
        span.info("Process initialized", ready=True)
        span.warning("Low memory", available_mb=256)
        span.event("custom", data='{"key":"value"}')
        span.error("Connection failed", host="localhost")
        span.critical("System failure", code="CRITICAL_001")

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    span = spans[0]

    assert extract_span_data(span) == snapshot(
        {
            "name": "lifecycle",
            "attributes": {
                "lilypad.type": "trace",
                "phase": "start",
                "version": "1.0",
                "env": "test",
            },
            "status": {"status_code": "ERROR", "description": None},
            "events": [
                {
                    "name": "debug",
                    "attributes": {
                        "message": "Starting process",
                        "level": "debug",
                        "step": 1,
                    },
                },
                {
                    "name": "info",
                    "attributes": {
                        "message": "Process initialized",
                        "level": "info",
                        "ready": True,
                    },
                },
                {
                    "name": "warning",
                    "attributes": {
                        "message": "Low memory",
                        "level": "warning",
                        "available_mb": 256,
                    },
                },
                {"name": "custom", "attributes": {"data": '{"key":"value"}'}},
                {
                    "name": "error",
                    "attributes": {
                        "message": "Connection failed",
                        "level": "error",
                        "host": "localhost",
                    },
                },
                {
                    "name": "critical",
                    "attributes": {
                        "message": "System failure",
                        "level": "error",
                        "code": "CRITICAL_001",
                    },
                },
            ],
        }
    )


def test_span_with_exception_recording(span_exporter: InMemorySpanExporter) -> None:
    """Test that span records exceptions properly."""
    with pytest.raises(RuntimeError), lilypad.span("exception-test") as span:
        span.set(operation="risky")
        raise RuntimeError("Something went wrong")

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    span = spans[0]

    span_data = extract_span_data(span)
    assert span_data["name"] == "exception-test"
    assert span_data["attributes"] == {"lilypad.type": "trace", "operation": "risky"}
    assert span_data["status"] == {"status_code": "ERROR", "description": None}
    events = span_data.get("events", [])
    assert isinstance(events, list)
    assert len([e for e in events if e["name"] == "exception"]) == 1


def test_span_nested_contexts(span_exporter: InMemorySpanExporter) -> None:
    """Test nested span contexts."""
    with lilypad.span("parent") as parent:
        parent.set(level=1)
        with lilypad.span("child") as child:
            child.set(level=2)
            with lilypad.span("grandchild") as grandchild:
                grandchild.set(level=3)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 3

    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "grandchild",
            "attributes": {"lilypad.type": "trace", "level": 3},
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )
    assert extract_span_data(spans[1]) == snapshot(
        {
            "name": "child",
            "attributes": {"lilypad.type": "trace", "level": 2},
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )
    assert extract_span_data(spans[2]) == snapshot(
        {
            "name": "parent",
            "attributes": {"lilypad.type": "trace", "level": 1},
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


def test_span_id_format(span_exporter: InMemorySpanExporter) -> None:
    """Test that span_id is properly formatted."""
    with lilypad.span("format-test") as span:
        span_id = span.span_id
        assert span_id is not None
        assert len(span_id) == 16
        assert all(c in "0123456789abcdef" for c in span_id)


def test_span_concurrent_operations(span_exporter: InMemorySpanExporter) -> None:
    """Test multiple spans can operate independently."""
    with lilypad.span("operation-1") as span1:
        span1.set(task="first")
        with lilypad.span("operation-2") as span2:
            span2.set(task="second")
            span1.event("still-active")
            span2.event("concurrent")

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 2

    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "operation-2",
            "attributes": {"lilypad.type": "trace", "task": "second"},
            "status": {"status_code": "UNSET", "description": None},
            "events": [{"name": "concurrent", "attributes": {}}],
        }
    )
    assert extract_span_data(spans[1]) == snapshot(
        {
            "name": "operation-1",
            "attributes": {"lilypad.type": "trace", "task": "first"},
            "status": {"status_code": "UNSET", "description": None},
            "events": [{"name": "still-active", "attributes": {}}],
        }
    )
