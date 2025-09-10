"""Lilypad SDK - The official Python library for the Lilypad API."""

from contextlib import suppress

from . import configuration
from .configuration import configure
from ._internal.settings import settings

with suppress(ImportError):
    from ._internal.otel import instrument_openai

with suppress(ImportError):
    from ._internal.otel import instrument_anthropic

__all__ = [
    "configure",
    "instrument_anthropic",
    "instrument_openai",
    "settings",
]
