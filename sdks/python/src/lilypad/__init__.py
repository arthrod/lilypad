"""Lilypad SDK - The official Python library for the Lilypad API."""

from contextlib import suppress

from ._internal.client import AsyncLilypad, Lilypad
from ._internal.configuration import CryptoIdGenerator, configure
from ._internal.settings import settings
from .errors import (
    ConfigurationError,
    LilypadException,
    NotFoundError,
    RemoteExecutionError,
    SpanNotFoundError,
    VersionResolutionError,
)
from .spans import span
from .tracing import trace
from .versioning import version

with suppress(ImportError):
    from ._internal.otel import instrument_openai

with suppress(ImportError):
    from ._internal.otel import instrument_anthropic

__all__ = [
    "AsyncLilypad",
    "ConfigurationError",
    "CryptoIdGenerator",
    "Lilypad",
    "LilypadException",
    "NotFoundError",
    "RemoteExecutionError",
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
