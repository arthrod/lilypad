"""Common fixtures for lilypad tests.

This module provides shared fixtures that can be used across all lilypad test modules.
"""

import os
from typing import Generator

import pytest
from dotenv import load_dotenv
from openai import OpenAI
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import ProxyTracerProvider

from lilypad._internal.otel.openai import instrument_openai


@pytest.fixture
def span_exporter() -> Generator[InMemorySpanExporter, None, None]:
    """Set up InMemorySpanExporter for testing span content.

    Yields:
        InMemorySpanExporter instance that captures spans
    """
    current_provider = trace.get_tracer_provider()
    if isinstance(current_provider, ProxyTracerProvider):
        provider = TracerProvider()
        trace.set_tracer_provider(provider)
    else:
        provider = current_provider
    exporter = InMemorySpanExporter()
    processor = SimpleSpanProcessor(exporter)
    if isinstance(provider, TracerProvider):
        provider.add_span_processor(processor)

    exporter.clear()
    yield exporter
    exporter.clear()


@pytest.fixture
def openai_api_key() -> str:
    """Get OpenAI API key from environment or return dummy key."""
    load_dotenv()
    return os.getenv("OPENAI_API_KEY", "test-api-key")


@pytest.fixture
def openai_client(openai_api_key: str):
    """Create instrumented OpenAI client."""
    client = OpenAI(api_key=openai_api_key)
    instrument_openai(client)
    return client


__all__ = ["openai_api_key", "openai_client", "span_exporter"]
