"""Aiohttp instrumentation for context propagation."""

from __future__ import annotations

import logging

import aiohttp

from ._base_instrumentor import ContextInjectionSpec, HttpContextInstrumentor
from ..propagation import ContextPropagator

logger = logging.getLogger(__name__)


class AiohttpInstrumentor(HttpContextInstrumentor):
    """Instrumentor for aiohttp library to inject trace context into outbound requests."""

    def instrumentation_dependencies(self) -> list[str]:
        """Return list of packages this instrumentor depends on."""
        return ["aiohttp"]

    @property
    def wrap_specs(self) -> tuple[ContextInjectionSpec, ...]:
        """Return specifications for all methods to instrument."""
        return (
            ContextInjectionSpec(
                target_cls=aiohttp.ClientSession,
                method_name="_request",
                is_async=True,
                error_log_level=logging.WARNING,
                error_log_message_template="Failed to inject context into aiohttp request: {exception_type}: {exception}",
            ),
        )

    @property
    def logger(self) -> logging.Logger:
        """Return the module-specific logger."""
        return logger

    @property
    def instrumented_log_message(self) -> str:
        """Return the log message to display after successful instrumentation."""
        return "Successfully instrumented aiohttp"

    @property
    def uninstrumented_log_message(self) -> str:
        """Return the log message to display after successful uninstrumentation."""
        return "Successfully uninstrumented aiohttp"


_instrumentor = AiohttpInstrumentor()


def instrument_aiohttp(*, propagator: ContextPropagator | None = None) -> None:
    """Instrument aiohttp to propagate trace context in outbound HTTP requests.

    After calling this function, all requests made through aiohttp.ClientSession
    will automatically include trace context headers.

    This function is idempotent - calling it multiple times is safe.

    Args:
        propagator: Optional custom ContextPropagator to use for context injection.
                   If not provided, the global propagator will be used.

    Example:
        ```python
        from lilypad import configure, instrument_aiohttp

        configure()
        instrument_aiohttp()

        async with aiohttp.ClientSession() as session:
            async with session.get("https://api.example.com/endpoint") as response:
                data = await response.text()
        ```
    """
    if not _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.instrument(propagator=propagator)


def uninstrument_aiohttp() -> None:
    """Remove aiohttp instrumentation.

    After calling this function, aiohttp requests will no longer automatically
    include trace context headers.

    Example:
        ```python
        from lilypad import uninstrument_aiohttp

        uninstrument_aiohttp()
        ```
    """
    if _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.uninstrument()


__all__ = [
    "instrument_aiohttp",
    "uninstrument_aiohttp",
]
