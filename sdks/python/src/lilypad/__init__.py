"""Lilypad SDK - The official Python library for the Lilypad API."""

from contextlib import suppress

from ._internal.client import AsyncLilypad, Lilypad
from ._internal.configuration import CryptoIdGenerator, configure
from ._internal.errors import (
    ClosureComputationError,
    ConfigurationError,
    LilypadException,
    NotFoundError,
    RemoteExecutionError,
    SpanNotFoundError,
    VersionResolutionError,
)
from ._internal.settings import settings
from ._internal.spans import Span, span
from ._internal.tracing import trace
from ._internal.versioning import version

with suppress(ImportError):
    from ._internal.otel import instrument_openai

with suppress(ImportError):
    from ._internal.otel import instrument_anthropic

__all__ = [
    "AsyncLilypad",
    "ClosureComputationError",
    "ConfigurationError",
    "CryptoIdGenerator",
    "Lilypad",
    "LilypadException",
    "NotFoundError",
    "RemoteExecutionError",
    "Span",
    "SpanNotFoundError",
    "VersionResolutionError",
    "configure",
    "instrument_anthropic",
    "instrument_openai",
    "settings",
    "span",
    "trace",
    "version",
]
