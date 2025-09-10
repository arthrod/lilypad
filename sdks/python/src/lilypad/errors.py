"""Public exception classes for Lilypad SDK."""

from __future__ import annotations

from typing import Any

from ._generated.core.api_error import ApiError


class LilypadException(Exception):
    """Base exception for all Lilypad SDK errors.

    This allows users to easily distinguish between Lilypad SDK errors
    and other exceptions in their code.
    """

    pass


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

    pass


class RemoteExecutionError(LilypadException):
    """Raised when remote execution of a function fails."""

    pass


class VersionResolutionError(LilypadException):
    """Raised when a version reference cannot be resolved."""

    pass


class ConfigurationError(LilypadException):
    """Raised when SDK configuration is invalid or missing required settings."""

    pass


__all__ = [
    "ConfigurationError",
    "LilypadException",
    "NotFoundError",
    "RemoteExecutionError",
    "SpanNotFoundError",
    "VersionResolutionError",
]
