"""Urllib3 instrumentation for context propagation."""

from __future__ import annotations

import logging

import urllib3

from ._base_instrumentor import ContextInjectionSpec, HttpContextInstrumentor
from ..propagation import ContextPropagator

logger = logging.getLogger(__name__)


class Urllib3Instrumentor(HttpContextInstrumentor):
    """Instrumentor for urllib3 library to inject trace context into outbound requests."""

    def instrumentation_dependencies(self) -> list[str]:
        """Return list of packages this instrumentor depends on."""
        return ["urllib3"]

    @property
    def wrap_specs(self) -> tuple[ContextInjectionSpec, ...]:
        """Return specifications for all methods to instrument."""
        return (
            ContextInjectionSpec(
                target_cls=urllib3.HTTPConnectionPool,
                method_name="urlopen",
                is_async=False,
                error_log_level=logging.WARNING,
                error_log_message_template="Failed to inject context into urllib3 request: {exception_type}: {exception}",
            ),
        )

    @property
    def logger(self) -> logging.Logger:
        """Return the module-specific logger."""
        return logger

    @property
    def instrumented_log_message(self) -> str:
        """Return the log message to display after successful instrumentation."""
        return "Successfully instrumented urllib3"

    @property
    def uninstrumented_log_message(self) -> str:
        """Return the log message to display after successful uninstrumentation."""
        return "Successfully uninstrumented urllib3"


_instrumentor = Urllib3Instrumentor()


def instrument_urllib3(*, propagator: ContextPropagator | None = None) -> None:
    """Instrument urllib3 to propagate trace context in outbound HTTP requests.

    After calling this function, all requests made through urllib3 connection pools
    will automatically include trace context headers.

    This function is idempotent - calling it multiple times is safe.

    Args:
        propagator: Optional custom ContextPropagator to use for context injection.
                   If not provided, the global propagator will be used.

    Example:
        ```python
        from lilypad import configure, instrument_urllib3

        configure()
        instrument_urllib3()

        http = urllib3.PoolManager()
        response = http.request("GET", "https://api.example.com/endpoint")
        ```
    """
    if not _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.instrument(propagator=propagator)


def uninstrument_urllib3() -> None:
    """Remove urllib3 instrumentation.

    After calling this function, urllib3 requests will no longer automatically
    include trace context headers.

    Example:
        ```python
        from lilypad import uninstrument_urllib3

        uninstrument_urllib3()
        ```
    """
    if _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.uninstrument()


__all__ = [
    "instrument_urllib3",
    "uninstrument_urllib3",
]
