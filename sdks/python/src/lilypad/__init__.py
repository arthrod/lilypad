"""Lilypad SDK - The official Python library for the Lilypad API."""

from contextlib import suppress

from ._internal.client import AsyncLilypad, Lilypad
from ._internal.configuration import CryptoIdGenerator, configure
from ._internal.errors import LilypadException, NotFoundError
from ._internal.settings import settings

with suppress(ImportError):
    from ._internal.otel import instrument_openai

with suppress(ImportError):
    from ._internal.otel import instrument_anthropic

__all__ = [
    "AsyncLilypad",
    "CryptoIdGenerator",
    "Lilypad",
    "LilypadException",
    "NotFoundError",
    "configure",
    "instrument_anthropic",
    "instrument_openai",
    "settings",
]
