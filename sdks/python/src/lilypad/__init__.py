"""Lilypad SDK - The official Python library for the Lilypad API."""

from contextlib import suppress

from ._internal.client import AsyncLilypad, Lilypad
from ._internal.configuration import CryptoIdGenerator, configure
from ._internal.context import propagated_context
from ._internal.errors import (
    ClosureComputationError,
    ConfigurationError,
    LilypadException,
    NotFoundError,
    RemoteExecutionError,
    SpanNotFoundError,
    VersionResolutionError,
)
from ._internal.otel.http import (
    instrument_httpx,
    uninstrument_httpx,
)
from ._internal.session import current_session, session
from ._internal.settings import settings
from ._internal.spans import Span, span
from ._internal.tracing import trace
from ._internal.versioning import version

with suppress(ImportError):
    from ._internal.otel import instrument_openai
    from ._internal.otel import uninstrument_openai

with suppress(ImportError):
    from ._internal.otel import instrument_anthropic
    from ._internal.otel import uninstrument_anthropic

with suppress(ImportError):
    from ._internal.otel import instrument_google
    from ._internal.otel import uninstrument_google

with suppress(ImportError):
    from ._internal.otel.http import instrument_requests
    from ._internal.otel.http import uninstrument_requests

with suppress(ImportError):
    from ._internal.otel.http import instrument_aiohttp
    from ._internal.otel.http import uninstrument_aiohttp

with suppress(ImportError):
    from ._internal.otel.http import instrument_urllib3
    from ._internal.otel.http import uninstrument_urllib3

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
    "current_session",
    "instrument_aiohttp",
    "instrument_anthropic",
    "instrument_google",
    "instrument_httpx",
    "instrument_openai",
    "instrument_requests",
    "instrument_urllib3",
    "propagated_context",
    "session",
    "settings",
    "span",
    "trace",
    "uninstrument_aiohttp",
    "uninstrument_anthropic",
    "uninstrument_google",
    "uninstrument_httpx",
    "uninstrument_openai",
    "uninstrument_requests",
    "uninstrument_urllib3",
    "version",
]
