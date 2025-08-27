"""VCR-based tests for exporters with real HTTP interactions."""

import os
import time
from concurrent.futures import ThreadPoolExecutor
import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SpanExportResult, SimpleSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.trace import (
    set_tracer_provider,
    Status,
    StatusCode,
    Link,
    SpanContext,
    TraceFlags,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from lilypad._internal.otel.exporters.config import (
    ConfigureExportersConfig,
    configure_exporters,
)
from lilypad._internal.otel.exporters.transport import (
    TelemetryTransport,
    TelemetryConfig,
)
from lilypad._internal.otel.exporters.exporters import (
    ImmediateStartExporter,
    LilypadOTLPExporter,
)


@pytest.fixture
def test_resource():
    """Create a test resource."""
    return Resource.create({"service.name": "test-service"})


@pytest.fixture
def test_provider_with_memory_exporter(test_resource):
    """Create TracerProvider with InMemorySpanExporter."""
    provider = TracerProvider(resource=test_resource)
    memory_exporter = InMemorySpanExporter()
    processor = SimpleSpanProcessor(memory_exporter)
    provider.add_span_processor(processor)
    return provider, memory_exporter


@pytest.mark.vcr()
def test_transport_export_single_span(
    lilypad_client, test_provider_with_memory_exporter
):
    """Test exporting a single span with real client."""
    transport = TelemetryTransport(
        client=lilypad_client,
        config=TelemetryConfig(timeout=30.0, max_retry_attempts=3),
    )

    provider, memory_exporter = test_provider_with_memory_exporter
    tracer = provider.get_tracer("test-tracer", "1.0.0")

    with tracer.start_as_current_span("test-operation") as span:
        span.set_attribute("test.key", "test-value")

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_transport_export_batch(lilypad_client, test_provider_with_memory_exporter):
    """Test exporting multiple spans in a batch."""
    transport = TelemetryTransport(
        client=lilypad_client,
        config=TelemetryConfig(),
    )

    provider, memory_exporter = test_provider_with_memory_exporter
    tracer = provider.get_tracer("batch-tracer")

    for index in range(3):
        with tracer.start_as_current_span(f"operation-{index}") as span:
            span.set_attribute("index", index)
            time.sleep(0.001)

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_immediate_start_exporter(lilypad_client, test_provider_with_memory_exporter):
    """Test ImmediateStartExporter with real client."""
    transport = TelemetryTransport(client=lilypad_client, config=TelemetryConfig())
    start_exporter = ImmediateStartExporter(transport=transport, max_retry_attempts=2)

    provider, memory_exporter = test_provider_with_memory_exporter
    tracer = provider.get_tracer("start-tracer", "1.0.0")

    with tracer.start_as_current_span("start-event-test") as span:
        span.set_attribute("event.type", "start")

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    if spans:
        result = start_exporter.export_start_event(spans[0])
        assert result is True


@pytest.mark.vcr()
def test_otlp_exporter(lilypad_client, test_provider_with_memory_exporter):
    """Test LilypadOTLPExporter with real client."""
    transport = TelemetryTransport(client=lilypad_client, config=TelemetryConfig())
    otlp_exporter = LilypadOTLPExporter(transport=transport, timeout=30.0)

    provider, memory_exporter = test_provider_with_memory_exporter
    tracer = provider.get_tracer("otlp-tracer", "2.0.0")

    for index in range(2):
        with tracer.start_as_current_span(f"otlp-span-{index}") as span:
            span.set_attribute("otlp.test", True)
            span.set_attribute("index", index)

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = otlp_exporter.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_full_pipeline_with_vcr(lilypad_client):
    """Test complete pipeline with two-phase export using VCR."""
    config = ConfigureExportersConfig(
        client=lilypad_client,
        base_url=os.getenv("LILYPAD_BASE_URL", "http://localhost:3000"),
        timeout=30.0,
        max_retry_attempts=3,
    )

    processor = configure_exporters(config)

    provider = TracerProvider()
    provider.add_span_processor(processor)
    set_tracer_provider(provider)

    tracer = provider.get_tracer("full-pipeline-tracer", "1.0.0")

    with tracer.start_as_current_span("parent-operation") as parent:
        parent.set_attribute("operation.type", "parent")
        parent.set_attribute("test.framework", "pytest")

        with tracer.start_as_current_span("child-operation-1") as child1:
            child1.set_attribute("operation.type", "child")
            child1.set_attribute("child.index", 1)
            time.sleep(0.001)

        with tracer.start_as_current_span("child-operation-2") as child2:
            child2.set_attribute("operation.type", "child")
            child2.set_attribute("child.index", 2)
            time.sleep(0.001)

    processor.force_flush(timeout_millis=30000)

    provider.shutdown()

    assert processor._shutdown is True


@pytest.mark.vcr()
def test_error_span_export(lilypad_client, test_provider_with_memory_exporter):
    """Test exporting spans with error status."""
    transport = TelemetryTransport(client=lilypad_client, config=TelemetryConfig())

    provider, memory_exporter = test_provider_with_memory_exporter
    tracer = provider.get_tracer("error-tracer", "1.0.0")

    with tracer.start_as_current_span("error-operation") as span:
        span.set_attribute("error.type", "ValueError")
        span.set_attribute("error.message", "Test error message")
        span.set_attribute("http.status_code", 500)
        span.set_status(Status(StatusCode.ERROR, "Internal Server Error"))
        span.record_exception(ValueError("Test error message"))

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS


@pytest.mark.vcr()
def test_concurrent_exports(lilypad_client):
    """Test concurrent span exports."""
    transport = TelemetryTransport(client=lilypad_client, config=TelemetryConfig())

    def create_and_export_span(index: int) -> SpanExportResult:
        """Create and export a span with given index."""
        resource = Resource.create({"service.name": "concurrent-service"})
        provider = TracerProvider(resource=resource)
        memory_exporter = InMemorySpanExporter()
        processor = SimpleSpanProcessor(memory_exporter)
        provider.add_span_processor(processor)

        tracer = provider.get_tracer("concurrent-tracer", "1.0.0")

        with tracer.start_as_current_span(f"concurrent-span-{index}") as span:
            span.set_attribute("concurrent.index", index)

        provider.force_flush()
        spans = memory_exporter.get_finished_spans()

        return transport.export(spans)

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(create_and_export_span, index) for index in range(5)]
        results = [future.result() for future in futures]

    assert all(result == SpanExportResult.SUCCESS for result in results)


@pytest.mark.vcr()
def test_span_with_events_and_links(lilypad_client, test_provider_with_memory_exporter):
    """Test exporting spans with events and links."""
    transport = TelemetryTransport(client=lilypad_client, config=TelemetryConfig())

    provider, memory_exporter = test_provider_with_memory_exporter
    tracer = provider.get_tracer("events-tracer", "1.0.0")

    link_context = SpanContext(
        trace_id=0x111222333444555666777888999AAAB,
        span_id=0x1122334455667788,
        is_remote=True,
        trace_flags=TraceFlags(0x01),
    )
    links = [Link(link_context, {"link.type": "follows_from"})]

    with tracer.start_as_current_span("span-with-events", links=links) as span:
        span.set_attribute("has.events", True)
        span.add_event("processing.started", {"item.count": 10})
        time.sleep(0.001)
        span.add_event("processing.completed", {"items.processed": 10, "success": True})

    provider.force_flush()
    spans = memory_exporter.get_finished_spans()

    result = transport.export(spans)
    assert result == SpanExportResult.SUCCESS
