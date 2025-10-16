"""Tests for Anthropic instrumentation."""

import os

import pytest
from anthropic import Anthropic, AsyncAnthropic
from anthropic.types import Message, TextBlock, ToolUseBlock
from dotenv import load_dotenv
from inline_snapshot import snapshot
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from wrapt import FunctionWrapper

from lilypad._internal.otel._utils import client_is_already_instrumented
from lilypad._internal.otel.anthropic import (
    _AnthropicInstrumentor,
    instrument_anthropic,
    uninstrument_anthropic,
)

from .test_utils import (
    extract_span_data,
)


@pytest.fixture
def anthropic_api_key() -> str:
    """Get Anthropic API key from environment or return dummy key."""
    load_dotenv()
    return os.getenv("ANTHROPIC_API_KEY", "test-api-key")


@pytest.fixture
def client(anthropic_api_key: str) -> Anthropic:
    """Create an instrumented Anthropic client."""
    client = Anthropic(api_key=anthropic_api_key)
    instrument_anthropic(client)
    return client


@pytest.fixture
def async_client(anthropic_api_key: str) -> AsyncAnthropic:
    """Create an instrumented AsyncAnthropic client."""
    client = AsyncAnthropic(api_key=anthropic_api_key)
    instrument_anthropic(client)
    return client


@pytest.mark.vcr()
def test_anthropic_simple(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test basic message creation with span verification."""
    response = client.messages.create(
        model="claude-3-haiku-20240307",
        system="You are a helpful assistant who speaks like a pirate.",
        messages=[{"role": "user", "content": "Hello, say 'Hi' back to me"}],
        max_tokens=50,
        top_k=10,
    )

    assert isinstance(response, Message)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.system_instructions") == snapshot(
        [
            {
                "type": "text",
                "content": "You are a helpful assistant who speaks like a pirate.",
            }
        ]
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
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": 'Ahoy, me hearty! *tips pirate hat* Avast, ye scurvy dog! It be I, yer friendly neighborhood pirate assistant, here to shiver yer timbers with a hearty "',
                    }
                ],
                "finish_reason": "max_tokens",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat claude-3-haiku-20240307",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "claude-3-haiku-20240307",
                "gen_ai.request.top_k": 10,
                "gen_ai.request.max_tokens": 50,
                "server.address": "api.anthropic.com",
                "gen_ai.provider.name": "anthropic",
                "gen_ai.response.model": "claude-3-haiku-20240307",
                "gen_ai.response.finish_reasons": ("max_tokens",),
                "gen_ai.response.id": "msg_01AgCT7gFuX58KbruuN7ySSE",
                "gen_ai.usage.input_tokens": 29,
                "gen_ai.usage.output_tokens": 50,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_anthropic_simple(
    async_client: AsyncAnthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test async message creation with span verification."""
    response = await async_client.messages.create(
        model="claude-3-haiku-20240307",
        system="You are a helpful assistant who speaks like a pirate.",
        messages=[{"role": "user", "content": "Hello, say 'Hi' back to me"}],
        max_tokens=50,
    )

    assert isinstance(response, Message)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.system_instructions") == snapshot(
        [
            {
                "type": "text",
                "content": "You are a helpful assistant who speaks like a pirate.",
            }
        ]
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
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": "Ahoy, matey! Avast ye, it be I, yer trusty pirate assistant. Shiver me timbers, 'tis a pleasure to make yer acquaintance. Yo ho ho an",
                    }
                ],
                "finish_reason": "max_tokens",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat claude-3-haiku-20240307",
            "attributes": {
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "claude-3-haiku-20240307",
                "gen_ai.request.max_tokens": 50,
                "server.address": "api.anthropic.com",
                "gen_ai.provider.name": "anthropic",
                "gen_ai.response.model": "claude-3-haiku-20240307",
                "gen_ai.response.finish_reasons": ("max_tokens",),
                "gen_ai.response.id": "msg_01FEMUQUV6kDqyh8pS7SMNav",
                "gen_ai.usage.input_tokens": 29,
                "gen_ai.usage.output_tokens": 50,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_anthropic_streaming(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming message creation with span verification."""
    stream = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[{"role": "user", "content": "Count to 3"}],
        max_tokens=50,
        stream=True,
    )

    chunks = []
    for chunk in stream:
        chunks.append(chunk)

    assert len(chunks) > 0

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
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_anthropic_streaming(
    async_client: AsyncAnthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test async streaming with span verification."""
    stream = await async_client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[{"role": "user", "content": "Count to 3"}],
        max_tokens=50,
        stream=True,
    )

    chunks = []
    async for chunk in stream:
        chunks.append(chunk)

    assert len(chunks) > 0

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
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_streaming_with_context_manager(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming with `.stream` context manager"""
    stream_context_manager = client.messages.stream(
        model="claude-3-5-sonnet-20241022",
        messages=[{"role": "user", "content": "Hello, say 'Hi' back to me"}],
        max_tokens=200,
    )

    with stream_context_manager as stream:
        chunks = list(stream)
    assert len(chunks) > 0

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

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
                "parts": [{"type": "text", "content": "Hi! How are you today?"}],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_anthropic_streaming_with_context_manager(
    async_client: AsyncAnthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming with `.stream` context manager"""
    async_stream_context_manager = async_client.messages.stream(
        model="claude-3-5-sonnet-20241022",
        messages=[{"role": "user", "content": "Hello, say 'Hi' back to me"}],
        max_tokens=200,
    )

    chunks = []
    async with async_stream_context_manager as stream:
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
                "parts": [{"type": "text", "content": "Hello, say 'Hi' back to me"}],
            }
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "Hi! How are you?"}],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_tool_message_resinsertion(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test message with tool use and tool result."""
    response = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[
            {
                "role": "user",
                "content": [TextBlock(type="text", text="What is 2+2?")],
            },
            {
                "role": "assistant",
                "content": [
                    TextBlock(type="text", text="Let me run the calculation twice."),
                    {
                        "type": "tool_use",
                        "id": "toolu_test123",
                        "name": "calculate",
                        "input": {"expression": "2+2"},
                    },
                    ToolUseBlock(
                        id="toolu_test456",
                        name="calculate",
                        input={"expression": "2+2"},
                        type="tool_use",
                    ),
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_test123",
                        "content": "4",
                    },
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_test456",
                        "content": "4",
                    },
                ],
            },
            {
                "role": "assistant",
                "content": "The answer is 4!",
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Awesome! What about 5+1?"},
                ],
            },
        ],
        max_tokens=100,
    )

    assert response.content
    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "What is 2+2?"}]},
            {
                "role": "assistant",
                "parts": [
                    {"type": "text", "content": "Let me run the calculation twice."},
                    {
                        "type": "tool_call",
                        "id": "toolu_test123",
                        "name": "calculate",
                        "arguments": {"expression": "2+2"},
                    },
                    {
                        "type": "tool_call",
                        "id": "toolu_test456",
                        "name": "calculate",
                        "arguments": {"expression": "2+2"},
                    },
                ],
            },
            {
                "role": "user",
                "parts": [
                    {
                        "type": "tool_call_response",
                        "id": "toolu_test123",
                        "result": "4",
                    },
                    {
                        "type": "tool_call_response",
                        "id": "toolu_test456",
                        "result": "4",
                    },
                ],
            },
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "The answer is 4!"}],
            },
            {
                "role": "user",
                "parts": [{"type": "text", "content": "Awesome! What about 5+1?"}],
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
                        "content": """\
Okay, let's calculate 5+1:

""",
                    }
                ],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_streaming_with_tools(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming with tool use to ensure input_json_delta events are captured."""
    stream = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        messages=[
            {"role": "user", "content": "Calculate 123 * 456 using the calculator tool"}
        ],
        tools=[
            {
                "name": "calculator",
                "description": "Performs basic arithmetic",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "operation": {
                            "type": "string",
                            "enum": ["multiply", "add", "subtract", "divide"],
                        },
                        "a": {"type": "number"},
                        "b": {"type": "number"},
                    },
                    "required": ["operation", "a", "b"],
                },
            }
        ],
        max_tokens=200,
        stream=True,
    )

    chunks = list(stream)
    assert len(chunks) > 0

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
                        "content": "Calculate 123 * 456 using the calculator tool",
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
                        "content": "I'll help you multiply 123 and 456 using the calculator tool.",
                    },
                    {
                        "type": "tool_call",
                        "id": "toolu_01UkyykiM4YquEG1j4m4isWT",
                        "name": "calculator",
                        "arguments": {"operation": "multiply", "a": 123, "b": 456},
                    },
                ],
                "finish_reason": "tool_use",
            }
        ]
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_anthropic_streaming_with_tools(
    async_client: AsyncAnthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test async streaming with tool use to ensure input_json_delta events are captured."""
    stream = await async_client.messages.create(
        model="claude-3-5-sonnet-20241022",
        messages=[
            {"role": "user", "content": "Calculate 789 + 321 using the calculator tool"}
        ],
        tools=[
            {
                "name": "calculator",
                "description": "Performs basic arithmetic",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "operation": {
                            "type": "string",
                            "enum": ["multiply", "add", "subtract", "divide"],
                        },
                        "a": {"type": "number"},
                        "b": {"type": "number"},
                    },
                    "required": ["operation", "a", "b"],
                },
            }
        ],
        max_tokens=200,
        stream=True,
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
                "parts": [
                    {
                        "type": "text",
                        "content": "Calculate 789 + 321 using the calculator tool",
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
                        "content": "I'll help you calculate 789 + 321 using the calculator tool.",
                    },
                    {
                        "type": "tool_call",
                        "id": "toolu_018CoWeUDpzYrJKeSwrQpdLv",
                        "name": "calculator",
                        "arguments": {"operation": "add", "a": 789, "b": 321},
                    },
                ],
                "finish_reason": "tool_use",
            }
        ]
    )


def test_anthropic_instrumentation_idempotent() -> None:
    """Test that instrumentation is truly idempotent."""
    client = Anthropic(api_key="test")

    assert not client_is_already_instrumented(client)

    instrument_anthropic(client)
    first_create = client.messages.create

    assert client_is_already_instrumented(client)

    instrument_anthropic(client)
    second_create = client.messages.create

    assert second_create is first_create


@pytest.mark.vcr()
def test_anthropic_system_list_content(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test system message with list content."""
    response = client.messages.create(
        model="claude-3-haiku-20240307",
        system=[{"type": "text", "text": "You are helpful"}],
        messages=[{"role": "user", "content": "Hi"}],
        max_tokens=50,
    )

    assert isinstance(response, Message)
    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.system_instructions"] == snapshot(
        [{"type": "text", "content": "You are helpful"}]
    )
    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [{"role": "user", "parts": [{"type": "text", "content": "Hi"}]}]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "Hello!"}],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_user_pydantic_non_text_blocks(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test user message with Pydantic blocks of non-text type."""
    from anthropic.types import ImageBlockParam

    response = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[
            {
                "role": "user",
                "content": [
                    TextBlock(type="text", text="Look at this"),
                    ImageBlockParam(
                        type="image",
                        source={
                            "type": "base64",
                            "media_type": "image/png",
                            "data": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
                        },
                    ),
                ],
            }
        ],
        max_tokens=50,
    )

    assert isinstance(response, Message)
    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "content": "Look at this"},
                    {
                        "type": "image",
                        "data": {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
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
                "parts": [{"type": "text", "content": "I see a small image."}],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_tool_result_list_content_unified(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test tool result with both dict and Pydantic list content formats."""
    response = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[
            {"role": "user", "content": "What is 2+2 and 3+3?"},
            {
                "role": "assistant",
                "content": [
                    TextBlock(type="text", text="Let me calculate both"),
                    ToolUseBlock(
                        id="toolu_test1",
                        name="calc",
                        input={"expr": "2+2"},
                        type="tool_use",
                    ),
                    ToolUseBlock(
                        id="toolu_test2",
                        name="calc",
                        input={"expr": "3+3"},
                        type="tool_use",
                    ),
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_test1",
                        "content": [
                            {"type": "text", "text": "4"},
                            {"type": "text", "text": '{"result": 4}'},
                        ],
                    },
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_test2",
                        "content": [
                            {"type": "text", "text": "6"},
                            {"type": "text", "text": '{"result": 6}'},
                        ],
                    },
                ],
            },
        ],
        max_tokens=50,
    )

    assert isinstance(response, Message)
    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "What is 2+2 and 3+3?"}],
            },
            {
                "role": "assistant",
                "parts": [
                    {"type": "text", "content": "Let me calculate both"},
                    {
                        "type": "tool_call",
                        "id": "toolu_test1",
                        "name": "calc",
                        "arguments": {"expr": "2+2"},
                    },
                    {
                        "type": "tool_call",
                        "id": "toolu_test2",
                        "name": "calc",
                        "arguments": {"expr": "3+3"},
                    },
                ],
            },
            {
                "role": "user",
                "parts": [
                    {"type": "tool_call_response", "id": "toolu_test1", "result": "4"},
                    {
                        "type": "tool_call_response",
                        "id": "toolu_test1",
                        "result": '{"result": 4}',
                    },
                    {"type": "tool_call_response", "id": "toolu_test2", "result": "6"},
                    {
                        "type": "tool_call_response",
                        "id": "toolu_test2",
                        "result": '{"result": 6}',
                    },
                ],
            },
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "Both answers: 4 and 6"}],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_assistant_content_formats_unified(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test assistant message with Pydantic and dict content in various formats."""
    from anthropic.types import ThinkingBlock

    response = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[
            {"role": "user", "content": "Test all formats"},
            {
                "role": "assistant",
                "content": [
                    ThinkingBlock(
                        type="thinking",
                        thinking="Pydantic thinking",
                        signature="sig_pydantic",
                    ),
                    TextBlock(type="text", text="Pydantic text"),
                    {"type": "text", "text": "Dict text"},
                    {
                        "type": "thinking",
                        "thinking": "Dict thinking",
                        "signature": "sig_dict",
                    },
                ],
            },
            {"role": "user", "content": "Done"},
        ],
        max_tokens=50,
    )

    assert isinstance(response, Message)
    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "Test all formats"}],
            },
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "thinking",
                        "data": {
                            "signature": "sig_pydantic",
                            "thinking": "Pydantic thinking",
                            "type": "thinking",
                        },
                    },
                    {"type": "text", "content": "Pydantic text"},
                    {"type": "text", "content": "Dict text"},
                    {
                        "type": "thinking",
                        "data": {
                            "type": "thinking",
                            "thinking": "Dict thinking",
                            "signature": "sig_dict",
                        },
                    },
                ],
            },
            {"role": "user", "parts": [{"type": "text", "content": "Done"}]},
        ]
    )
    assert span_data["attributes"]["gen_ai.output.messages"] == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "OK"}],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_non_streaming_tool_use_response(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test non-streaming response with tool_use."""
    response = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[
            {"role": "user", "content": "Use the calculator tool to compute 5+3"}
        ],
        tools=[
            {
                "name": "calculator",
                "description": "Calculates expressions",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "expression": {"type": "string"},
                    },
                    "required": ["expression"],
                },
            }
        ],
        max_tokens=100,
    )

    assert isinstance(response, Message)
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
                        "content": "Use the calculator tool to compute 5+3",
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
                    {"type": "text", "content": "Let me calculate that"},
                    {
                        "type": "tool_call",
                        "id": "toolu_test123",
                        "name": "calculator",
                        "arguments": {"expression": "5+3"},
                    },
                ],
                "finish_reason": "tool_use",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_response_with_thinking_block(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test response with thinking block from extended thinking mode."""
    response = client.messages.create(
        model="claude-3-7-sonnet-20250219",
        messages=[{"role": "user", "content": "Think step by step: what is 2+2?"}],
        max_tokens=2048,
        thinking={"type": "enabled", "budget_tokens": 1024},
    )

    assert isinstance(response, Message)
    assert any(block.type == "thinking" for block in response.content)
    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])

    assert span_data["attributes"]["gen_ai.input.messages"] == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "content": "Think step by step: what is 2+2?"}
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
                        "type": "thinking",
                        "data": {
                            "signature": "ErUBCkYICBgCIkBRI2Of9owrTC79xOGnjbz/GTGQD+DZi7kCajgUYmBgKKM94ACYu5wnX9DR8i7bNlMq5py/nSi1xQDYhFV5/iEAEgxa0sRUVc9psfEPDpgaDMwVbzqiA1fUy3w+7CIwLt7/6k3pe3WYkMW3R5fS+GBBsOTKzqyJITfb1McUHD5Ld4VynrunKgCVBudQq8RcKh2PiH4y5bN8qHKsuu3GcdwjmAFnoIdDKRx1ev8hvxgC",
                            "thinking": """\
This is a very simple arithmetic question, but I'll solve it step by step as requested.

Step 1: Identify the operation. We have addition, indicated by the "+" symbol.
Step 2: Identify the numbers. We have 2 and 2.
Step 3: Add the numbers. 2 + 2 = 4.

So the answer is 4.\
""",
                            "type": "thinking",
                        },
                    },
                    {
                        "type": "text",
                        "content": """\
To calculate 2+2, I'll think step by step:

Step 1: I need to add the numbers 2 and 2 together.
Step 2: Addition means combining the quantities represented by each number.
Step 3: If I have 2 of something and then get 2 more of that same thing, I'll have 4 total.
Step 4: Therefore, 2+2=4.

The answer is 4.\
""",
                    },
                ],
                "finish_reason": "end_turn",
            }
        ]
    )


@pytest.mark.vcr()
def test_anthropic_vision_with_image(
    client: Anthropic, span_exporter: InMemorySpanExporter
) -> None:
    """Test vision model with image URL to verify InputOtherPart handling."""
    response = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "What's in this image?"},
                    {
                        "type": "image",
                        "source": {
                            "type": "url",
                            "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/Gfp-wisconsin-madison-the-nature-boardwalk.jpg/2560px-Gfp-wisconsin-madison-the-nature-boardwalk.jpg",
                        },
                    },
                ],
            }
        ],
        max_tokens=200,
    )

    assert isinstance(response, Message)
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
                        "type": "image",
                        "data": {
                            "type": "image",
                            "source": {
                                "type": "url",
                                "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/Gfp-wisconsin-madison-the-nature-boardwalk.jpg/2560px-Gfp-wisconsin-madison-the-nature-boardwalk.jpg",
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
                        "content": "This is a beautiful nature landscape featuring a wooden boardwalk cutting through a lush green marshland or wetland area. The boardwalk extends into the distance, creating a perfect leading line through the tall grass and reeds. The sky is a vibrant blue with wispy white clouds stretching across it. In the background, there are trees and bushes along the horizon. The image has a peaceful, serene quality and appears to be taken during summer or late spring when the vegetation is at its most verdant. The wooden walkway appears to be well-maintained and provides a path for visitors to explore the natural area while protecting the delicate ecosystem beneath.",
                    }
                ],
                "finish_reason": "end_turn",
            }
        ]
    )


def test_anthropic_uninstrument_restores_original_methods() -> None:
    """Test that uninstrumentation restores original methods by checking wrapped state."""

    client = Anthropic(api_key="test")

    assert not isinstance(client.messages.create, FunctionWrapper)
    assert not isinstance(client.messages.stream, FunctionWrapper)

    instrument_anthropic(client)
    assert client_is_already_instrumented(client)
    assert isinstance(client.messages.create, FunctionWrapper)
    assert isinstance(client.messages.stream, FunctionWrapper)

    uninstrument_anthropic(client)
    assert not client_is_already_instrumented(client)
    assert not isinstance(client.messages.create, FunctionWrapper)
    assert not isinstance(client.messages.stream, FunctionWrapper)


def test_anthropic_uninstrument_cleans_up_registry() -> None:
    """Test that uninstrumentation cleans up the wrapped methods registry."""
    client = Anthropic(api_key="test")

    assert not hasattr(client, "__lilypad_wrapped_methods__")

    instrument_anthropic(client)
    assert hasattr(client, "__lilypad_wrapped_methods__")

    uninstrument_anthropic(client)
    assert not hasattr(client, "__lilypad_wrapped_methods__")


def test_anthropic_uninstrument_idempotent() -> None:
    """Test that repeated uninstrumentation is idempotent (no-op)."""
    client = Anthropic(api_key="test")

    instrument_anthropic(client)
    original_after_instrument = client.messages.create

    uninstrument_anthropic(client)
    first_uninstrument = client.messages.create

    uninstrument_anthropic(client)
    second_uninstrument = client.messages.create

    assert first_uninstrument is second_uninstrument
    assert first_uninstrument is not original_after_instrument


def test_anthropic_reinstrument_after_uninstrument() -> None:
    """Test that a client can be re-instrumented after uninstrumentation."""

    client = Anthropic(api_key="test")

    assert not isinstance(client.messages.create, FunctionWrapper)

    instrument_anthropic(client)
    assert isinstance(client.messages.create, FunctionWrapper)
    assert client_is_already_instrumented(client)

    uninstrument_anthropic(client)
    assert not isinstance(client.messages.create, FunctionWrapper)
    assert not client_is_already_instrumented(client)

    instrument_anthropic(client)
    assert isinstance(client.messages.create, FunctionWrapper)
    assert client_is_already_instrumented(client)


def test_anthropic_uninstrument_on_non_instrumented_client() -> None:
    """Test that uninstrumentation is safe on non-instrumented clients."""

    client = Anthropic(api_key="test")

    assert not isinstance(client.messages.create, FunctionWrapper)

    uninstrument_anthropic(client)

    assert not isinstance(client.messages.create, FunctionWrapper)
    assert not client_is_already_instrumented(client)


def test_anthropic_unwrap_methods_on_non_wrapped_client() -> None:
    """Test that _unwrap_methods handles clients without wrapped methods gracefully."""
    client = Anthropic(api_key="test")
    instrumentor = _AnthropicInstrumentor()

    instrumentor._unwrap_methods(client)

    assert not hasattr(client, "__lilypad_wrapped_methods__")
    assert not isinstance(client.messages.create, FunctionWrapper)


@pytest.mark.asyncio
async def test_async_anthropic_uninstrument_restores_original_methods() -> None:
    """Test that uninstrumentation restores original methods for async client."""

    client = AsyncAnthropic(api_key="test")

    assert not isinstance(client.messages.create, FunctionWrapper)
    assert not isinstance(client.messages.stream, FunctionWrapper)

    instrument_anthropic(client)
    assert client_is_already_instrumented(client)
    assert isinstance(client.messages.create, FunctionWrapper)
    assert isinstance(client.messages.stream, FunctionWrapper)

    uninstrument_anthropic(client)
    assert not client_is_already_instrumented(client)
    assert not isinstance(client.messages.create, FunctionWrapper)
    assert not isinstance(client.messages.stream, FunctionWrapper)


@pytest.mark.vcr()
def test_anthropic_no_spans_after_uninstrument(
    span_exporter: InMemorySpanExporter, anthropic_api_key: str
) -> None:
    """Test that uninstrumented client does not create spans."""
    client = Anthropic(api_key=anthropic_api_key)
    instrument_anthropic(client)

    response1 = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[{"role": "user", "content": "Hello"}],
        max_tokens=50,
    )
    assert isinstance(response1, Message)

    spans_before = len(span_exporter.get_finished_spans())
    assert spans_before == 1

    uninstrument_anthropic(client)

    response2 = client.messages.create(
        model="claude-3-haiku-20240307",
        messages=[{"role": "user", "content": "Hello again"}],
        max_tokens=50,
    )
    assert isinstance(response2, Message)

    spans_after = len(span_exporter.get_finished_spans())
    assert spans_after == 1
