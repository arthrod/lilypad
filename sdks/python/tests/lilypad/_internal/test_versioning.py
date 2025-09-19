"""Tests for versioning module with tracing attributes."""

from __future__ import annotations

import asyncio
from unittest.mock import Mock, patch

import pytest
from inline_snapshot import snapshot
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from lilypad._internal.versioning import version

from .._internal.otel.test_utils import extract_span_data


@pytest.fixture
def mock_closure():
    """Mock Closure.from_fn since it's not implemented yet."""
    with patch("lilypad._internal.versioning.Closure") as MockClosure:
        mock_closure = Mock()
        mock_closure.hash = "test-function-hash-abc123"
        mock_closure.code = "def test_fn(): pass"
        mock_closure.name = "test_fn"
        mock_closure.signature = "(x: int, y: int) -> int"
        mock_closure.dependencies = {}
        MockClosure.from_fn.return_value = mock_closure
        yield mock_closure


@pytest.mark.vcr()
def test_version_sync_with_args(span_exporter: InMemorySpanExporter, mock_closure):
    """Test @version decorator captures args and result for sync functions."""

    @version(tags=["local", "test"])
    def multiply(x: int, y: int) -> int:
        return x * y

    result = multiply(5, 7)
    assert result == 35

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "multiply",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "multiply",
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "lilypad.trace.tags": ("local", "test"),
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"x":"int","y":"int"}',
                "lilypad.trace.arg_values": '{"x":5,"y":7}',
                "lilypad.trace.output": 35,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_version_with_no_tags(span_exporter: InMemorySpanExporter, mock_closure):
    """Test @version decorator without tags."""

    @version()
    def add(a: int, b: int) -> int:
        return a + b

    result = add(10, 20)
    assert result == 30

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "add",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "add",
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"a":"int","b":"int"}',
                "lilypad.trace.arg_values": '{"a":10,"b":20}',
                "lilypad.trace.output": 30,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_version_wrapped_method(span_exporter: InMemorySpanExporter, mock_closure):
    """Test that .wrapped() returns TraceResult with response and metadata."""

    @version(tags=["wrapped"])
    def compute(x: float) -> float:
        return x * 2.5

    result = compute.wrapped(4.0)
    assert result.result == 10.0
    assert result.span_id is not None
    assert len(result.span_id) == 16

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    span_id = result.span_id
    if span_id is not None:
        span_context = spans[0].get_span_context()
        assert span_context is not None
        assert span_context.span_id == int(span_id, 16)


@pytest.mark.vcr()
def test_version_handles_non_serializable_args(
    span_exporter: InMemorySpanExporter, mock_closure
):
    """Test versioning handles non-JSON-serializable arguments."""

    class CustomObject:
        def __str__(self):
            return "custom-obj-repr"

    @version()
    def process(obj: CustomObject, name: str) -> str:
        return f"Processed {name}"

    custom = CustomObject()
    result = process(custom, "test")
    assert result == "Processed test"

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "process",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "process",
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"obj":"CustomObject","name":"str"}',
                "lilypad.trace.arg_values": '{"obj":"custom-obj-repr","name":"test"}',
                "lilypad.trace.output": "Processed test",
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_version_async_function(span_exporter: InMemorySpanExporter, mock_closure):
    """Test @version decorator on async functions."""

    @version(tags=["async", "versioned"])
    async def async_multiply(x: int, y: int) -> int:
        await asyncio.sleep(0.001)
        return x * y

    result = asyncio.run(async_multiply(3, 4))
    assert result == 12

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "async_multiply",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "async_multiply",
                "lilypad.fn.is_async": True,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "lilypad.trace.tags": ("async", "versioned"),
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"x":"int","y":"int"}',
                "lilypad.trace.arg_values": '{"x":3,"y":4}',
                "lilypad.trace.output": 12,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_version_async_wrapped_method(
    span_exporter: InMemorySpanExporter, mock_closure
):
    """Test that async .wrapped() works correctly."""

    @version()
    async def async_compute(x: float) -> float:
        await asyncio.sleep(0.001)
        return x * 3

    result = asyncio.run(async_compute.wrapped(2.5))  # type: ignore[arg-type]
    assert result.result == 7.5
    assert result.span_id is not None

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1


@pytest.mark.vcr()
def test_version_complex_return_types(
    span_exporter: InMemorySpanExporter, mock_closure
):
    """Test versioning with complex return types (dicts, lists)."""

    @version()
    def get_data(count: int) -> dict[str, list[int]]:
        return {
            "numbers": list(range(1, count + 1)),
            "squares": [i**2 for i in range(1, count + 1)],
        }

    result = get_data(3)
    assert result == {"numbers": [1, 2, 3], "squares": [1, 4, 9]}

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "get_data",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "get_data",
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"count":"int"}',
                "lilypad.trace.arg_values": '{"count":3}',
                "lilypad.trace.output": '{"numbers":[1,2,3],"squares":[1,4,9]}',
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_version_basic(span_exporter: InMemorySpanExporter, mock_closure):
    """Test versioning with basic functionality."""

    @version(tags=["vcr", "test"])
    def calculate_sum(x: int, y: int) -> int:
        return x + y

    result = calculate_sum(10, 20)
    assert result == 30

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "calculate_sum",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "calculate_sum",
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "lilypad.trace.tags": ("test", "vcr"),
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"x":"int","y":"int"}',
                "lilypad.trace.arg_values": '{"x":10,"y":20}',
                "lilypad.trace.output": 30,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_version_async(span_exporter: InMemorySpanExporter, mock_closure):
    """Test async versioning functionality."""

    @version(tags=["async", "vcr"])
    async def process_data(data: dict[str, int]) -> dict[str, float]:
        await asyncio.sleep(0.001)
        return {k: float(v * 2) for k, v in data.items()}

    result = asyncio.run(process_data({"a": 1, "b": 2}))
    assert result == {"a": 2.0, "b": 4.0}

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "process_data",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "process_data",
                "lilypad.fn.is_async": True,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "lilypad.trace.tags": ("async", "vcr"),
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"data":"dict[str, int]"}',
                "lilypad.trace.arg_values": '{"data":{"a":1,"b":2}}',
                "lilypad.trace.output": '{"a":2.0,"b":4.0}',
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )
