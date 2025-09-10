"""Tests for @trace decorator functionality."""

from __future__ import annotations

import asyncio

import pytest
from inline_snapshot import snapshot
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from lilypad import trace

from .otel.test_utils import extract_span_data


def test_trace_sync_local(span_exporter: InMemorySpanExporter):
    """Test basic @trace decorator on a synchronous function."""
    calls = []

    @trace(tags=["unit", "local"])
    def f(x: int) -> int:
        calls.append(x)
        return x + 1

    assert f(3) == 4
    assert calls == [3]

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "f",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "f",
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.trace.tags": ("local", "unit"),
                "lilypad.trace.arg_types": '{"x":"int"}',
                "lilypad.trace.arg_values": '{"x":3}',
                "lilypad.trace.output": 4,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


def test_trace_with_no_tags(span_exporter: InMemorySpanExporter):
    """Test @trace decorator without tags."""

    @trace()
    def add(a: int, b: int) -> int:
        return a + b

    result = add(2, 3)
    assert result == 5

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "add",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "add",
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.trace.arg_types": '{"a":"int","b":"int"}',
                "lilypad.trace.arg_values": '{"a":2,"b":3}',
                "lilypad.trace.output": 5,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


def test_trace_wrap_method(span_exporter: InMemorySpanExporter):
    """Test that .wrap() returns TraceResult with response and span_id."""

    @trace(tags=["wrap_test"])
    def multiply(x: int, y: int) -> int:
        return x * y

    result = multiply.wrapped(4, 5)
    assert result.result == 20
    assert result.span_id is not None
    assert len(result.span_id) == 16

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    span_id = result.span_id
    if span_id is not None:
        span_context = spans[0].get_span_context()
        assert span_context is not None
        assert span_context.span_id == int(span_id, 16)


def test_trace_preserves_return_type(span_exporter: InMemorySpanExporter):
    """Test that @trace preserves the original function's return type."""

    @trace()
    def get_data() -> dict[str, int]:
        return {"a": 1, "b": 2}

    result = get_data()
    assert result == {"a": 1, "b": 2}
    assert isinstance(result, dict)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1


def test_trace_nested_functions(span_exporter: InMemorySpanExporter):
    """Test nested traced functions create parent-child relationships."""

    @trace(tags=["parent"])
    def outer(x: int) -> int:
        return inner(x) + 1

    @trace(tags=["child"])
    def inner(x: int) -> int:
        return x * 2

    result = outer(5)
    assert result == 11

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 2

    inner_span = next(s for s in spans if "inner" in s.name)
    outer_span = next(s for s in spans if "outer" in s.name)

    parent = inner_span.parent
    if parent is not None and hasattr(parent, "span_id"):
        outer_context = outer_span.get_span_context()
        assert outer_context is not None
        assert parent.span_id == outer_context.span_id


def test_trace_with_exception(span_exporter: InMemorySpanExporter):
    """Test that @trace properly handles exceptions."""

    @trace(tags=["error"])
    def failing_function() -> None:
        raise ValueError("Test error")

    with pytest.raises(ValueError, match="Test error"):
        failing_function()

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert spans[0].status.status_code.name == "ERROR"

    events = spans[0].events
    assert any(e.name == "exception" for e in events)


def test_trace_qualname_simplification(span_exporter: InMemorySpanExporter):
    """Test that qualified names are simplified correctly."""

    def create_function():
        @trace()
        def local_func():
            return "local"

        return local_func

    fn = create_function()
    result = fn()
    assert result == "local"

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert spans[0].name == "local_func"
    attrs = spans[0].attributes
    if attrs is not None:
        qualname_attr = attrs.get("lilypad.fn.qualname")
        assert qualname_attr is not None
        assert isinstance(qualname_attr, str)
        assert "local_func" in qualname_attr


@pytest.mark.asyncio
async def test_trace_async_function(span_exporter: InMemorySpanExporter):
    """Test @trace decorator on async functions."""

    @trace(tags=["async", "test"])
    async def async_add(a: int, b: int) -> int:
        await asyncio.sleep(0.001)
        return a + b

    result = await async_add(3, 4)
    assert result == 7

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "async_add",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "async_add",
                "lilypad.fn.is_async": True,
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.trace.tags": ("async", "test"),
                "lilypad.trace.arg_types": '{"a":"int","b":"int"}',
                "lilypad.trace.arg_values": '{"a":3,"b":4}',
                "lilypad.trace.output": 7,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.asyncio
async def test_trace_async_wrap_method(span_exporter: InMemorySpanExporter):
    """Test that .wrap() works with async functions."""

    @trace()
    async def async_multiply(x: int, y: int) -> int:
        await asyncio.sleep(0.001)
        return x * y

    result = await async_multiply.wrapped(6, 7)
    assert result.result == 42
    assert result.span_id is not None

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
