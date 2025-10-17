"""The `AnthropicInstrumentor` implementation for instrumenting Anthropic clients."""

import logging
from typing import Iterable, Literal, TypeAlias
from typing_extensions import Required

from anthropic import (
    Anthropic,
    AnthropicBedrock,
    AnthropicVertex,
    AsyncAnthropic,
    AsyncAnthropicBedrock,
    AsyncAnthropicVertex,
)
from anthropic.types import (
    ContentBlock,
    ContentBlockParam,
    Message as AnthropicMessage,
    MessageParam,
    MessageStreamEvent,
    MetadataParam,
    ModelParam,
    TextBlockParam,
    ThinkingConfigParam,
    ToolChoiceParam,
    ToolUnionParam,
)

from . import _utils
from .base_instrumentor import BaseInstrumentor
from .types import (
    BaseKwargs,
    ChoiceDelta,
    FunctionCallDelta,
    GenAIRequestAttributes,
    GenAIResponseAttributes,
    InputMessage,
    InputMessagePart,
    InputOtherPart,
    InputTextPart,
    OutputMessage,
    OutputMessagePart,
    OutputOtherPart,
    OutputTextPart,
    SystemInstruction,
    ToolCallDelta,
    ToolCallPart,
    ToolCallResponsePart,
)

logger = logging.getLogger(__name__)


AnthropicClient: TypeAlias = (
    Anthropic
    | AnthropicBedrock
    | AnthropicVertex
    | AsyncAnthropic
    | AsyncAnthropicBedrock
    | AsyncAnthropicVertex
)


class _AnthropicKwargs(BaseKwargs, total=False):
    """TypedDict for Anthropic message creation parameters."""

    # REQUIRED
    max_tokens: Required[int]
    messages: Required[Iterable[MessageParam]]
    model: Required[ModelParam]

    # NOT REQUIRED
    metadata: MetadataParam
    service_tier: Literal["auto", "standard_only"]
    stop_sequences: list[str]
    stream: bool
    system: str | Iterable[TextBlockParam]
    temperature: float
    thinking: ThinkingConfigParam
    tool_choice: ToolChoiceParam
    tools: Iterable[ToolUnionParam]
    top_k: int
    top_p: float


def _process_system_instructions(
    system_content: str | Iterable[TextBlockParam],
) -> list[SystemInstruction]:
    """Returns system instructions from Anthropic system content."""
    if isinstance(system_content, str):
        return [SystemInstruction(type="text", content=system_content)]

    return [
        SystemInstruction(type="text", content=block.get("text", ""))
        for block in system_content
    ]


def _process_content(
    content: str | Iterable[ContentBlock | ContentBlockParam],
) -> list[InputMessagePart]:
    """Returns the list of input message parts from processing the content."""
    if isinstance(content, str):
        return [InputTextPart(type="text", content=content)]

    parts: list[InputMessagePart] = []

    for block in content:
        if not isinstance(block, dict):
            if block.type == "text":
                parts.append(
                    InputTextPart(
                        type="text",
                        content=block.text,
                    )
                )
            elif block.type == "tool_use":
                parts.append(
                    ToolCallPart(
                        type="tool_call",
                        id=block.id,
                        name=block.name,
                        arguments=block.input if isinstance(block.input, dict) else {},
                    )
                )
            elif block.type:
                block_data = block.model_dump()
                parts.append(InputOtherPart(type=block.type, data=block_data))
        else:
            block_type = block["type"]
            if block_type == "text":
                parts.append(
                    InputTextPart(
                        type="text",
                        content=block.get("text", ""),
                    )
                )
            elif block_type == "tool_use":
                tool_input = block.get("input", {})
                parts.append(
                    ToolCallPart(
                        type="tool_call",
                        id=block.get("id", ""),
                        name=block.get("name", ""),
                        arguments=tool_input if isinstance(tool_input, dict) else {},
                    )
                )
            elif block_type == "tool_result":
                tool_use_id = block.get("tool_use_id", "")
                tool_content = block.get("content", "")

                if isinstance(tool_content, str):
                    parts.append(
                        ToolCallResponsePart(
                            type="tool_call_response",
                            id=tool_use_id,
                            result=tool_content,
                        )
                    )
                elif isinstance(tool_content, list):
                    for content_block in tool_content:
                        if content_block.get("type") == "text":
                            parts.append(
                                ToolCallResponsePart(
                                    type="tool_call_response",
                                    id=tool_use_id,
                                    result=content_block.get("text", ""),
                                )
                            )
            else:
                parts.append(InputOtherPart(type=block_type, data=block))

    return parts


def _process_messages(
    kwargs: _AnthropicKwargs,
) -> tuple[list[SystemInstruction], list[InputMessage]]:
    """Returns system instructions and input messages from Anthropic kwargs."""
    system_instructions: list[SystemInstruction] = []
    input_messages: list[InputMessage] = []

    if system_content := kwargs.get("system"):
        system_instructions = _process_system_instructions(system_content)

    for message in kwargs.get("messages", []):
        content = message.get("content")
        parts = _process_content(content)
        match message.get("role"):
            case "user":
                input_messages.append(InputMessage(role="user", parts=parts))
            case "assistant":
                input_messages.append(InputMessage(role="assistant", parts=parts))

    return system_instructions, input_messages


class _AnthropicInstrumentor(
    BaseInstrumentor[
        AnthropicClient,
        _AnthropicKwargs,
        AnthropicMessage,
        MessageStreamEvent,
    ]
):
    """Anthropic client instrumentor for telemetry and tracing."""

    @staticmethod
    def _process_request(
        kwargs: _AnthropicKwargs,
        client: AnthropicClient,
    ) -> GenAIRequestAttributes:
        """Returns request attributes extracted from Anthropic message kwargs."""
        system_instructions, input_messages = _process_messages(kwargs)

        return GenAIRequestAttributes(
            GEN_AI_PROVIDER_NAME="anthropic",
            SERVER_ADDRESS=client._client.base_url.host,
            SERVER_PORT=client._client.base_url.port,
            GEN_AI_REQUEST_MODEL=kwargs.get("model"),
            GEN_AI_REQUEST_TEMPERATURE=kwargs.get("temperature"),
            GEN_AI_REQUEST_TOP_P=kwargs.get("top_p"),
            GEN_AI_REQUEST_TOP_K=kwargs.get("top_k"),
            GEN_AI_REQUEST_MAX_TOKENS=kwargs.get("max_tokens"),
            GEN_AI_REQUEST_STOP_SEQUENCES=kwargs.get("stop_sequences"),
            GEN_AI_SYSTEM_INSTRUCTIONS=system_instructions or None,
            GEN_AI_INPUT_MESSAGES=input_messages or None,
        )

    @staticmethod
    def _process_response(
        response: AnthropicMessage,
    ) -> GenAIResponseAttributes:
        """Returns response attributes with output messages from Anthropic response."""
        parts: list[OutputMessagePart] = []

        for block in response.content:
            if block.type == "text":
                parts.append(
                    OutputTextPart(
                        type="text",
                        content=block.text,
                    )
                )
            elif block.type == "tool_use":
                parts.append(
                    ToolCallPart(
                        type="tool_call",
                        id=block.id,
                        name=block.name,
                        arguments=block.input if isinstance(block.input, dict) else {},
                    )
                )
            elif block.type:
                block_data = block.model_dump()
                parts.append(OutputOtherPart(type=block.type, data=block_data))

        output_message = OutputMessage(
            role="assistant",
            parts=parts,
            finish_reason=response.stop_reason,
        )

        finish_reasons = [response.stop_reason] if response.stop_reason else None
        response_attributes = GenAIResponseAttributes(
            GEN_AI_RESPONSE_ID=response.id,
            GEN_AI_RESPONSE_MODEL=response.model,
            GEN_AI_RESPONSE_FINISH_REASONS=finish_reasons,
            GEN_AI_USAGE_INPUT_TOKENS=response.usage.input_tokens,
            GEN_AI_USAGE_OUTPUT_TOKENS=response.usage.output_tokens,
            GEN_AI_OUTPUT_MESSAGES=[output_message],
        )

        return response_attributes

    @staticmethod
    def _process_chunk(
        chunk: MessageStreamEvent,
    ) -> tuple[GenAIResponseAttributes, list[ChoiceDelta]]:
        """Returns response attributes and choice deltas from Anthropic streaming chunk."""
        response_attributes = GenAIResponseAttributes()
        choice_delta = ChoiceDelta(
            index=0,
            content=None,
            tool_calls=None,
            finish_reason=None,
        )

        if chunk.type == "message_start":
            response_attributes.GEN_AI_RESPONSE_ID = chunk.message.id
            response_attributes.GEN_AI_RESPONSE_MODEL = chunk.message.model
        elif chunk.type == "message_delta":
            if chunk.delta.stop_reason:
                response_attributes.GEN_AI_RESPONSE_FINISH_REASONS = [
                    chunk.delta.stop_reason
                ]
                choice_delta.finish_reason = chunk.delta.stop_reason
            if chunk.usage.input_tokens is not None:
                response_attributes.GEN_AI_USAGE_INPUT_TOKENS = chunk.usage.input_tokens
            if chunk.usage.output_tokens is not None:
                response_attributes.GEN_AI_USAGE_OUTPUT_TOKENS = (
                    chunk.usage.output_tokens
                )
        elif chunk.type == "content_block_start":
            if chunk.content_block.type == "tool_use":
                choice_delta.tool_calls = [
                    ToolCallDelta(
                        id=chunk.content_block.id,
                        type="function",
                        function=FunctionCallDelta(
                            name=chunk.content_block.name, arguments=None
                        ),
                        index=chunk.index,
                    )
                ]
        elif chunk.type == "content_block_delta":
            if chunk.delta.type == "text_delta":
                choice_delta.content = chunk.delta.text
            elif chunk.delta.type == "input_json_delta":
                choice_delta.tool_calls = [
                    ToolCallDelta(
                        id=None,
                        type="function",
                        function=FunctionCallDelta(
                            name=None,
                            arguments=chunk.delta.partial_json,
                        ),
                        index=chunk.index,
                    )
                ]

        return response_attributes, [choice_delta]


def instrument_anthropic(
    client: AnthropicClient,
) -> None:
    """Instruments an Anthropic client for telemetry collection."""
    if _utils.client_is_already_instrumented(client):
        return

    instrumentor = _AnthropicInstrumentor()

    if isinstance(client, Anthropic | AnthropicBedrock | AnthropicVertex):
        instrumentor.instrument_generate(client.messages.create, client)
        instrumentor.instrument_generate(client.messages.stream, client)
    else:
        instrumentor.instrument_async_generate(client.messages.create, client)
        instrumentor.instrument_generate(client.messages.stream, client)

    _utils.mark_client_as_instrumented(client)


def uninstrument_anthropic(
    client: AnthropicClient,
) -> None:
    """Removes instrumentation from an Anthropic client.

    This function restores the client's original methods and clears instrumentation flags.
    It is safe to call on non-instrumented clients (no-op).

    Args:
        client: The Anthropic client instance to uninstrument
    """
    if not _utils.client_is_already_instrumented(client):
        return

    instrumentor = _AnthropicInstrumentor()
    instrumentor._unwrap_methods(client)
    _utils.unmark_client_as_instrumented(client)
