"""Test fixtures for exporters module."""

import os
import pytest
from dotenv import load_dotenv
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from lilypad._internal.otel.exporters.config import ConfigureExportersConfig
from lilypad._internal.otel.exporters.transport import (
    TelemetryTransport,
    TelemetryConfig,
)
from lilypad._internal.otel.exporters.exporters import (
    ImmediateStartExporter,
    LilypadOTLPExporter,
)
from lilypad._internal.otel.exporters.processors import LLMSpanProcessor
from lilypad.client import get_client


@pytest.fixture(scope="module")
def vcr_config():
    """VCR configuration for exporter tests.

    Override the default VCR config to not match on body since
    telemetry spans have varying IDs and timestamps.
    """
    return {
        "record_mode": "new_episodes",
        "match_on": ["method", "uri"],
        "filter_headers": [
            "authorization",
            "x-api-key",
            "x-fern-language",
            "user-agent",
            "accept",
            "accept-encoding",
            "connection",
            "host",
        ],
    }


@pytest.fixture
def lilypad_api_key() -> str:
    """Get Lilypad API key from environment or return dummy key."""
    load_dotenv()
    return os.getenv("LILYPAD_API_KEY", "test-api-key")


@pytest.fixture
def lilypad_base_url() -> str:
    """Get Lilypad base URL from environment or return default."""
    load_dotenv()
    return os.getenv("LILYPAD_BASE_URL", "http://localhost:3000")


@pytest.fixture
def lilypad_client(lilypad_api_key: str, lilypad_base_url: str):
    """Create real Fern-generated client for VCR tests."""
    return get_client(
        api_key=lilypad_api_key,
        base_url=lilypad_base_url,
    )


@pytest.fixture
def exporter_config(lilypad_client, lilypad_base_url):
    """Create test exporter configuration."""
    return ConfigureExportersConfig(
        client=lilypad_client,
        base_url=lilypad_base_url,
        timeout=30.0,
        max_retry_attempts=3,
    )


@pytest.fixture
def telemetry_config():
    """Create test telemetry configuration."""
    return TelemetryConfig(
        timeout=30.0,
        max_retry_attempts=3,
    )


@pytest.fixture
def transport(lilypad_client, telemetry_config):
    """Create transport with real client for VCR tests."""
    return TelemetryTransport(client=lilypad_client, config=telemetry_config)


@pytest.fixture
def immediate_start_exporter(transport):
    """Create ImmediateStartExporter with transport."""
    return ImmediateStartExporter(transport=transport, max_retry_attempts=3)


@pytest.fixture
def otlp_exporter(transport):
    """Create LilypadOTLPExporter with transport."""
    return LilypadOTLPExporter(transport=transport, timeout=30.0)


@pytest.fixture
def batch_processor(otlp_exporter):
    """Create BatchSpanProcessor with OTLP exporter."""
    return BatchSpanProcessor(otlp_exporter)


@pytest.fixture
def llm_processor(immediate_start_exporter, batch_processor):
    """Create LLMSpanProcessor with both exporters."""
    return LLMSpanProcessor(
        start_exporter=immediate_start_exporter,
        batch_processor=batch_processor,
    )


@pytest.fixture
def span_exporter():
    """Create InMemorySpanExporter for capturing spans."""
    exporter = InMemorySpanExporter()
    exporter.clear()
    return exporter


@pytest.fixture
def tracer_provider(span_exporter):
    """Create TracerProvider with InMemorySpanExporter."""
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(span_exporter))
    return provider


@pytest.fixture(autouse=True)
def cleanup_environment():
    """Clean up environment after each test."""
    yield
