"""Type definitions for Lilypad SDK tracing and capabilities."""

from __future__ import annotations

from typing import Any, Awaitable, Generic, ParamSpec, Protocol, TypeVar

from .versioning.types import VersionId, VersionRef

P = ParamSpec("P")
R = TypeVar("R", covariant=True)
T = TypeVar("T")


class TraceResult(Generic[R]):
    """Per-call handle returned by .wrap()/..._wrap() methods.

    Provides access to the response and per-call operations for annotation,
    tagging, and assignment within a specific trace span context.
    """

    response: R

    def annotate(
        self,
        *,
        label: str | None = None,
        data: dict[str, Any] | None = None,
        reasoning: str | None = None,
    ) -> None:
        """Annotate the current trace span with additional metadata.

        Args:
            label: Optional label for the annotation.
            data: Optional structured data to attach.
            reasoning: Optional reasoning text explaining the annotation.
        """
        ...

    def tag(self, *tags: str) -> None:
        """Add tags to the current trace span.

        Args:
            *tags: Variable number of string tags to add.
        """
        ...

    def assign(self, *emails: str) -> None:
        """Assign the trace to specific users by email.

        Args:
            *emails: Variable number of email addresses to assign.
        """
        ...

    @property
    def span_id(self) -> str | None:
        """Get the current span ID if available."""
        ...

    @property
    def trace_id(self) -> str | None:
        """Get the current trace ID if available."""
        ...

    @property
    def function_uuid(self) -> str | None:
        """Get the function UUID if available."""
        ...


class Traced(Protocol[P, R]):
    """Protocol for callable objects with tracing capability.

    Provides the base interface for traced functions that can be called
    normally or with wrapped results for detailed span control.
    """

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        """Execute the traced function normally, returning the original result."""
        ...

    def wrap(
        self, *args: P.args, **kwargs: P.kwargs
    ) -> TraceResult[R] | Awaitable[TraceResult[R]]:
        """Wrap function execution with trace result.

        Returns TraceResult[R] for sync functions or Awaitable[TraceResult[R]] for async.
        """
        ...

    def annotate(
        self,
        *,
        label: str | None = ...,
        data: dict[str, Any] | None = ...,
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


class Versioned(Traced[P, R], Protocol[P, R]):
    """Protocol adding versioning capabilities to a traced callable.

    Extends Traced with version management, allowing execution of specific
    versions and version introspection.
    """

    def run_version(
        self, ref: VersionRef | str, *args: P.args, **kwargs: P.kwargs
    ) -> R:
        """Run a specific version of the function."""
        ...

    def run_version_wrap(
        self, ref: VersionRef | str, *args: P.args, **kwargs: P.kwargs
    ) -> TraceResult[R] | Awaitable[TraceResult[R]]:
        """Run a specific version with trace wrapping.

        Returns TraceResult[R] for sync functions or Awaitable[TraceResult[R]] for async.
        """
        ...

    def get_version(self) -> VersionId:
        """Get the current version identifier."""
        ...


class RemoteCapable(Traced[P, R], Protocol[P, R]):
    """Protocol adding remote execution capabilities to a traced callable.

    Extends Traced with remote execution support, allowing functions to be
    executed on remote targets with automatic result handling.
    """

    def execute_remote(
        self, target: str, *args: P.args, **kwargs: P.kwargs
    ) -> Awaitable[R]:
        """Execute the function remotely.

        Always returns an awaitable result, even for sync functions.
        """
        ...

    def execute_remote_wrap(
        self, target: str, *args: P.args, **kwargs: P.kwargs
    ) -> Awaitable[TraceResult[R]]:
        """Execute remotely with trace wrapping.

        Always returns an awaitable TraceResult.
        """
        ...


class TracedVersioned(Versioned[P, R], Protocol[P, R]):
    """Composition protocol for traced and versioned callables."""

    ...


class TracedRemote(RemoteCapable[P, R], Protocol[P, R]):
    """Composition protocol for traced and remote-capable callables."""

    ...


class TracedVersionedRemote(Versioned[P, R], RemoteCapable[P, R], Protocol[P, R]):
    """Composition protocol for traced, versioned, and remote-capable callables."""

    ...
