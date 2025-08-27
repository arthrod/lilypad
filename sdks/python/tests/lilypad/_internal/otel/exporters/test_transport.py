"""Tests for transport module using real OpenTelemetry spans with VCR."""

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SpanExportResult
from opentelemetry.sdk.resources import Resource
from opentelemetry.trace import Status, StatusCode
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from lilypad._internal.otel.exporters.transport import TelemetryTransport


@pytest.fixture
def test_tracer_provider():
    """Create a TracerProvider with InMemorySpanExporter for testing."""
    resource = Resource.create({"service.name": "test-service"})
    provider = TracerProvider(resource=resource)

    memory_exporter = InMemorySpanExporter()
    processor = SimpleSpanProcessor(memory_exporter)
    provider.add_span_processor(processor)

    return provider, memory_exporter


@pytest.mark.vcr()
def test_transport_init_and_export(
    lilypad_client, telemetry_config, test_tracer_provider
):
    """Test basic transport initialization and single span export."""
    transport = TelemetryTransport(
        client=lilypad_client,
        config=telemetry_config,
    )

    provider, memory_exporter = test_tracer_provider
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("test-span") as span:
        span.set_attribute("test.key", "test.value")

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_send_batch_spans(transport, test_tracer_provider):
    """Test exporting multiple spans in a batch."""
    provider, memory_exporter = test_tracer_provider
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    for index in range(3):
        with tracer.start_as_current_span(f"span-{index}") as span:
            span.set_attribute("index", index)

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_send_nested_spans(transport, test_tracer_provider):
    """Test exporting nested parent-child spans."""
    provider, memory_exporter = test_tracer_provider
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("parent-span") as parent:
        parent.set_attribute("level", "parent")

        with tracer.start_as_current_span("child-span-1") as child1:
            child1.set_attribute("level", "child")
            child1.set_attribute("child.index", 1)

        with tracer.start_as_current_span("child-span-2") as child2:
            child2.set_attribute("level", "child")
            child2.set_attribute("child.index", 2)

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_send_span_with_events(transport, test_tracer_provider):
    """Test exporting span with events."""
    provider, memory_exporter = test_tracer_provider
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("span-with-events") as span:
        span.add_event("processing.started", {"item.count": 10})
        span.add_event("processing.completed", {"items.processed": 10})

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_send_span_with_error(transport, test_tracer_provider):
    """Test exporting span with error status."""
    provider, memory_exporter = test_tracer_provider
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("error-span") as span:
        span.set_attribute("error.type", "ValueError")
        span.set_attribute("error.message", "Invalid input")
        span.set_status(Status(StatusCode.ERROR, "Something went wrong"))
        span.record_exception(ValueError("Invalid input"))

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_send_empty_batch(transport):
    """Test exporting empty batch."""
    result = transport.export([])
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_span_with_various_attributes(transport, test_tracer_provider):
    """Test exporting span with various attribute types."""
    provider, memory_exporter = test_tracer_provider
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("attribute-test") as span:
        span.set_attribute("string_attr", "test_value")
        span.set_attribute("int_attr", 42)
        span.set_attribute("float_attr", 3.14)
        span.set_attribute("bool_attr", True)
        span.set_attribute("list_attr", ["a", "b", "c"])

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_shutdown_behavior(transport, test_tracer_provider):
    """Test transport shutdown behavior."""
    provider, memory_exporter = test_tracer_provider
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("test-span"):
        pass

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS

    transport.shutdown()
