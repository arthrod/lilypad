"""Tests for versioning module with tracing attributes."""

from __future__ import annotations

import asyncio
import logging
from typing import Generator
from unittest.mock import Mock, patch

import pytest
from inline_snapshot import Is, snapshot
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import lilypad
from lilypad._generated.types.function import Function
from lilypad._internal.closure import Closure

from .._internal.otel.test_utils import extract_span_data


@pytest.fixture(autouse=True)
def clear_closure_cache() -> Generator[None, None, None]:
    """Ensure Closure.from_fn cache is cleared between tests."""
    Closure.from_fn.cache_clear()
    yield
    Closure.from_fn.cache_clear()


@pytest.fixture
def existing_function() -> Generator[str, None, None]:
    """Patches `get_function_by_hash` method to mimic that a function is registered."""
    mock_function = Mock(spec=Function)
    mock_function.uuid_ = "existing_function_uuid"
    with (
        patch(
            "lilypad._generated.functions.client.FunctionsClient.get_function_by_hash",
            return_value=mock_function,
        ),
        patch(
            "lilypad._generated.functions.client.AsyncFunctionsClient.get_function_by_hash",
            return_value=mock_function,
        ),
    ):
        yield mock_function.uuid_


@pytest.fixture
def new_function() -> Generator[str, None, None]:
    """Patches `create_a_new_function_version` method to mimic creating a new function."""
    mock_function = Mock(spec=Function)
    mock_function.uuid_ = "new_function_uuid"
    with (
        patch(
            "lilypad._generated.functions.client.FunctionsClient.get_function_by_hash",
            side_effect=lilypad.NotFoundError(body=None, headers=None),
        ),
        patch(
            "lilypad._generated.functions.client.FunctionsClient.create_a_new_function_version",
            return_value=mock_function,
        ),
        patch(
            "lilypad._generated.functions.client.AsyncFunctionsClient.get_function_by_hash",
            side_effect=lilypad.NotFoundError(body=None, headers=None),
        ),
        patch(
            "lilypad._generated.functions.client.AsyncFunctionsClient.create_a_new_function_version",
            return_value=mock_function,
        ),
    ):
        yield mock_function.uuid_


def test_closure_computation_failure() -> None:
    """Ensures `VersionedFunction`s operate like `TracedFunction`s when closure computation fails."""
    with patch(
        "lilypad._internal.closure.Closure.from_fn",
        side_effect=lilypad.ClosureComputationError(qualified_name="fn"),
    ):

        @lilypad.version
        def fn() -> str:
            return "ok"

        assert fn() == "ok"

        @lilypad.version
        async def async_fn() -> str:
            return "ok"

        assert asyncio.run(async_fn()) == "ok"


def test_tags_properly_set() -> None:
    """Tests that `tags` are set properly on the versioned function."""

    @lilypad.version(tags=["proper"])
    def fn() -> None: ...

    assert fn.tags == ("proper",)

    @lilypad.version(tags=["async"])
    async def async_fn() -> None: ...

    assert async_fn.tags == ("async",)


@pytest.mark.parametrize("function_setting", ["existing_function", "new_function"])
def test_version_sync(
    function_setting: str,
    span_exporter: InMemorySpanExporter,
    request: pytest.FixtureRequest,
):
    """Test @version decorator captures args and result for sync functions."""
    function_uuid = request.getfixturevalue(function_setting)

    @lilypad.version
    def multiply(x: int, y: int) -> int:
        return x * y

    with lilypad.settings(api_key="test"):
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
                "lilypad.fn.is_async": False,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"x":"int","y":"int"}',
                "lilypad.trace.arg_values": '{"x":5,"y":7}',
                "function_uuid": Is(function_uuid),
                "lilypad.trace.output": 35,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )

    wrapped_span_data = extract_span_data(spans[1])
    assert wrapped_span_data == span_data


@pytest.mark.parametrize("function_setting", ["existing_function", "new_function"])
@pytest.mark.asyncio
async def test_version_async(
    function_setting: str,
    span_exporter: InMemorySpanExporter,
    request: pytest.FixtureRequest,
):
    """Test async versioning functionality."""
    function_uuid = request.getfixturevalue(function_setting)

    @lilypad.version
    async def process_data(data: dict[str, int]) -> dict[str, float]:
        await asyncio.sleep(0.001)
        return {k: float(v * 2) for k, v in data.items()}

    data, expected_processed_data = {"a": 1, "b": 2}, {"a": 2.0, "b": 4.0}
    with lilypad.settings(api_key="test"):
        result = await process_data(data)
        wrapped_result = await process_data.wrapped(data)

    assert result == expected_processed_data
    assert wrapped_result.result == expected_processed_data

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 2

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "process_data",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "process_data",
                "lilypad.fn.is_async": True,
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "function_hash": extract_span_data(spans[0])["attributes"][
                    "function_hash"
                ],
                "lilypad.trace.arg_types": '{"data":"dict[str, int]"}',
                "lilypad.trace.arg_values": '{"data":{"a":1,"b":2}}',
                "function_uuid": Is(function_uuid),
                "lilypad.trace.output": '{"a":2.0,"b":4.0}',
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )

    wrapped_span_data = extract_span_data(spans[1])
    assert wrapped_span_data == span_data


def test_no_sync_client_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Tests that a failure to get a sync client does not break user code."""
    caplog.set_level(logging.WARNING, "lilypad._internal.versioning")

    @lilypad.version
    def fn() -> str:
        return "ok"

    assert fn() == "ok"

    assert caplog.messages == snapshot(
        [
            "Failed to initialize Lilypad client: `Lilypad` client requires `api_key`.",
            "Failed to create singleton Lilypad client: Client initialization failed: `Lilypad` client requires `api_key`.",
            "Failed to get client for function registration: Failed to create cached client: Client initialization failed: `Lilypad` client requires `api_key`.",
        ]
    )


@pytest.mark.asyncio
async def test_no_async_client_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Tests that a failure to get an async client does not break user code."""
    caplog.set_level(logging.WARNING, "lilypad._internal.versioning")

    @lilypad.version
    async def fn() -> str:
        return "ok"

    result = await fn()
    assert result == "ok"

    assert caplog.messages == snapshot(
        [
            "Failed to initialize AsyncLilypad client: `AsyncLilypad` client requires `api_key`.",
            "Failed to create singleton AsyncLilypad client: Async client initialization failed: `AsyncLilypad` client requires `api_key`.",
            "Failed to get client for function registration: Failed to create cached async client: Async client initialization failed: `AsyncLilypad` client requires `api_key`.",
        ]
    )


def test_existing_function_failure() -> None:
    """Tests that errors when searching for an existing function do not break user code."""

    @lilypad.version
    def fn() -> str:
        return "ok"

    with (
        lilypad.settings(api_key="test"),
        patch(
            "lilypad._generated.functions.client.FunctionsClient.get_function_by_hash",
            side_effect=Exception(),
        ),
    ):
        assert fn() == "ok"


@pytest.mark.asyncio
async def test_existing_async_function_failure() -> None:
    """Tests that errors when searching for an existing async function does not break user code."""

    @lilypad.version
    async def fn() -> str:
        return "ok"

    with (
        lilypad.settings(api_key="test"),
        patch(
            "lilypad._generated.functions.client.AsyncFunctionsClient.get_function_by_hash",
            side_effect=Exception(),
        ),
    ):
        result = await fn()
        assert result == "ok"


def test_new_function_failure() -> None:
    """Tests that failing to create a new function does not break user code."""

    @lilypad.version
    def fn() -> str:
        return "ok"

    with (
        lilypad.settings(api_key="test"),
        patch(
            "lilypad._generated.functions.client.FunctionsClient.get_function_by_hash",
            side_effect=lilypad.NotFoundError(body=None, headers=None),
        ),
        patch(
            "lilypad._generated.functions.client.FunctionsClient.create_a_new_function_version",
            side_effect=Exception(),
        ),
    ):
        assert fn() == "ok"


@pytest.mark.asyncio
async def test_new_async_function_failure() -> None:
    """Tests that failing to create a new async function does not break user code."""

    @lilypad.version
    async def fn() -> str:
        return "ok"

    with (
        lilypad.settings(api_key="test"),
        patch(
            "lilypad._generated.functions.client.AsyncFunctionsClient.get_function_by_hash",
            side_effect=lilypad.NotFoundError(body=None, headers=None),
        ),
        patch(
            "lilypad._generated.functions.client.AsyncFunctionsClient.create_a_new_function_version",
            side_effect=Exception(),
        ),
    ):
        result = await fn()
        assert result == "ok"


def test_version_with_session(
    span_exporter: InMemorySpanExporter,
    existing_function: str,
) -> None:
    """Test that @version decorator records session ID from active session."""

    @lilypad.version
    def compute(x: int) -> int:
        return x * 10

    with lilypad.settings(api_key="test"), lilypad.session(id="version-session-789"):
        result = compute(3)

    assert result == 30

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "compute",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "compute",
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "lilypad.fn.is_async": False,
                "lilypad.trace.arg_types": '{"x":"int"}',
                "lilypad.trace.arg_values": '{"x":3}',
                "lilypad.trace.output": 30,
                "function_hash": span_data["attributes"]["function_hash"],
                "function_uuid": existing_function,
                "lilypad.session.id": "version-session-789",
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.asyncio
async def test_async_version_with_session(
    span_exporter: InMemorySpanExporter,
    existing_function: str,
) -> None:
    """Test that async @version decorator records session ID from active session."""

    @lilypad.version
    async def compute(x: int) -> int:
        return x * 20

    with (
        lilypad.settings(api_key="test"),
        lilypad.session(id="async-version-session-999"),
    ):
        result = await compute(4)

    assert result == 80

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    assert span_data == snapshot(
        {
            "name": "compute",
            "attributes": {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": "compute",
                "lilypad.fn.module": "tests.lilypad._internal.test_versioning",
                "lilypad.fn.is_async": True,
                "lilypad.trace.arg_types": '{"x":"int"}',
                "lilypad.trace.arg_values": '{"x":4}',
                "lilypad.trace.output": 80,
                "function_hash": span_data["attributes"]["function_hash"],
                "function_uuid": existing_function,
                "lilypad.session.id": "async-version-session-999",
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )
