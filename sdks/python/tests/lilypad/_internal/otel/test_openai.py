"""Tests for OpenAI instrumentation."""

import os

import pytest
from dotenv import load_dotenv
from inline_snapshot import snapshot
from openai import (
    AsyncOpenAI,
    OpenAI,
)
from openai.types.chat import ChatCompletion
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import BaseModel
from wrapt import FunctionWrapper

from lilypad._internal.otel._utils import client_is_already_instrumented
from lilypad._internal.otel.openai import (
    _OpenAIInstrumentor,
    instrument_openai,
    uninstrument_openai,
)

from .test_utils import (
    extract_span_data,
)


@pytest.fixture
def openai_api_key() -> str:
    """Get OpenAI API key from environment or return dummy key."""
    load_dotenv()
    return os.getenv("OPENAI_API_KEY", "test-api-key")


@pytest.fixture
def client(openai_api_key: str) -> OpenAI:
    """Create an instrumented OpenAI client."""
    client = OpenAI(api_key=openai_api_key)
    instrument_openai(client)
    return client


@pytest.fixture
def async_client(openai_api_key: str) -> AsyncOpenAI:
    """Create an instrumented AsyncOpenAI client."""
    client = AsyncOpenAI(api_key=openai_api_key)
    instrument_openai(client)
    return client


@pytest.mark.vcr()
def test_openai_simple(client: OpenAI, span_exporter: InMemorySpanExporter) -> None:
    """Test basic chat completion with span verification."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You greet people"},
            {"role": "user", "content": "Hello, say 'Hi' back to me"},
        ],
        stop="Hi!",
        service_tier="auto",
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.system_instructions") == snapshot(
        [{"type": "text", "content": "You greet people"}]
    )
    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "Hello, say 'Hi' back to me"}],
            }
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [{"role": "assistant", "parts": [], "finish_reason": "stop"}]
    )

    assert span_data == snapshot(
        {
            "name": "chat gpt-4o-mini",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gpt-4o-mini",
                "server.address": "api.openai.com",
                "gen_ai.request.stop_sequences": ("Hi!",),
                "gen_ai.provider.name": "openai",
                "gen_ai.response.model": "gpt-4o-mini-2024-07-18",
                "gen_ai.response.finish_reasons": ("stop",),
                "gen_ai.response.id": "chatcmpl-C6vLqA1hIG2t4dfbEU6kmNvud81jq",
                "gen_ai.openai.response.service_tier": "default",
                "gen_ai.usage.input_tokens": 23,
                "gen_ai.usage.output_tokens": 2,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_openai_simple(
    async_client: AsyncOpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test async chat completion with span verification."""
    response = await async_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You greet people"},
            {"role": "user", "content": "Hello, say 'Hi' back to me"},
        ],
        stop="Hi!",
        service_tier="auto",
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.system_instructions") == snapshot(
        [{"type": "text", "content": "You greet people"}]
    )
    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "Hello, say 'Hi' back to me"}],
            }
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [{"role": "assistant", "parts": [], "finish_reason": "stop"}]
    )

    assert span_data == snapshot(
        {
            "name": "chat gpt-4o-mini",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gpt-4o-mini",
                "server.address": "api.openai.com",
                "gen_ai.request.stop_sequences": ("Hi!",),
                "gen_ai.provider.name": "openai",
                "gen_ai.response.model": "gpt-4o-mini-2024-07-18",
                "gen_ai.response.finish_reasons": ("stop",),
                "gen_ai.response.id": "chatcmpl-C6vLrheZ0ZCrGqchQ3XbGVpcR93wD",
                "gen_ai.openai.response.service_tier": "default",
                "gen_ai.usage.input_tokens": 23,
                "gen_ai.usage.output_tokens": 2,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_openai_streaming(client: OpenAI, span_exporter: InMemorySpanExporter) -> None:
    """Test streaming chat completion with span verification."""
    stream = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Count to 3"}],
        stream=True,
        stream_options={"include_usage": True},
    )

    chunks = []
    for chunk in stream:
        chunks.append(chunk)

    assert len(chunks) > 0
    assert any(chunk.choices[0].delta.content for chunk in chunks if chunk.choices)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [{"role": "user", "parts": [{"type": "text", "content": "Count to 3"}]}]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "1, 2, 3."}],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_openai_streaming(
    async_client: AsyncOpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test async streaming with span verification."""
    stream = await async_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Count to 3"}],
        stream=True,
        stream_options={"include_usage": True},
    )

    chunks = []
    async for chunk in stream:
        chunks.append(chunk)

    assert len(chunks) > 0
    assert any(chunk.choices[0].delta.content for chunk in chunks if chunk.choices)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [{"role": "user", "parts": [{"type": "text", "content": "Count to 3"}]}]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "1, 2, 3."}],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_parse(client: OpenAI, span_exporter: InMemorySpanExporter) -> None:
    """Test parse method with Pydantic and span verification."""

    class CalendarEvent(BaseModel):
        name: str
        date: str
        participants: list[str]

    completion = client.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": "Create a calendar event for a team meeting tomorrow with Alice and Bob",
            }
        ],
        response_format=CalendarEvent,
        service_tier="default",
    )

    assert completion.choices[0].message.parsed
    event = completion.choices[0].message.parsed
    assert isinstance(event, CalendarEvent)
    assert event.name
    assert event.date
    assert len(event.participants) > 0

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {
                        "type": "text",
                        "content": "Create a calendar event for a team meeting tomorrow with Alice and Bob",
                    }
                ],
            }
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": '{"name":"Team Meeting","date":"2023-10-05","participants":["Alice","Bob"]}',
                    }
                ],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_streaming_with_context_manager(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming with `.stream` context manager"""
    stream_context_manager = client.chat.completions.stream(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Hello, say 'Hi' back to me"}],
        max_tokens=200,
    )

    with stream_context_manager as stream:
        chunks = list(stream)
    assert len(chunks) > 0

    spans = span_exporter.get_finished_spans()
    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "Hello, say 'Hi' back to me"}],
            }
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {"type": "text", "content": "Hi! How can I assist you today?"}
                ],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_openai_streaming_with_context_manager(
    async_client: AsyncOpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming with `.stream` context manager"""
    async_stream_context_manager = async_client.chat.completions.stream(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Hello, say 'Hi' back to me"}],
        max_tokens=200,
    )

    chunks = []
    async with async_stream_context_manager as stream:
        async for chunk in stream:
            chunks.append(chunk)
    assert len(chunks) > 0

    spans = span_exporter.get_finished_spans()
    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "Hello, say 'Hi' back to me"}],
            }
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {"type": "text", "content": "Hi! How can I assist you today?"}
                ],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_tool_message_resinsertion(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "user", "content": "What's 2+2?"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_test123",
                        "type": "function",
                        "function": {
                            "name": "calculate",
                            "arguments": '{"expression": "2+2"}',
                        },
                    }
                ],
            },
            {
                "role": "tool",
                "content": "4",
                "tool_call_id": "call_test123",
            },
        ],
    )

    assert response.choices[0].message.content
    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "What's 2+2?"}]},
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "call_test123",
                        "name": "calculate",
                        "arguments": {"expression": "2+2"},
                    }
                ],
            },
            {
                "role": "tool",
                "parts": [
                    {"type": "tool_call_response", "id": "call_test123", "result": "4"}
                ],
            },
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "2 + 2 equals 4."}],
                "finish_reason": "stop",
            }
        ]
    )


def test_openai_instrumentation_idempotent() -> None:
    """Test that instrumentation is truly idempotent."""
    client = OpenAI(api_key="test")

    assert not client_is_already_instrumented(client)

    instrument_openai(client)
    first_create = client.chat.completions.create
    first_parse = client.chat.completions.parse

    assert client_is_already_instrumented(client)

    instrument_openai(client)
    second_create = client.chat.completions.create
    second_parse = client.chat.completions.parse

    assert second_create is first_create
    assert second_parse is first_parse


@pytest.mark.vcr()
def test_openai_vision_with_image(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test vision model with image input."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "What's in this image?"},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/Gfp-wisconsin-madison-the-nature-boardwalk.jpg/2560px-Gfp-wisconsin-madison-the-nature-boardwalk.jpg"
                        },
                    },
                ],
            }
        ],
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "content": "What's in this image?"},
                    {
                        "type": "image_url",
                        "data": {
                            "type": "image_url",
                            "image_url": {
                                "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/Gfp-wisconsin-madison-the-nature-boardwalk.jpg/2560px-Gfp-wisconsin-madison-the-nature-boardwalk.jpg"
                            },
                        },
                    },
                ],
            }
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": "The image shows a scenic view of a pathway made of wooden planks that runs through a lush, green field. The landscape features tall grasses and patches of shrubs, set against a blue sky with scattered clouds. It appears to be a tranquil natural setting, likely in a wetland or marsh area.",
                    }
                ],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_tool_with_invalid_json_arguments(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test tool calls with invalid JSON arguments."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "user", "content": "What's 2+2?"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_test123",
                        "type": "function",
                        "function": {
                            "name": "calculate",
                            "arguments": "not valid json{",
                        },
                    }
                ],
            },
            {
                "role": "tool",
                "content": "4",
                "tool_call_id": "call_test123",
            },
        ],
    )

    assert response.choices[0].message.content

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "What's 2+2?"}]},
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "call_test123",
                        "name": "calculate",
                        "arguments": "not valid json{",
                    }
                ],
            },
            {
                "role": "tool",
                "parts": [
                    {"type": "tool_call_response", "id": "call_test123", "result": "4"}
                ],
            },
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "2 + 2 equals 4."}],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_list_content(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test messages with list content across different roles."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": [{"type": "text", "text": "You are helpful"}],
            },
            {"role": "user", "content": "Hi"},
            {
                "role": "assistant",
                "content": [{"type": "text", "text": "Hello"}],
            },
            {"role": "user", "content": "Need help"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "help", "arguments": '{"task":"assist"}'},
                    }
                ],
            },
            {
                "role": "tool",
                "content": [{"type": "text", "text": "done"}],
                "tool_call_id": "call_1",
            },
        ],
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.system_instructions"] == snapshot(
        [{"type": "text", "content": "You are helpful"}]
    )
    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "Hi"}]},
            {"role": "assistant", "parts": [{"type": "text", "content": "Hello"}]},
            {"role": "user", "parts": [{"type": "text", "content": "Need help"}]},
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "call_1",
                        "name": "help",
                        "arguments": {"task": "assist"},
                    }
                ],
            },
            {
                "role": "tool",
                "parts": [
                    {"type": "tool_call_response", "id": "call_1", "result": "done"}
                ],
            },
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": "Of course! How can I assist you today?",
                    }
                ],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_response_tool_invalid_json(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test response with tool call having invalid JSON arguments."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": "Test",
            },
        ],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "test_fn",
                    "description": "Test",
                },
            }
        ],
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [{"role": "user", "parts": [{"type": "text", "content": "Test"}]}]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "call_test",
                        "name": "test_fn",
                        "arguments": "invalid{json",
                    }
                ],
                "finish_reason": "tool_calls",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_response_with_pydantic_parts(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test response with pydantic-like parts in list content."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": "Test",
            },
        ],
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [{"role": "user", "parts": [{"type": "text", "content": "Test"}]}]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {"type": "text", "content": "Response"},
                    {
                        "type": "audio",
                        "data": {"type": "audio", "audio_data": "base64data"},
                    },
                ],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_assistant_with_string_content(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test assistant message with string content."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": "Hi",
            },
            {
                "role": "assistant",
                "content": "Hello, how can I help?",
            },
            {
                "role": "user",
                "content": "Thanks",
            },
        ],
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "Hi"}]},
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "Hello, how can I help?"}],
            },
            {"role": "user", "parts": [{"type": "text", "content": "Thanks"}]},
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "You're welcome!"}],
                "finish_reason": "stop",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_streaming_with_tool_calls(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming with tool calls to cover stream_wrappers tool call buffering."""
    stream = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "What's the weather in Tokyo?"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "description": "Get the weather for a location",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "location": {"type": "string"},
                            "unit": {
                                "type": "string",
                                "enum": ["celsius", "fahrenheit"],
                            },
                        },
                        "required": ["location"],
                    },
                },
            }
        ],
        stream=True,
        stream_options={"include_usage": True},
    )

    chunks = []
    for chunk in stream:
        chunks.append(chunk)

    assert len(chunks) > 0

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "What's the weather in Tokyo?"}],
            }
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "call_rDdoKRUToDnYpwdyzIVjcHuB",
                        "name": "get_weather",
                        "arguments": {"location": "Tokyo"},
                    }
                ],
                "finish_reason": "tool_calls",
            }
        ]
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_openai_streaming_with_tool_calls(
    async_client: AsyncOpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test async streaming with tool calls."""
    stream = await async_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "What's the weather in Tokyo?"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "description": "Get the weather for a location",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "location": {"type": "string"},
                            "unit": {
                                "type": "string",
                                "enum": ["celsius", "fahrenheit"],
                            },
                        },
                        "required": ["location"],
                    },
                },
            }
        ],
        stream=True,
        stream_options={"include_usage": True},
    )

    chunks = []
    async for chunk in stream:
        chunks.append(chunk)

    assert len(chunks) > 0

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "What's the weather in Tokyo?"}],
            }
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "call_vP7i2edHqaIWLFlI6x642aO2",
                        "name": "get_weather",
                        "arguments": {"location": "Tokyo"},
                    }
                ],
                "finish_reason": "tool_calls",
            }
        ]
    )


@pytest.mark.vcr()
def test_openai_assistant_with_refusal_in_history(
    client: OpenAI, span_exporter: InMemorySpanExporter
) -> None:
    """Test assistant message with refusal content in conversation history."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": "First message",
            },
            {
                "role": "assistant",
                "content": [
                    {"type": "refusal", "refusal": "I cannot help with that request"},
                ],
            },
            {
                "role": "user",
                "content": "Ok, different question then",
            },
        ],
    )

    assert isinstance(response, ChatCompletion)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "First message"}]},
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "refusal",
                        "data": {
                            "type": "refusal",
                            "refusal": "I cannot help with that request",
                        },
                    }
                ],
            },
            {
                "role": "user",
                "parts": [{"type": "text", "content": "Ok, different question then"}],
            },
        ]
    )


def test_openai_uninstrument_restores_original_methods() -> None:
    """Test that uninstrumentation restores original methods by checking wrapped state."""

    client = OpenAI(api_key="test")

    assert not isinstance(client.chat.completions.create, FunctionWrapper)
    assert not isinstance(client.chat.completions.parse, FunctionWrapper)

    instrument_openai(client)
    assert client_is_already_instrumented(client)
    assert isinstance(client.chat.completions.create, FunctionWrapper)
    assert isinstance(client.chat.completions.parse, FunctionWrapper)

    uninstrument_openai(client)
    assert not client_is_already_instrumented(client)
    assert not isinstance(client.chat.completions.create, FunctionWrapper)
    assert not isinstance(client.chat.completions.parse, FunctionWrapper)


def test_openai_uninstrument_cleans_up_registry() -> None:
    """Test that uninstrumentation cleans up the wrapped methods registry."""
    client = OpenAI(api_key="test")

    assert not hasattr(client, "__lilypad_wrapped_methods__")

    instrument_openai(client)
    assert hasattr(client, "__lilypad_wrapped_methods__")

    uninstrument_openai(client)
    assert not hasattr(client, "__lilypad_wrapped_methods__")


def test_openai_uninstrument_idempotent() -> None:
    """Test that repeated uninstrumentation is idempotent (no-op)."""
    client = OpenAI(api_key="test")

    instrument_openai(client)
    original_after_instrument = client.chat.completions.create

    uninstrument_openai(client)
    first_uninstrument = client.chat.completions.create

    uninstrument_openai(client)
    second_uninstrument = client.chat.completions.create

    assert first_uninstrument is second_uninstrument
    assert first_uninstrument is not original_after_instrument


def test_openai_reinstrument_after_uninstrument() -> None:
    """Test that a client can be re-instrumented after uninstrumentation."""

    client = OpenAI(api_key="test")

    assert not isinstance(client.chat.completions.create, FunctionWrapper)

    instrument_openai(client)
    assert isinstance(client.chat.completions.create, FunctionWrapper)
    assert client_is_already_instrumented(client)

    uninstrument_openai(client)
    assert not isinstance(client.chat.completions.create, FunctionWrapper)
    assert not client_is_already_instrumented(client)

    instrument_openai(client)
    assert isinstance(client.chat.completions.create, FunctionWrapper)
    assert client_is_already_instrumented(client)


def test_openai_uninstrument_on_non_instrumented_client() -> None:
    """Test that uninstrumentation is safe on non-instrumented clients."""

    client = OpenAI(api_key="test")

    assert not isinstance(client.chat.completions.create, FunctionWrapper)

    uninstrument_openai(client)

    assert not isinstance(client.chat.completions.create, FunctionWrapper)
    assert not client_is_already_instrumented(client)


def test_openai_unwrap_methods_on_non_wrapped_client() -> None:
    """Test that _unwrap_methods handles clients without wrapped methods gracefully."""
    client = OpenAI(api_key="test")
    instrumentor = _OpenAIInstrumentor()

    instrumentor._unwrap_methods(client)

    assert not hasattr(client, "__lilypad_wrapped_methods__")
    assert not isinstance(client.chat.completions.create, FunctionWrapper)


@pytest.mark.asyncio
async def test_async_openai_uninstrument_restores_original_methods() -> None:
    """Test that uninstrumentation restores original methods for async client."""

    client = AsyncOpenAI(api_key="test")

    assert not isinstance(client.chat.completions.create, FunctionWrapper)
    assert not isinstance(client.chat.completions.parse, FunctionWrapper)

    instrument_openai(client)
    assert client_is_already_instrumented(client)
    assert isinstance(client.chat.completions.create, FunctionWrapper)
    assert isinstance(client.chat.completions.parse, FunctionWrapper)

    uninstrument_openai(client)
    assert not client_is_already_instrumented(client)
    assert not isinstance(client.chat.completions.create, FunctionWrapper)
    assert not isinstance(client.chat.completions.parse, FunctionWrapper)


@pytest.mark.vcr()
def test_openai_no_spans_after_uninstrument(
    span_exporter: InMemorySpanExporter, openai_api_key: str
) -> None:
    """Test that uninstrumented client does not create spans."""
    client = OpenAI(api_key=openai_api_key)
    instrument_openai(client)

    response1 = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Hello"}],
    )
    assert isinstance(response1, ChatCompletion)

    spans_before = len(span_exporter.get_finished_spans())
    assert spans_before == 1

    uninstrument_openai(client)

    response2 = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Hello again"}],
    )
    assert isinstance(response2, ChatCompletion)

    spans_after = len(span_exporter.get_finished_spans())
    assert spans_after == 1
