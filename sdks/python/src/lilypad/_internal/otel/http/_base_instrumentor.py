"""Shared base class for HTTP context propagation instrumentors."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, ParamSpec, TypeVar

import wrapt
from opentelemetry.instrumentation.instrumentor import BaseInstrumentor
from opentelemetry.instrumentation.utils import unwrap

from ..propagation import ContextPropagator, inject_context

P = ParamSpec("P")
R = TypeVar("R")


@dataclass(frozen=True)
class ContextInjectionSpec:
    """Specification for wrapping a method with context injection.

    This dataclass describes a single method that should be instrumented with
    OpenTelemetry context propagation. It captures all the information needed
    to wrap the method and handle errors appropriately.
    """

    target_cls: type[Any]
    """The class containing the method to wrap."""

    method_name: str
    """The name of the method to wrap."""

    is_async: bool
    """Whether the method is async (True) or sync (False)."""

    error_log_level: int
    """The logging level to use when context injection fails (e.g., logging.WARNING)."""

    error_log_message_template: str
    """Template for error log message. Should contain '{exception_type}' and '{exception}' placeholders."""


class HttpContextInstrumentor(BaseInstrumentor, ABC):
    """Abstract base class for HTTP client instrumentors that inject trace context.

    This base class centralizes the common wrapping logic used across all HTTP
    client instrumentors (aiohttp, httpx, requests, urllib3). Subclasses need only
    declare which methods to wrap and provide logging configuration.
    """

    def __init__(self) -> None:
        """Initialize the instrumentor."""
        super().__init__()
        self._propagator: ContextPropagator | None = None

    @property
    @abstractmethod
    def wrap_specs(self) -> tuple[ContextInjectionSpec, ...]:
        """Return specifications for all methods to instrument."""
        raise NotImplementedError

    @property
    @abstractmethod
    def logger(self) -> logging.Logger:
        """Return the module-specific logger."""
        raise NotImplementedError

    @property
    @abstractmethod
    def instrumented_log_message(self) -> str:
        """Return the log message to display after successful instrumentation."""
        raise NotImplementedError

    @property
    @abstractmethod
    def uninstrumented_log_message(self) -> str:
        """Return the log message to display after successful uninstrumentation."""
        raise NotImplementedError

    def configure(self, *, propagator: ContextPropagator | None = None) -> None:
        """Configure the instrumentor with optional settings.

        Args:
            propagator: Optional custom ContextPropagator to use for context injection.
                       If not provided, the global propagator will be used.
        """
        self._propagator = propagator

    def _instrument(
        self, *, propagator: ContextPropagator | None = None, **kwargs: Any
    ) -> None:
        """Wrap HTTP client methods to inject trace context."""
        self.configure(propagator=propagator)

        for spec in self.wrap_specs:
            if spec.is_async:
                wrapper = self._create_async_wrapper(spec)
            else:
                wrapper = self._create_sync_wrapper(spec)

            wrapt.wrap_function_wrapper(
                spec.target_cls,
                spec.method_name,
                wrapper,
            )

        self.logger.debug(self.instrumented_log_message)

    def _uninstrument(self, **kwargs: Any) -> None:
        """Remove HTTP client instrumentation."""
        for spec in self.wrap_specs:
            unwrap(spec.target_cls, spec.method_name)

        self.logger.debug(self.uninstrumented_log_message)

    def _create_sync_wrapper(
        self, spec: ContextInjectionSpec
    ) -> Callable[[Callable[P, R], Any, tuple[Any, ...], dict[str, Any]], R]:
        """Create a synchronous wrapper that injects context into headers."""

        def wrapper(
            wrapped: Callable[P, R],
            instance: Any,
            args: tuple[Any, ...],
            kwargs: dict[str, Any],
        ) -> R:
            self._normalize_and_inject_headers(kwargs, spec)
            return wrapped(*args, **kwargs)

        return wrapper

    def _create_async_wrapper(
        self, spec: ContextInjectionSpec
    ) -> Callable[
        [Callable[P, Awaitable[R]], Any, tuple[Any, ...], dict[str, Any]], Awaitable[R]
    ]:
        """Create an asynchronous wrapper that injects context into headers."""

        async def wrapper(
            wrapped: Callable[P, Awaitable[R]],
            instance: Any,
            args: tuple[Any, ...],
            kwargs: dict[str, Any],
        ) -> R:
            self._normalize_and_inject_headers(kwargs, spec)
            return await wrapped(*args, **kwargs)

        return wrapper

    def _normalize_and_inject_headers(
        self, kwargs: dict[str, Any], spec: ContextInjectionSpec
    ) -> None:
        """Normalize headers dict and inject trace context, logging errors appropriately."""
        headers = kwargs.get("headers")
        if headers is None:
            headers = {}
            kwargs["headers"] = headers
        elif not isinstance(headers, dict):
            headers = dict(headers)
            kwargs["headers"] = headers

        try:
            if self._propagator is not None:
                self._propagator.inject_context(headers)
            else:
                inject_context(headers)
        except Exception as exception:
            self.logger.log(
                spec.error_log_level,
                spec.error_log_message_template.format(
                    exception_type=type(exception).__name__,
                    exception=exception,
                ),
            )
