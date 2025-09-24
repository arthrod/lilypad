"""Custom error classes for Lilypad SDK."""

from __future__ import annotations

from typing import Any

from .._generated.core.api_error import ApiError


class LilypadException(Exception):
    """Base exception for all Lilypad SDK errors.

    This allows users to easily distinguish between Lilypad SDK errors
    and other exceptions in their code.
    """


class ConfigurationError(LilypadException):
    """Raised when SDK configuration is invalid or missing required settings."""


class NotFoundError(ApiError, LilypadException):
    """Error raised when a resource is not found (404)."""

    def __init__(
        self,
        body: Any | None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(status_code=404, headers=headers, body=body)


class SpanNotFoundError(LilypadException):
    """Raised when attempting to access a span that doesn't exist."""


class RemoteExecutionError(LilypadException):
    """Raised when remote execution of a function fails."""


class VersionResolutionError(LilypadException):
    """Raised when a version reference cannot be resolved."""


class ClosureComputationError(LilypadException):
    """Raised when the closure for a function cannot be computed properly."""

    qualified_name: str

    def __init__(self, qualified_name: str) -> None:
        """Initializes an instance of `ClosureComputationError`."""
        self.qualified_name = qualified_name


__all__ = [
    "ClosureComputationError",
    "ConfigurationError",
    "LilypadException",
    "NotFoundError",
    "RemoteExecutionError",
    "SpanNotFoundError",
    "VersionResolutionError",
]
