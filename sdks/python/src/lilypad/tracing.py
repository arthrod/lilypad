"""Tracing decorator implementation for Lilypad SDK."""

from __future__ import annotations

import functools
import inspect
from dataclasses import dataclass
from typing import (
    Awaitable,
    Callable,
    Generic,
    ParamSpec,
    TypeVar,
    Union,
    overload,
    Protocol,
    cast,
)


P = ParamSpec("P")
R = TypeVar("R")
R_co = TypeVar("R_co", covariant=True)

# Type for annotation data - supports JSON-serializable values
JSONValue = Union[
    str, int, float, bool, None, dict[str, "JSONValue"], list["JSONValue"]
]
AnnotationData = dict[str, JSONValue]


def _is_async(fn: Callable) -> bool:
    """Check if a function is async.

    Args:
        fn: The function to check.

    Returns:
        True if the function is async, False otherwise.
    """
    return inspect.iscoroutinefunction(fn)


@dataclass
class _TraceConfig:
    """Configuration for trace decorator."""

    tags: tuple[str, ...] = ()


class TraceResult(Generic[R]):
    """Per-call handle returned by .wrap() methods.

    Provides access to the response and per-call operations for annotation,
    tagging, and assignment within a specific trace span context.
    """

    def __init__(
        self, response: R, span_id: str | None = None, trace_id: str | None = None
    ) -> None:
        """Initialize a trace result with the wrapped response.

        Args:
            response: The actual function response.
            span_id: Optional span ID from the trace.
            trace_id: Optional trace ID from the trace.
        """
        self.response = response
        self._span_id = span_id
        self._trace_id = trace_id
        self._function_uuid: str | None = None

    def annotate(
        self,
        *,
        label: str | None = None,
        data: AnnotationData | None = None,
        reasoning: str | None = None,
    ) -> None:
        """Annotate the current trace span with additional metadata.

        Args:
            label: Optional label for the annotation.
            data: Optional structured data to attach.
            reasoning: Optional reasoning text explaining the annotation.
        """
        raise NotImplementedError("TraceResult.annotate not yet implemented")

    def tag(self, *tags: str) -> None:
        """Add tags to the current trace span.

        Args:
            *tags: Variable number of string tags to add.
        """
        raise NotImplementedError("TraceResult.tag not yet implemented")

    def assign(self, *emails: str) -> None:
        """Assign the trace to specific users by email.

        Args:
            *emails: Variable number of email addresses to assign.
        """
        raise NotImplementedError("TraceResult.assign not yet implemented")

    @property
    def span_id(self) -> str | None:
        """Get the current span ID if available.

        Returns:
            The span ID or None if not available.
        """
        return self._span_id

    @property
    def trace_id(self) -> str | None:
        """Get the current trace ID if available.

        Returns:
            The trace ID or None if not available.
        """
        return self._trace_id

    @property
    def function_uuid(self) -> str | None:
        """Get the function UUID if available.

        Returns:
            The function UUID or None if not available.
        """
        return self._function_uuid


class Traced(Protocol[P, R]):
    """Protocol for callable objects with tracing capability.

    Provides the base interface for traced functions that can be called
    normally or with wrapped results for detailed span control.
    """

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Execute the traced function normally, returning the original result."""
        ...

    @overload
    def wrap(self: Traced[P, R], *args: P.args, **kwargs: P.kwargs) -> TraceResult[R]:
        """Wrap synchronous function execution with trace result."""
        ...

    @overload
    def wrap(
        self: Traced[P, Awaitable[R]], *args: P.args, **kwargs: P.kwargs
    ) -> Awaitable[TraceResult[R]]:
        """Wrap asynchronous function execution with trace result."""
        ...

    def wrap(
        self, *args: P.args, **kwargs: P.kwargs
    ) -> TraceResult[R] | Awaitable[TraceResult[R]]:
        """Wrap function execution with trace result."""
        ...

    def annotate(
        self,
        *,
        label: str | None = ...,
        data: AnnotationData | None = ...,
        reasoning: str | None = ...,
    ) -> None:
        """Global annotation helper (no-op by default, prefer per-call via wrap)."""
        ...

    def tag(self, *tags: str) -> None:
        """Global tagging helper (no-op by default, prefer per-call via wrap)."""
        ...

    def assign(self, *emails: str) -> None:
        """Global assignment helper (no-op by default, prefer per-call via wrap)."""
        ...


class WrappedAsyncFunction(Protocol[P, R_co]):
    """Protocol for wrapped async functions."""

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> Awaitable[R_co]: ...


class WrappedSyncFunction(Protocol[P, R_co]):
    """Protocol for wrapped sync functions."""

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R_co: ...


class TraceWrapper(Generic[P, R]):
    """Callable wrapper returned by @trace decorator."""

    def __init__(self, fn: Callable[P, R], config: _TraceConfig) -> None:
        """Initialize the trace wrapper.

        Args:
            fn: The function to wrap.
            config: Trace configuration.
        """
        self._fn = fn
        self._config = config
        self._is_async = _is_async(fn)

        functools.update_wrapper(self, fn)

    def _execute_sync(
        self, *args: P.args, **kwargs: P.kwargs
    ) -> tuple[R, str | None, str | None]:
        """Execute synchronous function with span context.

        Args:
            *args: Positional arguments for the wrapped function.
            **kwargs: Keyword arguments for the wrapped function.

        Returns:
            Tuple of (result, span_id, trace_id).

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError("_TraceWrapper._execute_sync not yet implemented")

    async def _execute_async(
        self, *args: P.args, **kwargs: P.kwargs
    ) -> tuple[R, str | None, str | None]:
        """Execute asynchronous function with span context.

        Args:
            *args: Positional arguments for the wrapped function.
            **kwargs: Keyword arguments for the wrapped function.

        Returns:
            Tuple of (result, span_id, trace_id).

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError("_TraceWrapper._execute_async not yet implemented")

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Execute the traced function normally.

        Args:
            *args: Positional arguments for the wrapped function.
            **kwargs: Keyword arguments for the wrapped function.

        Returns:
            The original function's return value.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError("_TraceWrapper.__call__ not yet implemented")

    @overload
    def wrap(
        self: TraceWrapper[P, R], *args: P.args, **kwargs: P.kwargs
    ) -> TraceResult[R]:
        """Execute synchronous function with trace wrapping.

        Args:
            *args: Positional arguments for the wrapped function.
            **kwargs: Keyword arguments for the wrapped function.

        Returns:
            TraceResult containing the response and trace operations.
        """
        ...

    @overload
    def wrap(
        self: TraceWrapper[P, Awaitable[R]], *args: P.args, **kwargs: P.kwargs
    ) -> Awaitable[TraceResult[R]]:
        """Execute asynchronous function with trace wrapping.

        Args:
            *args: Positional arguments for the wrapped function.
            **kwargs: Keyword arguments for the wrapped function.

        Returns:
            Awaitable[TraceResult] containing the response and trace operations.
        """
        ...

    def wrap(
        self, *args: P.args, **kwargs: P.kwargs
    ) -> TraceResult[R] | Awaitable[TraceResult[R]]:
        """Execute with trace wrapping.

        Args:
            *args: Positional arguments for the wrapped function.
            **kwargs: Keyword arguments for the wrapped function.

        Returns:
            TraceResult containing the response and trace operations for sync functions,
            or Awaitable[TraceResult] for async functions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError("_TraceWrapper.wrap not yet implemented")

    def annotate(
        self,
        *,
        label: str | None = None,
        data: AnnotationData | None = None,
        reasoning: str | None = None,
    ) -> None:
        """Global annotation helper.

        Args:
            label: Optional label for the annotation.
            data: Optional structured data to attach.
            reasoning: Optional reasoning text explaining the annotation.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError("_TraceWrapper.annotate not yet implemented")

    def tag(self, *tags: str) -> None:
        """Global tagging helper.

        Args:
            *tags: Variable number of string tags to add.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError("_TraceWrapper.tag not yet implemented")

    def assign(self, *emails: str) -> None:
        """Global assignment helper.

        Args:
            *emails: Variable number of email addresses to assign.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError("_TraceWrapper.assign not yet implemented")


class TraceDecorator(Protocol[P, R]):
    """Protocol for trace decorator with proper overloading."""

    @overload
    def __call__(self, func: Callable[P, R]) -> WrappedSyncFunction[P, R]: ...
    @overload
    def __call__(
        self, func: Callable[P, Awaitable[R]]
    ) -> WrappedAsyncFunction[P, R]: ...
    def __call__(
        self, func: Callable[P, R] | Callable[P, Awaitable[R]]
    ) -> WrappedSyncFunction[P, R] | WrappedAsyncFunction[P, R]: ...


def _trace(
    *, tags: list[str] | None = None
) -> Callable[
    [Callable[P, R] | Callable[P, Awaitable[R]]],
    WrappedSyncFunction[P, R] | WrappedAsyncFunction[P, R],
]:
    """Decorator for adding tracing capabilities to functions.

    Creates a wrapper that enables distributed tracing, performance monitoring,
    and execution tracking for decorated functions.

    Args:
        tags: Optional list of string tags to associate with traced executions.

    Returns:
        A decorator that wraps functions with tracing capabilities.

    Examples:
        >>> @trace()
        ... def process_data(data: dict) -> dict:
        ...     return {"processed": data}

        >>> @trace(tags=["production", "critical"])
        ... async def fetch_user(user_id: int) -> User:
        ...     return await get_user(user_id)

    Raises:
        NotImplementedError: This function is not yet implemented.
    """

    def inner(
        func: Callable[P, R] | Callable[P, Awaitable[R]],
    ) -> WrappedSyncFunction[P, R] | WrappedAsyncFunction[P, R]:
        """Inner decorator that creates the trace wrapper.

        Args:
            func: The function to wrap with tracing capabilities.

        Returns:
            A TraceWrapper instance that adds tracing to the function.

        Raises:
            NotImplementedError: This decorator is not yet implemented.
        """
        raise NotImplementedError("trace not yet implemented")

    return cast(
        Callable[
            [Callable[P, R] | Callable[P, Awaitable[R]]],
            WrappedSyncFunction[P, R] | WrappedAsyncFunction[P, R],
        ],
        inner,
    )


trace = cast(TraceDecorator, _trace)
