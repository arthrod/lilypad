"""Shared test fixtures for OpenTelemetry tests."""

from __future__ import annotations

import os
import re
import site
import sys
from pathlib import Path
from types import ModuleType
from typing import Generator, get_args

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import ProxyTracerProvider

from lilypad._internal.otel.propagation import (
    reset_propagator,
    ENV_PROPAGATOR_FORMAT,
    ENV_PROPAGATOR_SET_GLOBAL,
    PropagatorFormat,
)

PROPAGATOR_FORMATS = list(get_args(PropagatorFormat))

VALID_TRACEPARENT = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
VALID_TRACE_ID = int("0af7651916cd43dd8448eb211c80319c", 16)
VALID_SPAN_ID = int("b7ad6b7169203331", 16)

TRACEPARENT_PATTERN = re.compile(r"^00-[0-9a-f]{32}-[0-9a-f]{16}-01$")

TRACEPARENT_REGEX = re.compile(
    r"^(?P<version>[0-9a-f]{2})-"
    r"(?P<trace_id>[0-9a-f]{32})-"
    r"(?P<span_id>[0-9a-f]{16})-"
    r"(?P<trace_flags>[0-9a-f]{2})$"
)

USER_AGENT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^python-requests/[\d.]+$"), "<user-agent-requests>"),
    (re.compile(r"^python-urllib3/[\d.]+$"), "<user-agent-urllib3>"),
    (re.compile(r"^python-httpx/[\d.]+$"), "<user-agent-httpx>"),
    (re.compile(r"^Python/[\d.]+ aiohttp/[\d.]+$"), "<user-agent-aiohttp>"),
]

__all__ = [
    "PROPAGATOR_FORMATS",
    "TRACEPARENT_PATTERN",
    "TRACEPARENT_REGEX",
    "USER_AGENT_PATTERNS",
    "VALID_SPAN_ID",
    "VALID_TRACEPARENT",
    "VALID_TRACE_ID",
]


@pytest.fixture
def valid_carrier() -> dict[str, str]:
    """Return a valid carrier with traceparent header for testing."""
    return {"traceparent": VALID_TRACEPARENT}


@pytest.fixture(autouse=True)
def reset_propagator_fixture() -> Generator[None, None, None]:
    """Reset the global propagator singleton between tests."""
    yield
    reset_propagator()


@pytest.fixture(autouse=True)
def reset_environment() -> Generator[None, None, None]:
    """Reset environment variables between tests."""
    original_propagator_env = os.environ.get(ENV_PROPAGATOR_FORMAT)
    original_set_global_env = os.environ.get(ENV_PROPAGATOR_SET_GLOBAL)

    yield

    if original_propagator_env is None:
        os.environ.pop(ENV_PROPAGATOR_FORMAT, None)
    else:
        os.environ[ENV_PROPAGATOR_FORMAT] = original_propagator_env

    if original_set_global_env is None:
        os.environ.pop(ENV_PROPAGATOR_SET_GLOBAL, None)
    else:
        os.environ[ENV_PROPAGATOR_SET_GLOBAL] = original_set_global_env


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
