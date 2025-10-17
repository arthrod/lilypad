"""HTTPX instrumentation for context propagation."""

from __future__ import annotations

import logging

import httpx

from ._base_instrumentor import ContextInjectionSpec, HttpContextInstrumentor
from ..propagation import ContextPropagator

logger = logging.getLogger(__name__)


class HttpxInstrumentor(HttpContextInstrumentor):
    """Instrumentor for httpx library to inject trace context into outbound requests."""

    def instrumentation_dependencies(self) -> list[str]:
        """Return list of packages this instrumentor depends on."""
        return ["httpx"]

    @property
    def wrap_specs(self) -> tuple[ContextInjectionSpec, ...]:
        """Return specifications for all methods to instrument."""
        return (
            ContextInjectionSpec(
                target_cls=httpx.Client,
                method_name="request",
                is_async=False,
                error_log_level=logging.DEBUG,
                error_log_message_template="Failed to inject context into httpx request: {exception_type}: {exception}",
            ),
            ContextInjectionSpec(
                target_cls=httpx.AsyncClient,
                method_name="request",
                is_async=True,
                error_log_level=logging.DEBUG,
                error_log_message_template="Failed to inject context into httpx async request: {exception_type}: {exception}",
            ),
        )

    @property
    def logger(self) -> logging.Logger:
        """Return the module-specific logger."""
        return logger

    @property
    def instrumented_log_message(self) -> str:
        """Return the log message to display after successful instrumentation."""
        return "Successfully instrumented httpx"

    @property
    def uninstrumented_log_message(self) -> str:
        """Return the log message to display after successful uninstrumentation."""
        return "Successfully uninstrumented httpx"


_instrumentor = HttpxInstrumentor()


def instrument_httpx(*, propagator: ContextPropagator | None = None) -> None:
    """Instrument httpx to propagate trace context in outbound HTTP requests.

    After calling this function, all httpx requests made through httpx.Client
    and httpx.AsyncClient will automatically include trace context headers.

    This function is idempotent - calling it multiple times is safe.

    Args:
        propagator: Optional custom ContextPropagator to use for context injection.
                   If not provided, the global propagator will be used.

    Example:
        ```python
        from lilypad import configure, instrument_httpx

        configure()
        instrument_httpx()

        client = httpx.Client()
        response = client.get("https://api.example.com/endpoint")
        ```
    """
    if not _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.instrument(propagator=propagator)


def uninstrument_httpx() -> None:
    """Remove httpx instrumentation.

    After calling this function, httpx requests will no longer automatically
    include trace context headers.

    Example:
        ```python
        from lilypad import uninstrument_httpx

        uninstrument_httpx()
        ```
    """
    if _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.uninstrument()


__all__ = [
    "instrument_httpx",
    "uninstrument_httpx",
]
