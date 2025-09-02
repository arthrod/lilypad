"""Tracing decorator implementation for Lilypad SDK."""

from __future__ import annotations

import inspect
from abc import ABC
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import (
    Generic,
    ParamSpec,
    TypeVar,
    Union,
    overload,
    Protocol,
    Callable,
    Generator,
)
from typing_extensions import TypeIs

from lilypad._internal.utils import get_qualified_name
from lilypad.spans import Span

P = ParamSpec("P")
R = TypeVar("R", covariant=True)

# Type for annotation data - supports JSON-serializable values
JSONValue = Union[
    str, int, float, bool, None, dict[str, "JSONValue"], list["JSONValue"]
]
AnnotationData = dict[str, JSONValue]


@dataclass
class _TraceConfig:
    """Configuration for trace decorator."""

    tags: tuple[str, ...] = ()


class AsyncTraceResult(Generic[R]):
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


def _fn_is_async(
    fn: SyncFunction[P, R] | AsyncFunction[P, R],
) -> TypeIs[AsyncFunction[P, R]]:
    """[MISSING DOCSTRING]"""
    return inspect.iscoroutinefunction(fn)


@dataclass(kw_only=True)
class TraceDecorator:
    """[MISSING DOCSTRING]"""

    config: _TraceConfig = field(default_factory=_TraceConfig)

    @overload
    def __call__(  # pyright: ignore[reportOverlappingOverload]
        self,
        fn: AsyncFunction[P, R],
    ) -> AsyncTracedFunction[P, R]:
        """[MISSING DOCSTRING]"""
        ...

    @overload
    def __call__(
        self,
        fn: SyncFunction[P, R],
    ) -> TracedFunction[P, R]:
        """[MISSING DOCSTRING]"""
        ...

    def __call__(
        self,
        fn: SyncFunction[P, R] | AsyncFunction[P, R],
    ) -> TracedFunction[P, R] | AsyncTracedFunction[P, R]:
        """[MISSING DOCSTRING]"""
        if _fn_is_async(fn):
            return AsyncTracedFunction(fn=fn, config=self.config)
        else:
            return TracedFunction(fn=fn, config=self.config)


class SyncFunction(Protocol[P, R]):
    """[MISSING DOCSTRING]"""

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """[MISSING DOCSTRING]"""
        ...


class AsyncFunction(Protocol[P, R]):
    """[MISSING DOCSTRING]"""

    async def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """[MISSING DOCSTRING]"""
        ...


FuncType = TypeVar("FuncType", SyncFunction, AsyncFunction)


@dataclass(kw_only=True)
class TracedFunctionBase(ABC):
    config: _TraceConfig
    _is_async: bool
    _qualified_name: str = field(init=False)
    _module_name: str = field(init=False)

    def _prepare_attribute(self, func: Callable) -> None:
        self._module_name = getattr(func, "__module__", "")
        self._qualified_name = get_qualified_name(func)

    @staticmethod
    def _get_trace_id(span: Span) -> str | None:
        if otel_span := span.otel_span:
            return format(
                otel_span.get_span_context().trace_id,
                "032x",
            )
        return None

    @contextmanager
    def _span(self) -> Generator[Span, None, None]:
        with Span(self._qualified_name) as span:
            attributes = {
                "lilypad.type": "trace",
                "lilypad.fn.qualname": self._qualified_name,
                "lilypad.fn.module": self._module_name,
                "lilypad.fn.is_async": self._is_async,
            }
            if self.config.tags:
                attributes["lilypad.trace.tags"] = self.config.tags
            span.set(**attributes)
            yield span


@dataclass(kw_only=True)
class TracedFunction(Generic[P, R], TracedFunctionBase):
    """[MISSING DOCSTRING]"""

    fn: SyncFunction[P, R]
    _is_async: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        self._prepare_attribute(self.fn)

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """[MISSING DOCSTRING]"""
        with self._span():
            return self.fn(*args, **kwargs)

    def wrap(self, *args: P.args, **kwargs: P.kwargs) -> TraceResult[R]:
        with self._span() as span:
            return TraceResult(
                response=self(*args, **kwargs),
                span_id=span.span_id,
                trace_id=self._get_trace_id(span),
            )


@dataclass(kw_only=True)
class AsyncTracedFunction(Generic[P, R], TracedFunctionBase):
    """[MISSING DOCSTRING]"""

    fn: AsyncFunction[P, R]
    _is_async: bool = field(default=True, init=False)

    def __post_init__(self) -> None:
        self._prepare_attribute(self.fn)

    async def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """[MISSING DOCSTRING]"""
        with self._span():
            return await self.fn(*args, **kwargs)

    async def wrap(self, *args: P.args, **kwargs: P.kwargs) -> AsyncTraceResult[R]:
        """[MISSING DOCSTRING]"""
        with self._span() as span:
            return AsyncTraceResult(
                response=await self(*args, **kwargs),
                span_id=span.span_id,
                trace_id=self._get_trace_id(span),
            )


@overload
def trace(__fn: None = None, *, tags: list[str] | None = None) -> TraceDecorator:
    """[MISSING DOCSTRING]"""
    ...


@overload
def trace(__fn: SyncFunction[P, R], *, tags: None = None) -> TracedFunction[P, R]:
    """[MISSING DOCSTRING]"""
    ...


@overload
def trace(__fn: AsyncFunction[P, R], *, tags: None = None) -> AsyncTracedFunction[P, R]:  # pyright: ignore[reportOverlappingOverload]
    """[MISSING DOCSTRING]"""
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
    normalized_tags = tuple(sorted(set(tags or [])))
    config = _TraceConfig(tags=normalized_tags)
    if __fn:
        if _fn_is_async(__fn):
            return AsyncTracedFunction(
                fn=__fn,
                config=config,
            )
        else:
            return TracedFunction(
                fn=__fn,
                config=config,
            )
    else:
        return TraceDecorator(config=config)
