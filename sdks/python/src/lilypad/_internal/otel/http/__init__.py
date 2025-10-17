"""HTTP client instrumentation for context propagation."""

from __future__ import annotations

from contextlib import suppress

from .httpx import instrument_httpx as instrument_httpx
from .httpx import uninstrument_httpx as uninstrument_httpx

with suppress(ImportError):
    from .requests import instrument_requests as instrument_requests
    from .requests import uninstrument_requests as uninstrument_requests

with suppress(ImportError):
    from .aiohttp import instrument_aiohttp as instrument_aiohttp
    from .aiohttp import uninstrument_aiohttp as uninstrument_aiohttp

with suppress(ImportError):
    from .urllib3 import instrument_urllib3 as instrument_urllib3
    from .urllib3 import uninstrument_urllib3 as uninstrument_urllib3

__all__ = [
    "instrument_aiohttp",
    "instrument_httpx",
    "instrument_requests",
    "instrument_urllib3",
    "uninstrument_aiohttp",
    "uninstrument_httpx",
    "uninstrument_requests",
    "uninstrument_urllib3",
]
