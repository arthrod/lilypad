"""Tests for Mistral instrumentation."""

import os

import pytest
from dotenv import load_dotenv
from inline_snapshot import snapshot
from mistralai import Mistral
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from lilypad._internal.otel.mistral import instrument_mistral

from .test_utils import extract_span_data


@pytest.fixture
def mistral_api_key(monkeypatch: pytest.MonkeyPatch) -> str:
    """Get Mistral API key from environment or return dummy key."""
    load_dotenv()
    api_key = os.getenv("MISTRAL_API_KEY", "test-api-key")
    monkeypatch.setenv("MISTRAL_API_KEY", api_key)
    return api_key


@pytest.fixture
def mistral_client(mistral_api_key: str) -> Mistral:
    """Create an instrumented Mistral client."""
    client = Mistral(api_key=mistral_api_key)
    instrument_mistral(client)
    return client


@pytest.mark.vcr()
def test_mistral_simple(
    mistral_client: Mistral,
    span_exporter: InMemorySpanExporter,
) -> None:
    """Test basic chat completion with span verification."""
    response = mistral_client.chat.complete(
        model="mistral-small-latest",
        messages=[{"role": "user", "content": "Say hi"}],
    )

    assert response.choices[0].message.content == "Hello! How can I assist you?"

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "chat mistral-small-latest",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "mistral-small-latest",
                "gen_ai.system": "mistral_ai",
                "server.address": "api.mistral.ai",
                "gen_ai.response.model": "mistral-small-latest",
                "gen_ai.response.id": "chatcmpl-test",
                "gen_ai.response.finish_reasons": ("stop",),
                "gen_ai.usage.input_tokens": 12,
                "gen_ai.usage.output_tokens": 9,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [
                {
                    "name": "gen_ai.user.message",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "content": "Say hi",
                    },
                },
                {
                    "name": "gen_ai.choice",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "index": 0,
                        "finish_reason": "stop",
                        "message": '{"role":"assistant","content":"Hello! How can I assist you?"}',
                    },
                },
            ],
        }
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_mistral_simple(
    mistral_client: Mistral,
    span_exporter: InMemorySpanExporter,
) -> None:
    """Test async chat completion with span verification."""
    response = await mistral_client.chat.complete_async(
        model="mistral-small-latest",
        messages=[{"role": "user", "content": "Say hello"}],
    )

    assert response.choices[0].message.content == "Async hello!"

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "chat mistral-small-latest",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "mistral-small-latest",
                "gen_ai.system": "mistral_ai",
                "server.address": "api.mistral.ai",
                "gen_ai.response.model": "mistral-small-latest",
                "gen_ai.response.id": "chatcmpl-test-async",
                "gen_ai.response.finish_reasons": ("stop",),
                "gen_ai.usage.input_tokens": 13,
                "gen_ai.usage.output_tokens": 8,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [
                {
                    "name": "gen_ai.user.message",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "content": "Say hello",
                    },
                },
                {
                    "name": "gen_ai.choice",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "index": 0,
                        "finish_reason": "stop",
                        "message": '{"role":"assistant","content":"Async hello!"}',
                    },
                },
            ],
        }
    )


@pytest.mark.vcr()
def test_mistral_streaming(
    mistral_client: Mistral,
    span_exporter: InMemorySpanExporter,
) -> None:
    """Test streaming chat completion with span verification."""
    with mistral_client.chat.stream(
        model="mistral-small-latest",
        messages=[{"role": "user", "content": "Say hi"}],
    ) as stream:
        chunks = list(stream)
    assert len(chunks) == 3

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "chat mistral-small-latest",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "mistral-small-latest",
                "gen_ai.system": "mistral_ai",
                "server.address": "api.mistral.ai",
                "gen_ai.response.model": "mistral-small-latest",
                "gen_ai.response.id": "chatcmpl-stream",
                "gen_ai.response.finish_reasons": ("stop",),
                "gen_ai.usage.input_tokens": 12,
                "gen_ai.usage.output_tokens": 3,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [
                {
                    "name": "gen_ai.user.message",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "content": "Say hi",
                    },
                },
                {
                    "name": "gen_ai.choice",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "index": 0,
                        "finish_reason": "stop",
                        "message": '{"role":"assistant","content":"Hello"}',
                    },
                },
            ],
        }
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_mistral_streaming(
    mistral_client: Mistral,
    span_exporter: InMemorySpanExporter,
) -> None:
    """Test async streaming chat completion with span verification."""
    stream = await mistral_client.chat.stream_async(
        model="mistral-small-latest",
        messages=[{"role": "user", "content": "Count to two"}],
    )

    chunks = []
    async for chunk in stream:
        chunks.append(chunk)

    assert len(chunks) == 4

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert extract_span_data(spans[0]) == snapshot(
        {
            "name": "chat mistral-small-latest",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "mistral-small-latest",
                "gen_ai.system": "mistral_ai",
                "server.address": "api.mistral.ai",
                "gen_ai.response.model": "mistral-small-latest",
                "gen_ai.response.id": "chatcmpl-stream-async",
                "gen_ai.response.finish_reasons": ("stop",),
                "gen_ai.usage.input_tokens": 14,
                "gen_ai.usage.output_tokens": 3,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [
                {
                    "name": "gen_ai.user.message",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "content": "Count to two",
                    },
                },
                {
                    "name": "gen_ai.choice",
                    "attributes": {
                        "gen_ai.system": "mistral_ai",
                        "index": 0,
                        "finish_reason": "stop",
                        "message": '{"role":"assistant","content":"1 2"}',
                    },
                },
            ],
        }
    )
