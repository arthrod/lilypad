"""Tests for @trace decorator functionality."""

from __future__ import annotations

from typing import TypeVar

import pytest
from inline_snapshot import snapshot
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import lilypad
from lilypad._internal.otel.exporters.utils import format_span_id, format_trace_id

from .otel.test_utils import extract_span_data

T = TypeVar("T")


def test_sync_trace(
    span_exporter: InMemorySpanExporter,
):
    """Test @trace decorator captures spans for synchronous functions."""

    @lilypad.trace
    def multiply(x: int, y: int) -> int:
        return x * y

    result = multiply(5, 7)
    wrapped_result = multiply.wrapped(5, 7)

    assert result == 35
    assert wrapped_result.result == 35

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 2

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "multiply",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "multiply",
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.fn.is_async": False,
                "lilypad.trace.arg_types": '{"x":"int","y":"int"}',
                "lilypad.trace.arg_values": '{"x":5,"y":7}',
                "lilypad.trace.output": 35,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )

    wrapped_span = spans[1]
    context = wrapped_span.get_span_context()
    assert context is not None
    assert wrapped_result.span_id == format_span_id(context.span_id)
    assert wrapped_result.trace_id == format_trace_id(context.trace_id)

    wrapped_span_data = extract_span_data(wrapped_span)
    assert wrapped_span_data == span_data


@pytest.mark.asyncio
async def test_async_trace(
    span_exporter: InMemorySpanExporter,
):
    """Test @trace decorator captures spans for asynchronous functions."""

    @lilypad.trace
    async def multiply(x: int, y: int) -> int:
        return x * y

    result = await multiply(5, 7)
    wrapped_result = await multiply.wrapped(5, 7)

    assert result == 35
    assert wrapped_result.result == 35

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 2

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "multiply",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "multiply",
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.fn.is_async": True,
                "lilypad.trace.arg_types": '{"x":"int","y":"int"}',
                "lilypad.trace.arg_values": '{"x":5,"y":7}',
                "lilypad.trace.output": 35,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )

    wrapped_span = spans[1]
    context = wrapped_span.get_span_context()
    assert context is not None
    assert wrapped_result.span_id == format_span_id(context.span_id)
    assert wrapped_result.trace_id == format_trace_id(context.trace_id)

    wrapped_span_data = extract_span_data(wrapped_span)
    assert wrapped_span_data == span_data


def test_sync_trace_no_return_with_tags(
    span_exporter: InMemorySpanExporter,
):
    """Tests that synchronous functions set tags properly."""

    @lilypad.trace(tags=["sync"])
    def tagged(): ...

    tagged()

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert "lilypad.trace.output" not in span_data["attributes"]
    assert "lilypad.trace.tags" in span_data["attributes"]
    assert span_data["attributes"]["lilypad.trace.tags"] == ("sync",)


@pytest.mark.asyncio
async def test_async_trace_no_return_with_tags(
    span_exporter: InMemorySpanExporter,
):
    """Tests that asynchronous functions set tags properly."""

    @lilypad.trace(tags=["async"])
    async def tagged(): ...

    await tagged()

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert "lilypad.trace.output" not in span_data["attributes"]
    assert "lilypad.trace.tags" in span_data["attributes"]
    assert span_data["attributes"]["lilypad.trace.tags"] == ("async",)


def test_trace_complex_serialization(
    span_exporter: InMemorySpanExporter,
):
    """Tests that primitives and non-primitives are properly serialized."""

    class CantSerialize:
        case: str

        def __init__(self, case: str) -> None:
            self.case = case

        def __repr__(self) -> str:
            return f"CantSerialize(case='{self.case}')"

    @lilypad.trace
    def process(
        json_object: dict[str, str],
        cant_serialize: CantSerialize,
    ) -> CantSerialize:
        return CantSerialize(case="can't serialize output")

    result = process(
        {"key": "value"},
        CantSerialize(case="can't serialize arg"),
    )

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "process",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "process",
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.fn.is_async": False,
                "lilypad.trace.arg_types": '{"json_object":"dict[str, str]","cant_serialize":"CantSerialize"}',
                "lilypad.trace.arg_values": '{"json_object":{"key":"value"},"cant_serialize":"CantSerialize(case=\'can\'t serialize arg\')"}',
                "lilypad.trace.output": "CantSerialize(case='can't serialize output')",
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


def test_trace_missing_and_dynamic_type_hints(
    span_exporter: InMemorySpanExporter,
):
    """Tests that @trace properly handles dynamic annotations."""

    def fn(value, no_type_hint): ...

    fn.__annotations__ = {"value": int}
    fn = lilypad.trace(fn)
    fn(1, "no_type_hint")

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "fn",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "fn",
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.fn.is_async": False,
                "lilypad.trace.arg_types": '{"value":"int","no_type_hint":"str"}',
                "lilypad.trace.arg_values": '{"value":1,"no_type_hint":"no_type_hint"}',
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


def test_trace_with_session(span_exporter: InMemorySpanExporter) -> None:
    """Test that @trace decorator records session ID from active session."""

    @lilypad.trace
    def process(x: int) -> int:
        return x * 2

    with lilypad.session(id="trace-session-123"):
        result = process(5)

    assert result == 10

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "process",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "process",
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.fn.is_async": False,
                "lilypad.trace.arg_types": '{"x":"int"}',
                "lilypad.trace.arg_values": '{"x":5}',
                "lilypad.trace.output": 10,
                "lilypad.session.id": "trace-session-123",
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.asyncio
async def test_async_trace_with_session(span_exporter: InMemorySpanExporter) -> None:
    """Test that async @trace decorator records session ID from active session."""

    @lilypad.trace
    async def process(x: int) -> int:
        return x * 3

    with lilypad.session(id="async-trace-session-456"):
        result = await process(7)

    assert result == 21

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "process",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "process",
                "lilypad.fn.module": "tests.lilypad._internal.test_tracing",
                "lilypad.fn.is_async": True,
                "lilypad.trace.arg_types": '{"x":"int"}',
                "lilypad.trace.arg_values": '{"x":7}',
                "lilypad.trace.output": 21,
                "lilypad.session.id": "async-trace-session-456",
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )
