"""Configuration utilities for Lilypad SDK initialization and setup."""

import logging
from concurrent.futures import ThreadPoolExecutor
from secrets import token_bytes

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.id_generator import IdGenerator
from opentelemetry.trace import INVALID_SPAN_ID, INVALID_TRACE_ID
from rich.logging import RichHandler

from .client import Lilypad, create_export_client
from .otel.exporters.constants import (
    DEFAULT_MAX_RETRY_ATTEMPTS,
    DEFAULT_TIMEOUT,
)
from .otel.exporters.exporters import LilypadOTLPExporter
from .otel.exporters.processors import LilypadSpanProcessor
from .settings import get_settings

DEFAULT_LOG_LEVEL: int = logging.INFO


def _configure_exporters(
    client: Lilypad,
    timeout: float | None = None,
    max_retry_attempts: int | None = None,
) -> LilypadSpanProcessor:
    """Configure the two-phase export system.

    This is the main entry point for setting up Lilypad exporters.
    It creates and configures all necessary components for the
    two-phase export system.

    Args:
        client: The Lilypad client instance.
        timeout: Timeout in seconds for API requests.
        max_retry_attempts: Maximum number of retry attempts for failed requests.
    Returns:
        Configured LilypadSpanProcessor ready for use with OpenTelemetry.
    """
    if not timeout:
        timeout = DEFAULT_TIMEOUT
    if not max_retry_attempts:
        max_retry_attempts = DEFAULT_MAX_RETRY_ATTEMPTS

    otlp_exporter = LilypadOTLPExporter(
        client=client,
        timeout=timeout,
        max_retry_attempts=max_retry_attempts,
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

    return LilypadSpanProcessor(
        otlp_exporter=otlp_exporter,
        batch_processor=batch_processor,
        executor=executor,
    )


class CryptoIdGenerator(IdGenerator):
    """Generate span/trace IDs with cryptographically secure randomness."""

    def _random_int(self, n_bytes: int) -> int:
        """Generate a random integer with the specified number of bytes."""
        return int.from_bytes(token_bytes(n_bytes), "big")

    def generate_span_id(self) -> int:
        """Generate a valid 64-bit span ID using secure random bytes."""
        span_id = self._random_int(8)
        while span_id == INVALID_SPAN_ID:
            span_id = self._random_int(8)
        return span_id

    def generate_trace_id(self) -> int:
        """Generate a valid 128-bit trace ID using secure random bytes."""
        trace_id = self._random_int(16)
        while trace_id == INVALID_TRACE_ID:
            trace_id = self._random_int(16)
        return trace_id


def configure(
    *,
    log_handlers: list[logging.Handler] | None = None,
    log_format: str | None = None,
    log_level: int = DEFAULT_LOG_LEVEL,
    timeout: float = 30.0,
    max_retry_attempts: int = 3,
) -> None:
    """Configure the lilypad SDK.

    Sets up logging and optionally configures OpenTelemetry exporters for
    two-phase telemetry. This function retrieves API key and base URL from
    the settings context if not explicitly provided.

    Args:
        log_handlers: Custom logging handlers to use. If None, defaults to RichHandler.
        log_format: Custom logging format. If None, defaults to a standard format.
        log_level: The logging level to set. Defaults to logging.INFO.
        timeout: Request timeout in seconds for telemetry operations.
        max_retry_attempts: Maximum number of retry attempts for failed exports.

    Example:
        # Set API key via settings context
        from lilypad import settings, configure

        with settings(api_key="your-api-key"):
            configure()  # Will use API key from context
    """
    logger = logging.getLogger("lilypad")
    logger.setLevel(log_level)
    logger.handlers.clear()
    handlers = log_handlers or [RichHandler()]
    for handler in handlers:
        handler.setFormatter(logging.Formatter(log_format))
        logger.addHandler(handler)

    if trace.get_tracer_provider().__class__.__name__ == "TracerProvider":
        logger.info("TracerProvider already initialized.")  # noqa: T201
        return

    current_settings = get_settings()

    api_key = current_settings.api_key

    if api_key:
        client = create_export_client(
            base_url=current_settings.base_url,
            api_key=api_key,
            timeout=timeout,
        )

        current_provider = trace.get_tracer_provider()
        if isinstance(current_provider, TracerProvider):
            processor = _configure_exporters(
                client=client,
                timeout=timeout,
                max_retry_attempts=max_retry_attempts,
            )
            current_provider.add_span_processor(processor)
            logger.info("Added Lilypad exporters to existing TracerProvider")
        else:
            provider = TracerProvider()

            processor = _configure_exporters(
                client=client,
                timeout=timeout,
                max_retry_attempts=max_retry_attempts,
            )
            provider.add_span_processor(processor)

            trace.set_tracer_provider(provider)
            logger.info("Configured Lilypad OpenTelemetry exporters")
