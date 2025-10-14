"""The `OpenAIInstrumentor` implementation for instrumenting OpenAI clients."""

import json
from typing import Iterable, Literal, TypeAlias, TypeVar, cast
from typing_extensions import Required

from openai import AsyncAzureOpenAI, AsyncOpenAI, AzureOpenAI, OpenAI
from openai._types import NOT_GIVEN, NotGiven
from openai.types import ChatModel
from openai.types.chat import (
    ChatCompletion,
    ChatCompletionAudioParam,
    ChatCompletionChunk,
    ChatCompletionContentPartParam,
    ChatCompletionContentPartRefusalParam,
    ChatCompletionContentPartTextParam,
    ChatCompletionMessageParam,
    ChatCompletionMessageToolCall,
    ChatCompletionMessageToolCallParam,
    ChatCompletionPredictionContentParam,
    ChatCompletionStreamOptionsParam,
    ChatCompletionToolChoiceOptionParam,
    ChatCompletionToolParam,
    ParsedChatCompletion,
)
from openai.types.chat.completion_create_params import (
    Function,
    FunctionCall,
    ResponseFormat,
    WebSearchOptions,
)
from openai.types.shared_params import Metadata, ReasoningEffort

from . import _utils
from .base_instrumentor import BaseInstrumentor
from .types import (
    BaseKwargs,
    ChoiceDelta,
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
    ToolCallPart,
    ToolCallResponsePart,
)

OpenAIClient: TypeAlias = OpenAI | AsyncOpenAI | AsyncAzureOpenAI | AzureOpenAI

T = TypeVar("T")


# @overload
# def _filter_not_given(value: NotGiven) -> None: ...


# @overload
# def _filter_not_given(value: None) -> None: ...


# @overload
# def _filter_not_given(value: T) -> T: ...


def _filter_not_given(value: T | NotGiven | None) -> T | None:
    """Returns None if value is NOT_GIVEN, otherwise returns the value unchanged."""
    if value is NOT_GIVEN:
        return None
    return cast(T | None, value)


class _OpenAIKwargs(BaseKwargs, total=False):
    """TypedDict for OpenAI chat completion parameters."""

    # REQUIRED
    messages: Required[Iterable[ChatCompletionMessageParam]]
    model: Required[ChatModel | str]

    # NOT REQUIRED
    audio: ChatCompletionAudioParam | NotGiven | None
    frequency_penalty: float | NotGiven | None
    function_call: FunctionCall | NotGiven | None
    functions: Iterable[Function] | NotGiven | None
    logit_bias: dict[str, int] | NotGiven | None
    logprobs: bool | None
    max_completion_tokens: int | NotGiven | None
    max_tokens: int | NotGiven | None
    metadata: Metadata | NotGiven | None
    modalities: list[Literal["text", "audio"]] | NotGiven | None
    n: int | NotGiven | None
    parallel_tool_calls: bool | NotGiven | None
    prediction: ChatCompletionPredictionContentParam | NotGiven | None
    presence_penalty: float | NotGiven | None
    prompt_cache_key: str | NotGiven | None
    reasoning_effort: ReasoningEffort | NotGiven | None
    response_format: ResponseFormat | NotGiven | None
    safety_identifier: str | NotGiven | None
    seed: int | NotGiven | None
    service_tier: (
        Literal["auto", "default", "flex", "scale", "priority"] | NotGiven | None
    )
    stop: str | list[str] | NotGiven | None
    store: bool | NotGiven | None
    stream: bool | NotGiven | None
    stream_options: ChatCompletionStreamOptionsParam | NotGiven | None
    temperature: float | NotGiven | None
    tool_choice: ChatCompletionToolChoiceOptionParam | NotGiven | None
    tools: Iterable[ChatCompletionToolParam] | NotGiven | None
    top_logprobs: int | NotGiven | None
    top_p: float | NotGiven | None
    user: str | NotGiven | None
    web_search_options: WebSearchOptions | NotGiven | None


def _process_system_message_content(
    content: str | Iterable[ChatCompletionContentPartTextParam],
) -> list[SystemInstruction]:
    """Returns system instructions from OpenAI system message content."""
    if isinstance(content, str):
        return [SystemInstruction(type="text", content=content)]

    return [
        SystemInstruction(type="text", content=part.get("text", ""))
        for part in content
        if isinstance(part, dict) and part.get("type") == "text"
    ]


def _process_text_content(
    content: str
    | Iterable[ChatCompletionContentPartParam | ChatCompletionContentPartRefusalParam],
) -> list[InputMessagePart]:
    """Returns the list of input message parts processed from content."""
    if isinstance(content, str):
        return [InputTextPart(type="text", content=content)]

    return [
        InputTextPart(
            type="text",
            content=part.get("text", ""),
        )
        if part_type == "text"
        else InputOtherPart(type=part_type, data=part)
        for part in content
        if (part_type := part.get("type"))
    ]


def _parse_tool_call_arguments(arguments: str) -> dict | str:
    """Returns parsed JSON arguments or the original string if parsing fails."""
    try:
        return json.loads(arguments)
    except (json.JSONDecodeError, TypeError):
        return arguments


def _process_tool_calls(
    tool_calls: Iterable[
        ChatCompletionMessageToolCallParam | ChatCompletionMessageToolCall
    ],
) -> list[ToolCallPart]:
    """Returns tool call parts from OpenAI tool calls."""
    parts: list[ToolCallPart] = []

    for tool_call in tool_calls:
        if isinstance(tool_call, dict):
            parts.append(
                ToolCallPart(
                    type="tool_call",
                    id=tool_call["id"],
                    name=tool_call["function"]["name"],
                    arguments=_parse_tool_call_arguments(
                        tool_call["function"]["arguments"]
                    ),
                )
            )
        else:
            parts.append(
                ToolCallPart(
                    type="tool_call",
                    id=tool_call.id,
                    name=tool_call.function.name,
                    arguments=_parse_tool_call_arguments(tool_call.function.arguments),
                ),
            )

    return parts


def _process_tool_message_content(
    content: str | Iterable[ChatCompletionContentPartTextParam],
    tool_call_id: str,
) -> list[InputMessagePart]:
    """Returns tool call response parts from OpenAI tool message content."""
    if isinstance(content, str):
        return [
            ToolCallResponsePart(
                type="tool_call_response",
                id=tool_call_id,
                result=content,
            )
        ]

    return [
        ToolCallResponsePart(
            type="tool_call_response",
            id=tool_call_id,
            result=part.get("text", ""),
        )
        for part in content
        if isinstance(part, dict) and part.get("type") == "text"
    ]


def _process_messages(
    kwargs: _OpenAIKwargs,
) -> tuple[list[SystemInstruction], list[InputMessage]]:
    """Returns system instructions and input messages in OpenTelemetry format."""
    system_instructions: list[SystemInstruction] = []
    input_messages: list[InputMessage] = []

    for message in kwargs.get("messages", []):
        match message["role"]:
            case "system":
                system_instructions.extend(
                    _process_system_message_content(message["content"])
                )

            case "user":
                parts = _process_text_content(message["content"])
                input_messages.append(InputMessage(role="user", parts=parts))

            case "assistant":
                parts: list[InputMessagePart] = []
                if content := message.get("content"):
                    parts.extend(_process_text_content(content))
                if tool_calls := message.get("tool_calls"):
                    parts.extend(_process_tool_calls(tool_calls))
                input_messages.append(InputMessage(role="assistant", parts=parts))

            case "tool":
                content = message["content"]
                parts = _process_tool_message_content(
                    message["content"], message.get("tool_call_id", "")
                )
                input_messages.append(InputMessage(role="tool", parts=parts))

    return system_instructions, input_messages


class _OpenAIInstrumentor(
    BaseInstrumentor[
        OpenAIClient,
        _OpenAIKwargs,
        ChatCompletion | ParsedChatCompletion,
        ChatCompletionChunk,
    ]
):
    """OpenAI client instrumentor for telemetry and tracing."""

    @staticmethod
    def _process_request(
        kwargs: _OpenAIKwargs,
        client: OpenAIClient,
    ) -> GenAIRequestAttributes:
        """Returns request attributes extracted from OpenAI chat completion kwargs."""
        stop_sequences = _filter_not_given(kwargs.get("stop"))
        if isinstance(stop_sequences, str):
            stop_sequences = [stop_sequences]
        response_format = _filter_not_given(kwargs.get("response_format"))
        if response_format:
            response_format = (
                response_format.get("type")
                if isinstance(response_format, dict)
                else response_format.__name__
            )
        service_tier = _filter_not_given(kwargs.get("service_tier"))
        if service_tier == "auto":
            service_tier = None

        system_instructions, input_messages = _process_messages(kwargs)

        return GenAIRequestAttributes(
            GEN_AI_PROVIDER_NAME="openai",
            SERVER_ADDRESS=client._client.base_url.host,
            SERVER_PORT=client._client.base_url.port,
            GEN_AI_REQUEST_MODEL=kwargs.get("model"),
            GEN_AI_REQUEST_TEMPERATURE=_filter_not_given(kwargs.get("temperature")),
            GEN_AI_REQUEST_TOP_P=_filter_not_given(kwargs.get("top_p")),
            GEN_AI_REQUEST_MAX_TOKENS=_filter_not_given(kwargs.get("max_tokens")),
            GEN_AI_REQUEST_PRESENCE_PENALTY=_filter_not_given(
                kwargs.get("presence_penalty")
            ),
            GEN_AI_REQUEST_FREQUENCY_PENALTY=_filter_not_given(
                kwargs.get("frequency_penalty")
            ),
            GEN_AI_REQUEST_STOP_SEQUENCES=stop_sequences,
            GEN_AI_OPENAI_REQUEST_RESPONSE_FORMAT=response_format,
            GEN_AI_OPENAI_REQUEST_SEED=_filter_not_given(kwargs.get("seed")),
            GEN_AI_OPENAI_REQUEST_SERVICE_TIER=service_tier,
            GEN_AI_SYSTEM_INSTRUCTIONS=system_instructions or None,
            GEN_AI_INPUT_MESSAGES=input_messages or None,
        )

    @staticmethod
    def _process_response(
        response: ChatCompletion | ParsedChatCompletion,
    ) -> GenAIResponseAttributes:
        """Returns response attributes with output messages from OpenAI response."""
        output_messages: list[OutputMessage] = []
        finish_reasons: list[str] = []

        for choice in response.choices:
            finish_reasons.append(choice.finish_reason)

            parts: list[OutputMessagePart] = []
            content: str | list | None = choice.message.content
            if content:
                if isinstance(content, str):
                    parts.append(
                        OutputTextPart(
                            type="text",
                            content=content,
                        )
                    )
                elif isinstance(content, list):
                    parts.extend(
                        [
                            OutputTextPart(
                                type="text",
                                content=part.get("text"),
                            )
                            if (part_type := part.get("type")) == "text"
                            else OutputOtherPart(type=part_type, data=part)
                            for part in content
                        ]
                    )

            if tool_calls := choice.message.tool_calls:
                parts.extend(_process_tool_calls(tool_calls))

            output_messages.append(
                OutputMessage(
                    role="assistant",
                    parts=parts,
                    finish_reason=choice.finish_reason,
                )
            )

        input_tokens, output_tokens = None, None
        if response.usage:
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens

        response_attributes = GenAIResponseAttributes(
            GEN_AI_RESPONSE_ID=response.id,
            GEN_AI_RESPONSE_MODEL=response.model,
            GEN_AI_RESPONSE_FINISH_REASONS=finish_reasons or None,
            GEN_AI_OPENAI_RESPONSE_SERVICE_TIER=response.service_tier,
            GEN_AI_USAGE_INPUT_TOKENS=input_tokens,
            GEN_AI_USAGE_OUTPUT_TOKENS=output_tokens,
            GEN_AI_OUTPUT_MESSAGES=output_messages,
        )

        return response_attributes

    @staticmethod
    def _process_chunk(
        chunk: ChatCompletionChunk,
    ) -> tuple[GenAIResponseAttributes, list[ChoiceDelta]]:
        """Returns response attributes and choice deltas from OpenAI streaming chunk."""
        response_attributes = GenAIResponseAttributes()
        choice_deltas: list[ChoiceDelta] = []
        response_attributes.GEN_AI_RESPONSE_ID = chunk.id
        response_attributes.GEN_AI_RESPONSE_MODEL = chunk.model
        response_attributes.GEN_AI_OPENAI_RESPONSE_SERVICE_TIER = chunk.service_tier
        if chunk.usage:
            response_attributes.GEN_AI_USAGE_INPUT_TOKENS = chunk.usage.prompt_tokens
            response_attributes.GEN_AI_USAGE_OUTPUT_TOKENS = (
                chunk.usage.completion_tokens
            )

        finish_reasons = []
        for choice in chunk.choices:
            if choice.finish_reason:
                finish_reasons.append(choice.finish_reason)
            choice_deltas.append(
                ChoiceDelta(
                    index=choice.index,
                    content=choice.delta.content,
                    tool_calls=choice.delta.tool_calls,
                    finish_reason=choice.finish_reason,
                )
            )

        response_attributes.GEN_AI_RESPONSE_FINISH_REASONS = finish_reasons

        return response_attributes, choice_deltas


def instrument_openai(
    client: OpenAIClient,
) -> None:
    """Instruments an OpenAI client for telemetry collection."""
    if _utils.client_is_already_instrumented(client):
        return

    instrumentor = _OpenAIInstrumentor()

    if isinstance(client, OpenAI | AzureOpenAI):
        instrumentor.instrument_generate(client.chat.completions.create, client)
        instrumentor.instrument_generate(client.chat.completions.parse, client)
        # NOTE: we don't actually need to instrument `.stream` as it uses `.create` with
        # `stream=True` under the hood, which we've already instrumented
        # instrumentor.instrument_generate(client.chat.completions.stream)
    else:
        instrumentor.instrument_async_generate(client.chat.completions.create, client)
        instrumentor.instrument_async_generate(client.chat.completions.parse, client)
        # NOTE: we don't actually need to instrument `.stream` as it uses `.create` with
        # `stream=True` under the hood, which we've already instrumented
        # instrumentor.instrument_generate(client.chat.completions.stream)

    _utils.mark_client_as_instrumented(client)


def uninstrument_openai(
    client: OpenAIClient,
) -> None:
    """Removes instrumentation from an OpenAI client.

    This function restores the client's original methods and clears instrumentation flags.
    It is safe to call on non-instrumented clients (no-op).

    Args:
        client: The OpenAI client instance to uninstrument
    """
    if not _utils.client_is_already_instrumented(client):
        return

    instrumentor = _OpenAIInstrumentor()
    instrumentor._unwrap_methods(client)
    _utils.unmark_client_as_instrumented(client)
