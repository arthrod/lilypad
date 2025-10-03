"""Test LilypadOTLPExporter functionality including retry logic and error handling."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Generator
from unittest.mock import MagicMock, Mock, patch

import pytest
import time_machine
from inline_snapshot import snapshot
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    SpanExportResult,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator
from opentelemetry.trace import INVALID_SPAN_CONTEXT, set_tracer_provider
from opentelemetry.util.types import AttributeValue

from lilypad import Lilypad
from lilypad._internal.otel.exporters.exporters import LilypadOTLPExporter
from lilypad._internal.otel.exporters.processors import LilypadSpanProcessor


class UnsupportedAttribute:
    """Represents an attribute type unsupported by OTLP."""

    def __str__(self) -> str:
        return "unsupported"


SpanAttributesDict = dict[str, AttributeValue | UnsupportedAttribute]
ResourceAttributesDict = dict[str, AttributeValue]


@patch("lilypad._internal.otel.exporters.exporters.time.sleep")
def test_retry_on_network_error(mock_sleep: Mock, span: Mock) -> None:
    """Test that export retries on network errors."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    success_response = Mock()
    success_response.partial_success = None

    client.traces.create = Mock(
        side_effect=[
            Exception("Connection error"),
            Exception("Timeout error"),
            success_response,
        ]
    )

    result = exporter.export([span])

    assert result == snapshot(SpanExportResult.SUCCESS)
    assert client.traces.create.call_count == snapshot(3)
    assert mock_sleep.call_count == snapshot(2)

    sleep_calls = [call[0][0] for call in mock_sleep.call_args_list]
    assert sleep_calls == snapshot([0.1, 0.2])


@patch("lilypad._internal.otel.exporters.exporters.time.sleep")
def test_max_retries_exceeded(mock_sleep: Mock, span: Mock) -> None:
    """Test that export fails after max retries exceeded."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    client.traces.create = Mock(side_effect=Exception("Persistent connection error"))

    result = exporter.export([span])

    assert result == snapshot(SpanExportResult.FAILURE)
    assert client.traces.create.call_count == snapshot(3)


def test_no_retry_on_partial_failure(span: Mock) -> None:
    """Test that export doesn't retry on partial failures (invalid data)."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    response = Mock()
    response.partial_success = Mock()
    response.partial_success.rejected_spans = 1

    client.traces.create = Mock(return_value=response)

    result = exporter.export([span])

    assert result == snapshot(SpanExportResult.FAILURE)
    assert client.traces.create.call_count == snapshot(1)


def test_immediate_success(span: Mock) -> None:
    """Test that successful export doesn't retry."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    success_response = Mock()
    success_response.partial_success = None
    client.traces.create = Mock(return_value=success_response)

    result = exporter.export([span])

    assert result == snapshot(SpanExportResult.SUCCESS)
    assert client.traces.create.call_count == snapshot(1)


@patch("lilypad._internal.otel.exporters.exporters.time.sleep")
def test_exponential_backoff_cap(mock_sleep: Mock, span: Mock) -> None:
    """Test that exponential backoff is capped at 5 seconds."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=5)

    success_response = Mock()
    success_response.partial_success = None
    client.traces.create = Mock(
        side_effect=[Exception("Error")] * 4 + [success_response]
    )

    result = exporter.export([span])

    assert result == snapshot(SpanExportResult.SUCCESS)
    assert mock_sleep.call_count == snapshot(4)

    calls = [call[0][0] for call in mock_sleep.call_args_list]
    assert calls == snapshot([0.1, 0.2, 0.4, 0.8])


def test_missing_telemetry_endpoint_returns_failure(span: Mock) -> None:
    """Test that export fails when client doesn't have telemetry endpoint."""
    client = Mock()
    del client.telemetry

    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    result = exporter.export([span])

    assert result == snapshot(SpanExportResult.FAILURE)
    assert hasattr(client, "telemetry") == snapshot(False)


def test_empty_spans_still_success() -> None:
    """Test that empty span list returns success without checking endpoint."""
    client = Mock()

    del client.telemetry

    exporter = LilypadOTLPExporter(client=client)

    result = exporter.export([])

    assert result == snapshot(SpanExportResult.SUCCESS)


@pytest.fixture
def mock_span_ids() -> Generator[None, None, None]:
    """Mock trace and span ID generation for consistent testing."""
    trace_counter = 0
    span_counter = 0

    def generate_trace_id() -> int:
        nonlocal trace_counter
        trace_counter += 1
        return trace_counter

    def generate_span_id() -> int:
        nonlocal span_counter
        span_counter += 1
        return span_counter

    with (
        patch.object(
            RandomIdGenerator, "generate_trace_id", side_effect=generate_trace_id
        ),
        patch.object(
            RandomIdGenerator, "generate_span_id", side_effect=generate_span_id
        ),
    ):
        yield


@pytest.fixture
def frozen_time() -> Generator[time_machine.Coordinates, None, None]:
    """Freeze time for consistent timestamps using time-machine."""
    with time_machine.travel(
        datetime(2023, 11, 15, 10, 13, 20, tzinfo=timezone.utc), tick=False
    ) as traveller:
        yield traveller


@pytest.fixture
def resource() -> Resource:
    """Create a test resource."""
    return Resource.create({"service.name": "test-service"})


@pytest.fixture(autouse=True)
def auto_advance_time(
    frozen_time: time_machine.Coordinates,
) -> Generator[None, None, None]:
    """Automatically advance time when spans exit."""
    from opentelemetry.sdk.trace import Span

    original_end = Span.end

    def patched_end(self, end_time=None) -> None:
        frozen_time.shift(delta=0.001)
        return original_end(self, end_time)

    with patch.object(Span, "end", patched_end):
        yield


@pytest.fixture
def provider_with_memory_exporter(
    resource: Resource, mock_span_ids: None, auto_advance_time: None
) -> tuple[TracerProvider, InMemorySpanExporter]:
    """Create TracerProvider with InMemorySpanExporter."""

    provider = TracerProvider(resource=resource, id_generator=RandomIdGenerator())
    memory_exporter = InMemorySpanExporter()
    processor = SimpleSpanProcessor(memory_exporter)
    provider.add_span_processor(processor)

    return provider, memory_exporter


def test_transport_export_single_span(
    lilypad_client: Lilypad,
    provider_with_memory_exporter: tuple[TracerProvider, InMemorySpanExporter],
) -> None:
    """Test exporting a single span with real client."""
    lilypad_client.traces.create = MagicMock(return_value=None)

    otlp_exporter = LilypadOTLPExporter(
        client=lilypad_client,
        timeout=30.0,
        max_retry_attempts=3,
    )

    provider, memory_exporter = provider_with_memory_exporter
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("test-operation") as span:
        span.set_attribute("test.key", "test-value")
        span.set_attribute("float", 1.0)
        span.set_attribute("sequence", ["a", "b"])

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = otlp_exporter.export(spans)
    assert result == snapshot(SpanExportResult.SUCCESS)

    lilypad_client.traces.create.assert_called_once()
    sent_data = lilypad_client.traces.create.call_args[1]["resource_spans"]

    assert [resource_span.dict() for resource_span in sent_data] == snapshot(
        [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "telemetry.sdk.language",
                            "value": {"stringValue": "python"},
                        },
                        {
                            "key": "telemetry.sdk.name",
                            "value": {"stringValue": "opentelemetry"},
                        },
                        {
                            "key": "telemetry.sdk.version",
                            "value": {"stringValue": "1.36.0"},
                        },
                        {
                            "key": "service.name",
                            "value": {"stringValue": "test-service"},
                        },
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "test-tracer", "version": "1.0.0"},
                        "spans": [
                            {
                                "traceId": "00000000000000000000000000000001",
                                "spanId": "0000000000000001",
                                "name": "test-operation",
                                "kind": 0.0,
                                "startTimeUnixNano": "1700043200000000000",
                                "endTimeUnixNano": "1700043200001000000",
                                "attributes": [
                                    {
                                        "key": "test.key",
                                        "value": {"stringValue": "test-value"},
                                    },
                                    {"key": "float", "value": {"doubleValue": 1.0}},
                                    {
                                        "key": "sequence",
                                        "value": {"stringValue": "['a', 'b']"},
                                    },
                                ],
                                "status": {"code": 0.0, "message": ""},
                                "parentSpanId": None,
                            }
                        ],
                    }
                ],
            }
        ]
    )


def test_transport_export_batch(
    lilypad_client: Lilypad,
    provider_with_memory_exporter: tuple[TracerProvider, InMemorySpanExporter],
) -> None:
    """Test exporting multiple spans in a batch."""
    lilypad_client.traces.create = MagicMock(return_value=None)

    otlp_exporter = LilypadOTLPExporter(
        client=lilypad_client,
        timeout=30.0,
        max_retry_attempts=3,
    )

    provider, memory_exporter = provider_with_memory_exporter
    tracer = provider.get_tracer("batch-tracer")

    for index in range(3):
        with tracer.start_as_current_span(f"operation-{index}") as span:
            span.set_attribute("index", index)

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = otlp_exporter.export(spans)
    assert result == snapshot(SpanExportResult.SUCCESS)

    lilypad_client.traces.create.assert_called_once()
    sent_data = lilypad_client.traces.create.call_args[1]["resource_spans"]

    assert [resource_span.dict() for resource_span in sent_data] == snapshot(
        [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "telemetry.sdk.language",
                            "value": {"stringValue": "python"},
                        },
                        {
                            "key": "telemetry.sdk.name",
                            "value": {"stringValue": "opentelemetry"},
                        },
                        {
                            "key": "telemetry.sdk.version",
                            "value": {"stringValue": "1.36.0"},
                        },
                        {
                            "key": "service.name",
                            "value": {"stringValue": "test-service"},
                        },
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "batch-tracer", "version": ""},
                        "spans": [
                            {
                                "traceId": "00000000000000000000000000000001",
                                "spanId": "0000000000000001",
                                "name": "operation-0",
                                "kind": 0.0,
                                "startTimeUnixNano": "1700043200000000000",
                                "endTimeUnixNano": "1700043200001000000",
                                "attributes": [
                                    {"key": "index", "value": {"intValue": "0"}}
                                ],
                                "status": {"code": 0.0, "message": ""},
                                "parentSpanId": None,
                            },
                            {
                                "traceId": "00000000000000000000000000000002",
                                "spanId": "0000000000000002",
                                "name": "operation-1",
                                "kind": 0.0,
                                "startTimeUnixNano": "1700043200001000000",
                                "endTimeUnixNano": "1700043200002000000",
                                "attributes": [
                                    {"key": "index", "value": {"intValue": "1"}}
                                ],
                                "status": {"code": 0.0, "message": ""},
                                "parentSpanId": None,
                            },
                            {
                                "traceId": "00000000000000000000000000000003",
                                "spanId": "0000000000000003",
                                "name": "operation-2",
                                "kind": 0.0,
                                "startTimeUnixNano": "1700043200002000000",
                                "endTimeUnixNano": "1700043200003000000",
                                "attributes": [
                                    {"key": "index", "value": {"intValue": "2"}}
                                ],
                                "status": {"code": 0.0, "message": ""},
                                "parentSpanId": None,
                            },
                        ],
                    }
                ],
            }
        ]
    )


def test_immediate_start_exporter(
    lilypad_client: Lilypad,
    provider_with_memory_exporter: tuple[TracerProvider, InMemorySpanExporter],
) -> None:
    """Test ImmediateStartExporter with real client."""
    lilypad_client.traces.create = MagicMock(return_value=None)

    otlp_exporter = LilypadOTLPExporter(
        client=lilypad_client, timeout=30.0, max_retry_attempts=2
    )

    provider, memory_exporter = provider_with_memory_exporter
    tracer = provider.get_tracer("start-tracer", "1.0.0")

    with tracer.start_as_current_span("start-event-test") as span:
        span.set_attribute("event.type", "start")

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    if spans:
        result = otlp_exporter.export([spans[0]])
        assert result == snapshot(SpanExportResult.SUCCESS)

        lilypad_client.traces.create.assert_called_once()
        sent_data = lilypad_client.traces.create.call_args[1]["resource_spans"]

        assert [resource_span.dict() for resource_span in sent_data] == snapshot(
            [
                {
                    "resource": {
                        "attributes": [
                            {
                                "key": "telemetry.sdk.language",
                                "value": {"stringValue": "python"},
                            },
                            {
                                "key": "telemetry.sdk.name",
                                "value": {"stringValue": "opentelemetry"},
                            },
                            {
                                "key": "telemetry.sdk.version",
                                "value": {"stringValue": "1.36.0"},
                            },
                            {
                                "key": "service.name",
                                "value": {"stringValue": "test-service"},
                            },
                        ]
                    },
                    "scopeSpans": [
                        {
                            "scope": {"name": "start-tracer", "version": "1.0.0"},
                            "spans": [
                                {
                                    "traceId": "00000000000000000000000000000001",
                                    "spanId": "0000000000000001",
                                    "name": "start-event-test",
                                    "kind": 0.0,
                                    "startTimeUnixNano": "1700043200000000000",
                                    "endTimeUnixNano": "1700043200001000000",
                                    "attributes": [
                                        {
                                            "key": "event.type",
                                            "value": {"stringValue": "start"},
                                        }
                                    ],
                                    "status": {"code": 0.0, "message": ""},
                                    "parentSpanId": None,
                                }
                            ],
                        }
                    ],
                }
            ]
        )


def test_otlp_exporter(
    lilypad_client: Lilypad,
    provider_with_memory_exporter: tuple[TracerProvider, InMemorySpanExporter],
) -> None:
    """Test LilypadOTLPExporter with real client."""
    lilypad_client.traces.create = MagicMock(return_value=None)

    otlp_exporter = LilypadOTLPExporter(client=lilypad_client, timeout=30.0)

    provider, memory_exporter = provider_with_memory_exporter
    tracer = provider.get_tracer("otlp-tracer", "2.0.0")

    for index in range(2):
        with tracer.start_as_current_span(f"otlp-span-{index}") as span:
            span.set_attribute("otlp.test", True)
            span.set_attribute("index", index)

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = otlp_exporter.export(spans)
    assert result == snapshot(SpanExportResult.SUCCESS)

    lilypad_client.traces.create.assert_called_once()
    sent_data = lilypad_client.traces.create.call_args[1]["resource_spans"]

    assert [resource_span.dict() for resource_span in sent_data] == snapshot(
        [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "telemetry.sdk.language",
                            "value": {"stringValue": "python"},
                        },
                        {
                            "key": "telemetry.sdk.name",
                            "value": {"stringValue": "opentelemetry"},
                        },
                        {
                            "key": "telemetry.sdk.version",
                            "value": {"stringValue": "1.36.0"},
                        },
                        {
                            "key": "service.name",
                            "value": {"stringValue": "test-service"},
                        },
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "otlp-tracer", "version": "2.0.0"},
                        "spans": [
                            {
                                "traceId": "00000000000000000000000000000001",
                                "spanId": "0000000000000001",
                                "name": "otlp-span-0",
                                "kind": 0.0,
                                "startTimeUnixNano": "1700043200000000000",
                                "endTimeUnixNano": "1700043200001000000",
                                "attributes": [
                                    {"key": "otlp.test", "value": {"boolValue": True}},
                                    {"key": "index", "value": {"intValue": "0"}},
                                ],
                                "status": {"code": 0.0, "message": ""},
                                "parentSpanId": None,
                            },
                            {
                                "traceId": "00000000000000000000000000000002",
                                "spanId": "0000000000000002",
                                "name": "otlp-span-1",
                                "kind": 0.0,
                                "startTimeUnixNano": "1700043200001000000",
                                "endTimeUnixNano": "1700043200002000000",
                                "attributes": [
                                    {"key": "otlp.test", "value": {"boolValue": True}},
                                    {"key": "index", "value": {"intValue": "1"}},
                                ],
                                "status": {"code": 0.0, "message": ""},
                                "parentSpanId": None,
                            },
                        ],
                    }
                ],
            }
        ]
    )


def test_full_pipeline(
    lilypad_client: Lilypad,
    mock_span_ids: None,
    frozen_time: time_machine.Coordinates,
) -> None:
    """Test complete pipeline with two-phase export using VCR."""
    lilypad_client.traces.create = MagicMock(return_value=None)

    otlp_exporter = LilypadOTLPExporter(
        client=lilypad_client,
        timeout=30.0,
        max_retry_attempts=3,
    )

    batch_processor = BatchSpanProcessor(
        span_exporter=otlp_exporter,
        max_queue_size=2048,
        schedule_delay_millis=5000,
        export_timeout_millis=30000,
        max_export_batch_size=512,
    )

    executor = ThreadPoolExecutor(
        max_workers=2,
        thread_name_prefix="lilypad-span-processor",
    )

    processor = LilypadSpanProcessor(
        otlp_exporter=otlp_exporter,
        batch_processor=batch_processor,
        executor=executor,
    )

    provider = TracerProvider(id_generator=RandomIdGenerator())
    provider.add_span_processor(processor)
    set_tracer_provider(provider)

    tracer = provider.get_tracer("full-pipeline-tracer", "1.0.0")

    with tracer.start_as_current_span("parent-operation") as parent:
        parent.set_attribute("operation.type", "parent")
        parent.set_attribute("test.framework", "pytest")

        with tracer.start_as_current_span("child-operation-1") as child1:
            child1.set_attribute("operation.type", "child")
            child1.set_attribute("child.index", 1)

        with tracer.start_as_current_span("child-operation-2") as child2:
            child2.set_attribute("operation.type", "child")
            child2.set_attribute("child.index", 2)

    processor.force_flush(timeout_millis=30000)

    provider.shutdown()

    assert lilypad_client.traces.create.call_count >= snapshot(4)
    all_calls_data = []
    for call in lilypad_client.traces.create.call_args_list:
        sent_data = call[1]["resource_spans"]
        all_calls_data.extend([resource_span.dict() for resource_span in sent_data])

    all_calls_data.sort(
        key=lambda x: (
            x["scopeSpans"][0]["spans"][0]["spanId"]
            if x.get("scopeSpans") and x["scopeSpans"][0].get("spans")
            else "",
            x["scopeSpans"][0]["spans"][0]["endTimeUnixNano"]
            if x.get("scopeSpans") and x["scopeSpans"][0].get("spans")
            else "",
        )
    )


def test_spans_with_invalid_context_are_skipped(
    lilypad_client: Lilypad,
):
    """Tests that the exporter skips any spans that do not have a valid context."""
    lilypad_client.traces.create = MagicMock(return_value=None)
    exporter = LilypadOTLPExporter(client=lilypad_client)

    invalid_span = ReadableSpan(name="invalid", context=INVALID_SPAN_CONTEXT)

    result = exporter.export([invalid_span])
    assert result == snapshot(SpanExportResult.SUCCESS)
    lilypad_client.traces.create.assert_called_once_with(resource_spans=[])
