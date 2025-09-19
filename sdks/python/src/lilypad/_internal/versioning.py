"""Versioning implementation for Lilypad SDK."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NewType, overload, Any

from .closure import Closure
from .protocols import AsyncFunction, SyncFunction, fn_is_async
from .tracing import (
    BaseAsyncTracedFunction,
    BaseSyncTracedFunction,
    _BaseTracedFunction,
)
from .types import P, R

if TYPE_CHECKING:
    from .tracing import AsyncTracedResult, TracedResult


VersionId = NewType("VersionId", str)
"""Unique identifier for a specific version."""

VersionRef = NewType("VersionRef", str)
"""Reference to a version (can be tag, hash, or semantic version)."""


# NOTE: the `.get_version` methods will need to do some type-hint magic to get the
# correct type-hints for the desired version (i.e. the input args and return type) since
# those are not necessarily the same as the current version. This is what we did in v0,
# so we'll just need to replicate that functionality here when we get there.


class _BaseVersionedFunction(_BaseTracedFunction[P, R, Any]):
    """Base class for versioned functions."""

    closure: Closure = field(init=False)

    def __post_init__(self) -> None:
        super().__post_init__()
        self.closure = Closure.from_fn(self.fn)


@dataclass(kw_only=True)
class VersionedFunction(_BaseVersionedFunction[P, R], BaseSyncTracedFunction[P, R]):
    """Wrapper for synchronous functions with versioning capabilities."""

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Returns the result of the versioned function.

        A new version will be created if none yet exists for the specific version of
        this function that's being run.
        """
        raise NotImplementedError("VersionedFunction.__call__ not yet implemented")

    def wrapped(self, *args: P.args, **kwargs: P.kwargs) -> TracedResult[R]:
        """Return a wrapper around the executed function's result for trace utilities.

        Args:
            *args: Positional arguments for the wrapped function.
            **kwargs: Keyword arguments including 'version' for version reference.

        Returns:
            A TraceResult containing the function result and trace context.
        """
        raise NotImplementedError("VersionedFunction.wrapped not yet implemented")

    def get_version(self, version: VersionId) -> VersionedFunction:
        """Returns the specific version of this function requested."""
        raise NotImplementedError("VersionedFunction.get_version not yet implemented")


@dataclass(kw_only=True)
class AsyncVersionedFunction(
    _BaseVersionedFunction[P, R], BaseAsyncTracedFunction[P, R]
):
    """Wrapper for asynchronous functions with versioning capabilities."""

    async def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Returns the result of the traced function."""
        raise NotImplementedError("AsyncVersionedFunction.__call__ not yet implemented")

    async def wrapped(self, *args: P.args, **kwargs: P.kwargs) -> AsyncTracedResult[R]:
        """Returns a wrapper around the traced function's result for trace utilities."""
        raise NotImplementedError("AsyncVersionedFunction.wrapped not yet implemented")

    async def get_version(self, version: VersionId) -> VersionedFunction:
        """Returns the specific version of this function using an `AsyncLilypad` client."""
        raise NotImplementedError(
            "AsyncVersionedFunction.get_version not yet implemented"
        )


@dataclass(kw_only=True)
class VersionDecorator:
    """Decorator implementation for adding versioning capabilities to functions."""

    tags: tuple[str, ...] = ()
    """Tags to be associated with versioned function calls."""

    @overload
    def __call__(
        self,
        fn: SyncFunction[P, R],
    ) -> VersionedFunction[P, R]:
        """Overload for applying decorator to an async function."""
        ...

    @overload
    def __call__(  # pyright: ignore[reportOverlappingOverload]
        self,
        fn: AsyncFunction[P, R],
    ) -> AsyncVersionedFunction[P, R]:
        """Overload for applying decorator to an async function."""
        ...

    def __call__(
        self,
        fn: SyncFunction[P, R] | AsyncFunction[P, R],
    ) -> VersionedFunction[P, R] | AsyncVersionedFunction[P, R]:
        """Applies the decorator to the given function."""
        if fn_is_async(fn):
            return AsyncVersionedFunction(fn=fn, tags=self.tags)
        else:
            return VersionedFunction(fn=fn, tags=self.tags)


@overload
def version(__fn: None = None, *, tags: list[str] | None = None) -> VersionDecorator:
    """Overload for providing kwargs before decorating (e.g. tags)."""
    ...


@overload
def version(__fn: SyncFunction[P, R], *, tags: None = None) -> VersionedFunction[P, R]:
    """Overload for directly (no argument) decorating a synchronous function"""
    ...


@overload
def version(  # pyright: ignore[reportOverlappingOverload]
    __fn: AsyncFunction[P, R], *, tags: None = None
) -> AsyncVersionedFunction[P, R]:
    """Overload for directly (no argument) decorating an asynchronous function"""
    ...


def version(
    __fn: SyncFunction[P, R] | AsyncFunction[P, R] | None = None,
    *,
    tags: list[str] | None = None,
) -> VersionDecorator | VersionedFunction[P, R] | AsyncVersionedFunction[P, R]:
    """Add versioning capability to a callable function.

    Enables version management for functions, allowing execution of specific
    versions and version introspection. Can be composed with @trace and @remote.

    Args:
        __fn: The function to version (when used without parentheses).
        tag: Optional version tag for this function.

    Returns:
        A versioned callable or a decorator function.

    Examples:
        ```python
        @version()
        def compute(x: int) -> int:
            return x * 2
        ```

        ```python
        @version(tag="v1.0")
        async def process() -> str:
            return "processed"
        ```
    """
    normalized_tags = tuple(sorted(set(tags or [])))
    if __fn:
        if fn_is_async(__fn):
            return AsyncVersionedFunction(fn=__fn, tags=normalized_tags)
        else:
            return VersionedFunction(fn=__fn, tags=normalized_tags)
    else:
        return VersionDecorator(tags=normalized_tags)
