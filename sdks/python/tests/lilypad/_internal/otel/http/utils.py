"""Shared helper functions for HTTP instrumentation tests."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping


class MockDictHeaders(Mapping[str, str]):
    """Mock dict-like headers object for testing header normalization."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {"X-Custom-Header": "value"}

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __getitem__(self, key: str) -> str:
        return self._data[key]

    def __len__(self) -> int:
        return len(self._data)


def normalize_headers(headers: dict[str, str]) -> dict[str, str]:
    """Normalize headers for snapshot comparison by replacing dynamic values."""
    normalized = {}
    traceparent_pattern = re.compile(r"^00-[0-9a-f]{32}-[0-9a-f]{16}-01$")
    user_agent_patterns = [
        (re.compile(r"^python-requests/[\d.]+$"), "<user-agent-requests>"),
        (re.compile(r"^python-urllib3/[\d.]+$"), "<user-agent-urllib3>"),
        (re.compile(r"^python-httpx/[\d.]+$"), "<user-agent-httpx>"),
        (re.compile(r"^Python/[\d.]+ aiohttp/[\d.]+$"), "<user-agent-aiohttp>"),
    ]

    for key, value in headers.items():
        if key.lower() == "traceparent":
            if traceparent_pattern.match(value):
                normalized[key] = "<traceparent>"
            else:
                normalized[key] = f"<invalid: {value}>"
        elif key.lower() in ("host", "content-length"):
            normalized[key] = f"<{key.lower()}>"
        elif key.lower() == "user-agent":
            matched = False
            for pattern, replacement in user_agent_patterns:
                if pattern.match(value):
                    normalized[key] = replacement
                    matched = True
                    break
            if not matched:
                normalized[key] = value
        else:
            normalized[key] = value

    return normalized


TRACEPARENT_REGEX = re.compile(
    r"^(?P<version>[0-9a-f]{2})-"
    r"(?P<trace_id>[0-9a-f]{32})-"
    r"(?P<span_id>[0-9a-f]{16})-"
    r"(?P<trace_flags>[0-9a-f]{2})$"
)


def trace_id_from_traceparent(traceparent: str) -> int:
    """Return the integer trace ID extracted from a traceparent header."""
    match = TRACEPARENT_REGEX.match(traceparent)
    if match is None:
        raise ValueError("Invalid traceparent header format")
    return int(match.group("trace_id"), 16)
