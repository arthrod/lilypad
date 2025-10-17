"""Tests for configuration helpers that wire up tracing."""

import logging
import os
from contextlib import contextmanager
from typing import Generator, cast
from unittest.mock import MagicMock, Mock, patch

import pytest
from opentelemetry import trace
from opentelemetry.propagators.b3 import B3SingleFormat
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import INVALID_SPAN_ID, INVALID_TRACE_ID, ProxyTracerProvider
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.util._once import Once

from lilypad._internal.otel import propagation
from lilypad._internal.client import close_cached_clients
from lilypad._internal.configuration import CryptoIdGenerator, configure
from lilypad._internal.otel.exporters.constants import (
    DEFAULT_MAX_RETRY_ATTEMPTS,
    DEFAULT_TIMEOUT,
)
from lilypad._internal.otel.exporters.processors import LilypadSpanProcessor
from lilypad._internal.otel.propagation import PropagatorFormat
from lilypad._internal.settings import settings
from .otel.conftest import PROPAGATOR_FORMATS


@pytest.fixture(autouse=True)
def clear_logger_handlers() -> Generator[None, None, None]:
    """Clear logger handlers after each test to prevent pollution."""
    logger = logging.getLogger("lilypad")
    original_level = logger.level
    yield
    logger.handlers.clear()
    logger.setLevel(original_level)


def _shutdown_span_processors(provider: TracerProvider | ProxyTracerProvider) -> None:
    """Best-effort shutdown of span processors to avoid leaking exporters."""
    active_span_processor = getattr(provider, "_active_span_processor", None)
    if active_span_processor is None:
        return

    processors = getattr(active_span_processor, "_span_processors", [])
    for processor in processors:
        if isinstance(processor, LilypadSpanProcessor):
            processor.shutdown()


@contextmanager
def patched_provider(
    target_provider: TracerProvider | ProxyTracerProvider,
) -> Generator[TracerProvider | ProxyTracerProvider, None, None]:
    """Temporarily patch the global tracer provider and reset the once guard."""
    with (
        patch.object(trace, "_TRACER_PROVIDER", target_provider),
        patch.object(trace, "_TRACER_PROVIDER_SET_ONCE", Once()),
    ):
        yield target_provider


def test_generate_span_id() -> None:
    """Generate unique span IDs that are non-zero and within range."""
    generator = CryptoIdGenerator()
    span_ids = [generator.generate_span_id() for _ in range(100)]

    assert len(set(span_ids)) == 100
    assert all(sid != INVALID_SPAN_ID for sid in span_ids)
    assert all(0 < sid < 2**64 for sid in span_ids)


def test_generate_trace_id() -> None:
    """Generate unique trace IDs that are non-zero and within range."""
    generator = CryptoIdGenerator()
    trace_ids = [generator.generate_trace_id() for _ in range(100)]

    assert len(set(trace_ids)) == 100
    assert all(tid != INVALID_TRACE_ID for tid in trace_ids)
    assert all(0 < tid < 2**128 for tid in trace_ids)


@patch("lilypad._internal.configuration.token_bytes")
def test_regenerate_invalid_span_id(mock_token_bytes: MagicMock) -> None:
    """Retry span ID generation when the initial value is invalid."""
    generator = CryptoIdGenerator()
    mock_token_bytes.side_effect = [b"\x00" * 8, b"\x00" * 7 + b"\x01"]

    span_id = generator.generate_span_id()

    assert span_id != INVALID_SPAN_ID
    assert mock_token_bytes.call_count == 2


@patch("lilypad._internal.configuration.token_bytes")
def test_regenerate_invalid_trace_id(mock_token_bytes: MagicMock) -> None:
    """Retry trace ID generation when the initial value is invalid."""
    generator = CryptoIdGenerator()
    mock_token_bytes.side_effect = [b"\x00" * 16, b"\x00" * 15 + b"\x01"]

    trace_id = generator.generate_trace_id()

    assert trace_id != INVALID_TRACE_ID
    assert mock_token_bytes.call_count == 2


def test_configure_already_initialized(caplog: pytest.LogCaptureFixture) -> None:
    """Log a message when configure runs with an existing provider."""
    original_provider = trace.get_tracer_provider()
    provider = TracerProvider()
    try:
        trace.set_tracer_provider(provider)

        with caplog.at_level(logging.INFO):
            configure()

        assert "TracerProvider already initialized." in caplog.text
    finally:
        _shutdown_span_processors(provider)
        trace._TRACER_PROVIDER = original_provider


def test_configure_custom_log_handlers() -> None:
    """Attach custom log handlers when provided."""
    custom_handler = logging.StreamHandler()
    configure(log_handlers=[custom_handler])

    logger = logging.getLogger("lilypad")
    assert custom_handler in logger.handlers


def test_configure_custom_log_format() -> None:
    """Apply the requested logging format."""
    custom_format = "%(levelname)s - %(message)s"
    custom_handler = logging.StreamHandler()
    configure(log_format=custom_format, log_handlers=[custom_handler])

    logger = logging.getLogger("lilypad")
    handler = logger.handlers[0]
    assert handler.formatter is not None
    assert handler.formatter._fmt == custom_format


def test_configure_custom_log_level() -> None:
    """Apply the requested log level."""
    configure(log_level=logging.DEBUG)

    logger = logging.getLogger("lilypad")
    assert logger.level == logging.DEBUG


@patch("lilypad._internal.configuration.RichHandler")
def test_configure_with_rich_handler(mock_rich_handler: MagicMock) -> None:
    """Prefer the rich handler when it is available."""
    mock_handler = Mock()
    mock_handler.level = logging.INFO
    mock_rich_handler.return_value = mock_handler

    configure()

    mock_rich_handler.assert_called_once()
    logger = logging.getLogger("lilypad")
    assert mock_handler in logger.handlers


def test_configure_without_rich_handler() -> None:
    """Fallback to provided handlers when rich is unavailable."""
    custom_handler = logging.StreamHandler()
    configure(log_handlers=[custom_handler])

    logger = logging.getLogger("lilypad")
    assert len(logger.handlers) == 1
    assert custom_handler in logger.handlers


def test_configure_adds_processors_to_existing_provider() -> None:
    """Augment an existing tracer provider with Lilypad processors."""

    class CustomTracerProvider(TracerProvider):
        """Tracer provider used to verify processor injection."""

    original_provider = trace.get_tracer_provider()
    provider = CustomTracerProvider()
    with patched_provider(provider):
        with settings(api_key="token-config", base_url="https://example.com"):
            configure(timeout=0.1, max_retry_attempts=1)
        active_span_processor = getattr(provider, "_active_span_processor", None)
        processors = (
            getattr(active_span_processor, "_span_processors", [])
            if active_span_processor is not None
            else []
        )
        assert any(isinstance(proc, LilypadSpanProcessor) for proc in processors)
        _shutdown_span_processors(provider)
    trace._TRACER_PROVIDER = original_provider
    close_cached_clients()


def test_configure_initializes_provider_from_proxy() -> None:
    """Promote a proxy provider to a concrete tracer provider."""
    with patched_provider(ProxyTracerProvider()):
        with settings(api_key="token-config-2", base_url="https://example.net"):
            configure(timeout=0.1, max_retry_attempts=1)
        provider = trace.get_tracer_provider()
        assert isinstance(provider, TracerProvider)
        active_span_processor = getattr(provider, "_active_span_processor", None)
        processors = (
            getattr(active_span_processor, "_span_processors", [])
            if active_span_processor is not None
            else []
        )
        assert any(isinstance(proc, LilypadSpanProcessor) for proc in processors)
        _shutdown_span_processors(provider)
    close_cached_clients()


def test_configure_defaults_from_zero_values() -> None:
    """Default exporter settings when provided values are zero."""
    with patched_provider(ProxyTracerProvider()):
        with settings(api_key="token-config-3", base_url="https://example.org"):
            configure(timeout=0.0, max_retry_attempts=0)
        provider = trace.get_tracer_provider()
        active_span_processor = getattr(provider, "_active_span_processor", None)
        processors = (
            getattr(active_span_processor, "_span_processors", [])
            if active_span_processor is not None
            else []
        )
        exporter = next(
            processor.otlp_exporter
            for processor in processors
            if isinstance(processor, LilypadSpanProcessor)
        )
        assert exporter.timeout == DEFAULT_TIMEOUT
        assert exporter.max_retry_attempts == DEFAULT_MAX_RETRY_ATTEMPTS
        _shutdown_span_processors(cast(ProxyTracerProvider, provider))
    close_cached_clients()


@pytest.mark.parametrize(
    "propagator_format",
    PROPAGATOR_FORMATS,
)
def test_configure_with_propagator(propagator_format: PropagatorFormat) -> None:
    """Set up propagator via environment variable."""
    propagation._PROPAGATOR = None
    os.environ["LILYPAD_PROPAGATOR"] = propagator_format

    result = propagation.get_propagator()

    assert propagation._PROPAGATOR is not None
    assert result is propagation._PROPAGATOR


def test_propagator_initializes_on_demand() -> None:
    """Propagator is initialized when get_propagator() is called, not during configure()."""
    propagation._PROPAGATOR = None
    os.environ["LILYPAD_PROPAGATOR"] = "tracecontext"

    configure()
    assert propagation._PROPAGATOR is None

    result = propagation.get_propagator()
    assert propagation._PROPAGATOR is not None
    assert result is propagation._PROPAGATOR


def test_propagator_reconfiguration() -> None:
    """Reconfigure propagator by changing environment variable and resetting singleton."""
    propagation._PROPAGATOR = None
    os.environ["LILYPAD_PROPAGATOR"] = "tracecontext"
    result = propagation.get_propagator()
    assert isinstance(result._propagator, TraceContextTextMapPropagator)

    propagation._PROPAGATOR = None
    os.environ["LILYPAD_PROPAGATOR"] = "b3"
    result = propagation.get_propagator()
    assert isinstance(result._propagator, B3SingleFormat)
