"""Test fixtures for exporters module."""

import os
import time
from unittest.mock import Mock

import pytest
from dotenv import load_dotenv
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import SpanContext, SpanKind, Status, StatusCode

from lilypad._internal.client import Lilypad, get_sync_client
from lilypad._internal.otel.exporters.exporters import LilypadOTLPExporter
from lilypad._internal.otel.exporters.processors import LilypadSpanProcessor


@pytest.fixture
def lilypad_api_key() -> str:
    """Get Lilypad API key from environment or return dummy key."""
    load_dotenv()
    return os.getenv("LILYPAD_API_KEY", "test-api-key")


@pytest.fixture
def span() -> Mock:
    """Create a mock ReadableSpan for testing."""
    span = Mock(spec=ReadableSpan)
    span.name = "test_span"

    context = Mock(spec=SpanContext)
    context.trace_id = 0x0102030405060708090A0B0C0D0E0F10
    context.span_id = 0x0102030405060708
    context.is_remote = False
    context.trace_flags = 1
    context.trace_state = None

    span.context = context
    span.get_span_context = Mock(return_value=context)

    span.parent = None
    span.kind = SpanKind.SERVER
    span.start_time = int(time.time() * 1e9)
    span.end_time = int(time.time() * 1e9) + 1000000
    span.status = Mock(spec=Status)
    span.status.status_code = StatusCode.OK
    span.status.description = None
    span.attributes = {}
    span.events = []
    span.links = []
    span.resource = Mock()
    span.resource.attributes = {"service.name": "test-service"}
    span.instrumentation_scope = Mock()
    span.instrumentation_scope.name = "test-scope"
    span.instrumentation_scope.version = "1.0.0"
    return span


@pytest.fixture
def lilypad_base_url() -> str:
    """Get Lilypad base URL from environment or return default."""
    load_dotenv()
    return os.getenv("LILYPAD_BASE_URL", "http://localhost:3000")


@pytest.fixture
def lilypad_client(lilypad_api_key: str, lilypad_base_url: str) -> Lilypad:
    """Create real Fern-generated client for VCR tests."""
    return get_sync_client(
        api_key=lilypad_api_key,
        base_url=lilypad_base_url,
    )


@pytest.fixture
def otlp_exporter(lilypad_client: Lilypad) -> LilypadOTLPExporter:
    """Create LilypadOTLPExporter with transport."""
    return LilypadOTLPExporter(
        client=lilypad_client, timeout=30.0, max_retry_attempts=3
    )


@pytest.fixture
def batch_processor(otlp_exporter: LilypadOTLPExporter) -> BatchSpanProcessor:
    """Create BatchSpanProcessor with OTLP exporter."""
    return BatchSpanProcessor(otlp_exporter)


@pytest.fixture
def lilypad_processor(
    otlp_exporter: LilypadOTLPExporter,
    batch_processor: BatchSpanProcessor,
) -> LilypadSpanProcessor:
    """Create LilypadSpanProcessor with both exporters."""
    return LilypadSpanProcessor(
        otlp_exporter=otlp_exporter,
        batch_processor=batch_processor,
    )
