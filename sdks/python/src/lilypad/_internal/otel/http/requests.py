"""Requests instrumentation for context propagation."""

from __future__ import annotations

import logging

import requests

from ._base_instrumentor import ContextInjectionSpec, HttpContextInstrumentor
from ..propagation import ContextPropagator

logger = logging.getLogger(__name__)


class RequestsInstrumentor(HttpContextInstrumentor):
    """Instrumentor for requests library to inject trace context into outbound requests."""

    def instrumentation_dependencies(self) -> list[str]:
        """Return list of packages this instrumentor depends on."""
        return ["requests"]

    @property
    def wrap_specs(self) -> tuple[ContextInjectionSpec, ...]:
        """Return specifications for all methods to instrument."""
        return (
            ContextInjectionSpec(
                target_cls=requests.Session,
                method_name="request",
                is_async=False,
                error_log_level=logging.WARNING,
                error_log_message_template="Failed to inject context into requests request: {exception_type}: {exception}",
            ),
        )

    @property
    def logger(self) -> logging.Logger:
        """Return the module-specific logger."""
        return logger

    @property
    def instrumented_log_message(self) -> str:
        """Return the log message to display after successful instrumentation."""
        return "Successfully instrumented requests"

    @property
    def uninstrumented_log_message(self) -> str:
        """Return the log message to display after successful uninstrumentation."""
        return "Successfully uninstrumented requests"


_instrumentor = RequestsInstrumentor()


def instrument_requests(*, propagator: ContextPropagator | None = None) -> None:
    """Instrument requests to propagate trace context in outbound HTTP requests.

    After calling this function, all requests made through requests.Session
    will automatically include trace context headers.

    This function is idempotent - calling it multiple times is safe.

    Args:
        propagator: Optional custom ContextPropagator to use for context injection.
                   If not provided, the global propagator will be used.

    Example:
        ```python
        from lilypad import configure, instrument_requests

        configure()
        instrument_requests()

        session = requests.Session()
        response = session.get("https://api.example.com/endpoint")
        ```
    """
    if not _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.instrument(propagator=propagator)


def uninstrument_requests() -> None:
    """Remove requests instrumentation.

    After calling this function, requests will no longer automatically
    include trace context headers.

    Example:
        ```python
        from lilypad import uninstrument_requests

        uninstrument_requests()
        ```
    """
    if _instrumentor.is_instrumented_by_opentelemetry:
        _instrumentor.uninstrument()


__all__ = [
    "instrument_requests",
    "uninstrument_requests",
]
