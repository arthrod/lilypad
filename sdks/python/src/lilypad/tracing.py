"""Tracing decorator implementation for Lilypad SDK."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Generic, Literal, TypeVar, overload

from lilypad._internal.utils import get_qualified_name

from .protocols import AsyncFunction, SyncFunction, fn_is_async
from .types import Jsonable, P, R

FunctionT = TypeVar("FunctionT", bound="SyncFunction | AsyncFunction", covariant=True)


@dataclass(kw_only=True, frozen=True)
class _BaseTraceResult(Generic[R]):
    """Base class for trace results with shared functionality."""

    response: R
    span_id: str | None = None
    trace_id: str | None = None
    function_uuid: str | None = None


class TraceResult(_BaseTraceResult[R]):
    """Per-call handle returned by sync `.wrapped()` methods.

    Provides access to the response and per-call operations for annotation,
    tagging, and assignment within a specific trace span context.
    """

    def annotate(
        self,
        *,
        label: Literal["pass", "fail"],
        reasoning: str | None = None,
        metadata: dict[str, Jsonable] | None = None,
    ) -> None:
        """Annotates the current trace span."""
        raise NotImplementedError("TraceResult.annotate not yet implemented")

    def tag(self, *tags: str) -> None:
        """Adds given tags to the current trace span."""
        raise NotImplementedError("TraceResult.tag not yet implemented")

    def assign(self, *emails: str) -> None:
        """Assigns the trace to users with the given emails."""
        raise NotImplementedError("TraceResult.assign not yet implemented")


class AsyncTraceResult(_BaseTraceResult[R]):
    """Per-call handle returned by async `.wrapped()` methods.

    Provides access to the response and per-call operations for annotation,
    tagging, and assignment within a specific trace span context.
    """

    async def annotate(
        self,
        *,
        label: str | None = None,
        data: dict[str, Jsonable] | None = None,
        reasoning: str | None = None,
    ) -> None:
        """Annotates the current trace span."""
        raise NotImplementedError("AsyncTraceResult.annotate not yet implemented")

    async def tag(self, *tags: str) -> None:
        """Adds given tags to the current trace span."""
        raise NotImplementedError("AsyncTraceResult.tag not yet implemented")

    async def assign(self, *emails: str) -> None:
        """Assigns the trace to users with the given emails."""
        raise NotImplementedError("AsyncTraceResult.assign not yet implemented")


@dataclass(kw_only=True)
class _BaseTracedFunction(Generic[P, R, FunctionT], ABC):
    """Abstract base class for traced function wrappers."""

    fn: FunctionT
    """The function being traced."""

    tags: tuple[str, ...]
    """Tags to be associated with the trace span."""

    _qualified_name: str = field(init=False)
    """Fully qualified name of the wrapped function."""

    _module_name: str = field(init=False)
    """Module name of the wrapped function."""

    def __post_init__(self) -> None:
        """Initialize additional attributes after dataclass init."""
        self._qualified_name = get_qualified_name(self.fn)
        self._module_name = getattr(self.fn, "__module__", "")


@dataclass(kw_only=True)
class BaseSyncTracedFunction(_BaseTracedFunction[P, R, SyncFunction[P, R]]):
    """Abstract base class for synchronous traced function wrappers."""

    _is_async: bool = field(default=False, init=False)
    """Whether the wrapped function is asynchronous."""

    @abstractmethod
    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Returns the response of the traced function."""
        ...

    @abstractmethod
    def wrapped(self, *args: P.args, **kwargs: P.kwargs) -> TraceResult[R]:
        """Returns a wrapper around the traced function's result for trace utilities."""
        ...


@dataclass(kw_only=True)
class TracedFunction(BaseSyncTracedFunction[P, R]):
    """Wrapper for synchronous functions with tracing capabilities.

    Provides both direct call and wrapped call methods for traced execution
    of synchronous functions.
    """

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Returns the response of the traced function."""
        raise NotImplementedError("TracedFunction.__call__ not yet implemented")

    def wrapped(self, *args: P.args, **kwargs: P.kwargs) -> TraceResult[R]:
        """Returns a wrapper around the traced function's result for trace utilities."""
        raise NotImplementedError("TracedFunction.wrapped not yet implemented")


@dataclass(kw_only=True)
class BaseAsyncTracedFunction(_BaseTracedFunction[P, R, AsyncFunction[P, R]]):
    """Abstract base class for asynchronous traced function wrappers."""

    _is_async: bool = field(default=True, init=False)
    """Whether the wrapped function is asynchronous."""

    @abstractmethod
    async def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Returns the response of the traced function."""
        ...

    @abstractmethod
    async def wrapped(self, *args: P.args, **kwargs: P.kwargs) -> AsyncTraceResult[R]:
        """Returns a wrapper around the traced function's result for trace utilities."""
        ...


@dataclass(kw_only=True)
class AsyncTracedFunction(BaseAsyncTracedFunction[P, R]):
    """Wrapper for asynchronous functions with tracing capabilities.

    Provides both direct call and wrapped call methods for traced execution
    of asynchronous functions.
    """

    async def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Returns the response of the traced function."""
        raise NotImplementedError("AsyncTracedFunction.__call__ not yet implemented")

    async def wrapped(self, *args: P.args, **kwargs: P.kwargs) -> AsyncTraceResult[R]:
        """Returns a wrapper around the traced function's result for trace utilities."""
        raise NotImplementedError("AsyncTracedFunction.wrapped not yet implemented")


@dataclass(kw_only=True)
class TraceDecorator:
    """Decorator implementation for adding tracing capabilities to functions."""

    tags: tuple[str, ...] = ()
    """Tags to be associated with traced function calls."""

    @overload
    def __call__(
        self,
        fn: SyncFunction[P, R],
    ) -> TracedFunction[P, R]:
        """Overload for applying decorator to an async function."""
        ...

    @overload
    def __call__(  # pyright: ignore[reportOverlappingOverload]
        self,
        fn: AsyncFunction[P, R],
    ) -> AsyncTracedFunction[P, R]:
        """Overload for applying decorator to an async function."""
        ...

    def __call__(
        self,
        fn: SyncFunction[P, R] | AsyncFunction[P, R],
    ) -> TracedFunction[P, R] | AsyncTracedFunction[P, R]:
        """Applies the decorator to the given function."""
        if fn_is_async(fn):
            return AsyncTracedFunction(fn=fn, tags=self.tags)
        else:
            return TracedFunction(fn=fn, tags=self.tags)


@overload
def trace(__fn: None = None, *, tags: list[str] | None = None) -> TraceDecorator:
    """Overload for providing kwargs before decorating (e.g. tags)."""
    ...


@overload
def trace(__fn: SyncFunction[P, R], *, tags: None = None) -> TracedFunction[P, R]:
    """Overload for directly (no argument) decorating a synchronous function"""
    ...


@overload
def trace(__fn: AsyncFunction[P, R], *, tags: None = None) -> AsyncTracedFunction[P, R]:  # pyright: ignore[reportOverlappingOverload]
    """Overload for directly (no argument) decorating an asynchronous function"""
    ...


def trace(
    __fn: SyncFunction[P, R] | AsyncFunction[P, R] | None = None,
    *,
    tags: list[str] | None = None,
) -> TraceDecorator | TracedFunction[P, R] | AsyncTracedFunction[P, R]:
    """Decorator for adding tracing capabilities to functions.

    Creates a wrapper that enables distributed tracing, performance monitoring,
    and execution tracking for decorated functions.

    Args:
        __fn: The function to decorate.
        tags: Optional list of string tags to associate with traced executions.

    Returns:
        A decorator that wraps functions with tracing capabilities.

    Example:
        ```python
        @trace()
        def process_data(data: dict) -> dict:
            return {"processed": data}
        ```

    Example:
        ```python
        @trace(tags=["production", "critical"])
        async def fetch_user(user_id: int) -> User:
            return await get_user(user_id)
        ```
    """
    normalized_tags = tuple(sorted(set(tags or [])))
    if __fn:
        if fn_is_async(__fn):
            return AsyncTracedFunction(fn=__fn, tags=normalized_tags)
        else:
            return TracedFunction(fn=__fn, tags=normalized_tags)
    else:
        return TraceDecorator(tags=normalized_tags)
