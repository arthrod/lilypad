"""OpenTelemetry instrumentation support for various libraries."""

from contextlib import suppress

with suppress(ImportError):
    from .openai import instrument_openai as instrument_openai
    from .openai import uninstrument_openai as uninstrument_openai

with suppress(ImportError):
    from .anthropic import instrument_anthropic as instrument_anthropic
    from .anthropic import uninstrument_anthropic as uninstrument_anthropic

with suppress(ImportError):
    from .google import instrument_google as instrument_google
    from .google import uninstrument_google as uninstrument_google

with suppress(ImportError):
    from .mistral import instrument_mistral as instrument_mistral

__all__ = [
    "instrument_anthropic",
    "instrument_google",
    "instrument_mistral",
    "instrument_openai",
    "uninstrument_anthropic",
    "uninstrument_google",
    "uninstrument_openai",
]
