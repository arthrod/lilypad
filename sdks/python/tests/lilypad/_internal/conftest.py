"""Common fixtures for internal tests.

This module provides shared fixtures that can be used across all _internal test modules.
"""

import sys
import site
from pathlib import Path
from types import ModuleType
from typing import Generator

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import ProxyTracerProvider


@pytest.fixture(autouse=True, scope="session")
def _register_fakepkg() -> Generator[None, None, None]:
    """Provide a synthetic third-party module with no distribution metadata."""
    module = ModuleType("fakepkg")
    base = Path(site.getsitepackages()[0]) / "fakepkg"
    module.__file__ = str(base / "__init__.py")
    module.__path__ = [str(base)]
    original = sys.modules.get("fakepkg")
    sys.modules["fakepkg"] = module
    try:
        yield
    finally:
        if original is not None:
            sys.modules["fakepkg"] = original
        else:
            sys.modules.pop("fakepkg", None)


@pytest.fixture
def span_exporter() -> Generator[InMemorySpanExporter, None, None]:
    """Set up InMemorySpanExporter for testing span content.

    Yields:
        InMemorySpanExporter instance that captures spans
    """
    current_provider = trace.get_tracer_provider()
    if isinstance(current_provider, ProxyTracerProvider):
        provider = TracerProvider()
        once = getattr(trace, "_TRACER_PROVIDER_SET_ONCE", None)
        if once is not None:
            once._done = False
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


__all__ = ["span_exporter"]
