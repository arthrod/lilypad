"""Shared test fixtures for HTTP instrumentation tests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generator, Protocol

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from lilypad._internal.otel.http.aiohttp import uninstrument_aiohttp
from lilypad._internal.otel.http.httpx import uninstrument_httpx
from lilypad._internal.otel.http.requests import uninstrument_requests
from lilypad._internal.otel.http.urllib3 import uninstrument_urllib3


@dataclass
class HeaderCapture:
    urls: list[str]
    captured_headers: list[dict[str, str]]


class HeaderCaptureSetup(Protocol):
    """Callable that registers endpoints and captures headers."""

    def __call__(self, base_path: str, count: int = ...) -> HeaderCapture: ...


SingleHeaderCaptureSetup = Callable[[str], tuple[dict[str, str], str]]


@pytest.fixture(autouse=True)
def reset_instrumentors_fixture() -> Generator[None, None, None]:
    """Reset all HTTP instrumentors between tests."""
    yield
    uninstrument_aiohttp()
    uninstrument_httpx()
    uninstrument_requests()
    uninstrument_urllib3()


@pytest.fixture(autouse=True)
def tracer_provider_fixture() -> Generator[TracerProvider, None, None]:
    """Set up a fresh TracerProvider for each test."""
    original_provider = trace.get_tracer_provider()

    provider = TracerProvider()
    trace.set_tracer_provider(provider)

    yield provider

    trace.set_tracer_provider(original_provider)


@pytest.fixture
def header_capture_fixture(
    httpserver: HTTPServer,
) -> HeaderCaptureSetup:
    """Create handlers that capture headers for multiple endpoints."""

    def setup_endpoints(base_path: str, count: int = 3) -> HeaderCapture:
        captured_headers: list[dict[str, str]] = []
        urls: list[str] = []

        def handler(request: Request) -> Response:
            captured_headers.append(dict(request.headers))
            return Response("ok", status=200)

        for index in range(1, count + 1):
            path = f"/{base_path}{index}"
            httpserver.expect_request(path).respond_with_handler(handler)
            urls.append(httpserver.url_for(path))

        return HeaderCapture(urls=urls, captured_headers=captured_headers)

    return setup_endpoints


@pytest.fixture
def single_header_capture_fixture(
    httpserver: HTTPServer,
) -> SingleHeaderCaptureSetup:
    """Create handler that captures headers for a single endpoint."""

    def setup_endpoint(path: str) -> tuple[dict[str, str], str]:
        normalized_path = path if path.startswith("/") else f"/{path}"
        captured_headers: dict[str, str] = {}

        def handler(request: Request) -> Response:
            captured_headers.update(dict(request.headers))
            return Response("ok", status=200)

        httpserver.expect_request(normalized_path).respond_with_handler(handler)
        return captured_headers, httpserver.url_for(normalized_path)

    return setup_endpoint
