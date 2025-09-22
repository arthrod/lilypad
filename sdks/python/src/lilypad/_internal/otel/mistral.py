"""The `MistralInstrumentor` implementation for instrumenting Mistral clients."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TypeAlias, TypeVar, cast
from urllib.parse import urlparse

from mistralai import Mistral
from mistralai.models.chatcompletionrequest import (
    Messages,
    MessagesTypedDict,
    Stop,
)
from mistralai.models.chatcompletionresponse import ChatCompletionResponse
from mistralai.models.chatcompletionstreamrequest import (
    ChatCompletionStreamRequestMessages,
    ChatCompletionStreamRequestMessagesTypedDict,
)
from mistralai.models.completionevent import CompletionEvent
from mistralai.models.toolcall import ToolCall as MistralToolCall
from mistralai.types import UNSET, UNSET_SENTINEL
from mistralai.utils.eventstreaming import EventStreamAsync
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes
from pydantic import BaseModel
from typing_extensions import Required

from mistralai.extra.struct_chat import ParsedChatCompletionResponse

from ..utils import json_dumps

from . import _utils
from .base_instrumentor import BaseInstrumentor
from .types import (
    AssistantMessageEvent,
    BaseKwargs,
    ChoiceDelta,
    ChoiceEvent,
    FunctionCall,
    FunctionCallDelta,
    GenAIRequestAttributes,
    GenAIResponseAttributes,
    Message,
    MessageEvent,
    SystemMessageEvent,
    ToolCall,
    ToolCallDelta,
    ToolMessageEvent,
    UserMessageEvent,
)

from lilypad._internal.types import Jsonable

_MISTRAL_SYSTEM = gen_ai_attributes.GenAiSystemValues.MISTRAL_AI.value

MistralMessage: TypeAlias = (
    Messages
    | MessagesTypedDict
    | ChatCompletionStreamRequestMessages
    | ChatCompletionStreamRequestMessagesTypedDict
)

MistralResponse: TypeAlias = (
    ChatCompletionResponse | ParsedChatCompletionResponse[BaseModel]
)
ToolCallPayload: TypeAlias = Sequence[MistralToolCall | dict[str, Jsonable]]

T = TypeVar("T")


class _MistralKwargs(BaseKwargs, total=False):
    """TypedDict for Mistral chat completion parameters."""

    model: Required[str]
    messages: Required[Sequence[MistralMessage]]
    temperature: float | None
    top_p: float | None
    max_tokens: int | None
    stop: Stop | None
    presence_penalty: float | None
    frequency_penalty: float | None
    server_url: str | None


def _coerce_optional(value: T | None) -> T | None:
    """Returns None when encountering Mistral sentinel values."""
    if value is None:
        return None
    if value is UNSET or value == UNSET_SENTINEL:
        return None
    return value


def _normalize_stop_sequences(stop: Stop | None) -> list[str] | None:
    """Returns normalized stop sequences from Mistral parameters."""
    normalized = _coerce_optional(stop)
    if normalized is None:
        return None
    if isinstance(normalized, str):
        return [normalized]
    if isinstance(normalized, Sequence):
        return [str(item) for item in normalized]
    return None


def _to_dict(value: BaseModel | Mapping[str, Jsonable]) -> dict[str, Jsonable]:
    """Returns a dictionary representation of a Mistral model."""
    if isinstance(value, BaseModel):
        return cast(dict[str, Jsonable], value.model_dump())
    if isinstance(value, Mapping):
        return dict(value)
    raise TypeError("Unsupported value type for _to_dict")


def _stringify_arguments(arguments: Jsonable | None) -> str:
    """Returns serialized tool call arguments."""
    if isinstance(arguments, str):
        return arguments
    if arguments is None:
        return ""
    return json_dumps(arguments)


def _stringify_content(
    content: Jsonable
    | BaseModel
    | Sequence[BaseModel | dict[str, Jsonable] | str]
    | None,
) -> str | None:
    """Returns flattened textual content for telemetry."""
    if content is None:
        return None
    if isinstance(content, str):
        return content
    if isinstance(content, BaseModel) or isinstance(content, dict):
        chunk = _to_dict(content)
        chunk_type = chunk.get("type")
        chunk_text = chunk.get("text")
        if isinstance(chunk_text, str) and (
            chunk_type in {"text", "thinking"} or chunk_type is None
        ):
            return chunk_text
        return json_dumps(chunk)
    if not isinstance(content, Sequence) or isinstance(
        content, (str, bytes, bytearray)
    ):
        return json_dumps(content)
    text_parts: list[str] = []
    other_chunks: list[dict[str, Jsonable]] = []
    for item in content:
        if isinstance(item, str):
            text_parts.append(item)
            continue
        if isinstance(item, BaseModel) or isinstance(item, dict):
            chunk = _to_dict(item)
            chunk_type = chunk.get("type")
            chunk_text = chunk.get("text")
            if isinstance(chunk_text, str) and (
                chunk_type in {"text", "thinking"} or chunk_type is None
            ):
                text_parts.append(chunk_text)
            else:
                other_chunks.append(chunk)
            continue
        text_parts.append(json_dumps(item))
    flattened = "".join(text_parts).strip()
    if other_chunks:
        serialized = json_dumps(other_chunks)
        if flattened:
            return f"{flattened}\n{serialized}"
        return serialized
    return flattened or None


def _convert_tool_calls(
    tool_calls: ToolCallPayload | None,
) -> list[ToolCall] | None:
    """Returns tool calls converted to telemetry-friendly format."""
    if not tool_calls:
        return None
    converted: list[ToolCall] = []
    for tool_call in tool_calls:
        tool_call_dict = _to_dict(tool_call)
        function_value = tool_call_dict.get("function")
        if not isinstance(function_value, dict):
            continue
        function_dict = _to_dict(function_value)
        name = function_dict.get("name")
        arguments = function_dict.get("arguments")
        tool_call_id = tool_call_dict.get("id")
        if not isinstance(tool_call_id, str):
            tool_call_id = ""
        if not isinstance(name, str):
            name = ""
        converted.append(
            ToolCall(
                id=tool_call_id,
                type="function",
                function=FunctionCall(
                    name=name,
                    arguments=_stringify_arguments(arguments),
                ),
            )
        )
    return converted


def _convert_tool_call_deltas(
    tool_calls: ToolCallPayload | None,
) -> list[ToolCallDelta] | None:
    """Returns tool call deltas for streaming telemetry."""
    if not tool_calls:
        return None
    deltas: list[ToolCallDelta] = []
    for tool_call in tool_calls:
        tool_call_dict = _to_dict(tool_call)
        function_value = tool_call_dict.get("function")
        if not isinstance(function_value, dict):
            continue
        function_dict = _to_dict(function_value)
        name = function_dict.get("name")
        arguments = function_dict.get("arguments")
        arguments_text = _stringify_arguments(arguments)
        tool_call_id = tool_call_dict.get("id")
        if not isinstance(tool_call_id, str):
            tool_call_id = None
        index_value = tool_call_dict.get("index")
        if not isinstance(index_value, int):
            index_value = None
        if not isinstance(name, str):
            name = None
        deltas.append(
            ToolCallDelta(
                id=tool_call_id,
                type="function",
                function=FunctionCallDelta(
                    name=name,
                    arguments=arguments_text or None,
                ),
                index=index_value,
            )
        )
    return deltas


def _message_to_dict(message: MistralMessage) -> dict[str, Jsonable]:
    """Returns a dictionary representation of a message input."""
    if isinstance(message, BaseModel):
        return cast(dict[str, Jsonable], message.model_dump())
    return cast(dict[str, Jsonable], message)


class _MistralInstrumentor(
    BaseInstrumentor[Mistral, _MistralKwargs, MistralResponse, CompletionEvent]
):
    """Mistral client instrumentor for telemetry and tracing."""

    @staticmethod
    def _get_request_attributes(
        kwargs: _MistralKwargs,
        client: Mistral,
    ) -> GenAIRequestAttributes:
        """Returns request attributes extracted from Mistral chat kwargs."""
        stop_sequences = _normalize_stop_sequences(kwargs.get("stop"))
        server_url = (
            kwargs.get("server_url") or client.sdk_configuration.get_server_details()[0]
        )
        parsed = urlparse(server_url or "")
        request_attributes = GenAIRequestAttributes(
            GEN_AI_SYSTEM=_MISTRAL_SYSTEM,
            SERVER_ADDRESS=parsed.hostname,
            SERVER_PORT=parsed.port,
            GEN_AI_REQUEST_MODEL=kwargs.get("model"),
            GEN_AI_REQUEST_TEMPERATURE=_coerce_optional(kwargs.get("temperature")),
            GEN_AI_REQUEST_TOP_P=_coerce_optional(kwargs.get("top_p")),
            GEN_AI_REQUEST_MAX_TOKENS=_coerce_optional(kwargs.get("max_tokens")),
            GEN_AI_REQUEST_PRESENCE_PENALTY=_coerce_optional(
                kwargs.get("presence_penalty")
            ),
            GEN_AI_REQUEST_FREQUENCY_PENALTY=_coerce_optional(
                kwargs.get("frequency_penalty")
            ),
            GEN_AI_REQUEST_STOP_SEQUENCES=stop_sequences,
        )
        return request_attributes

    @staticmethod
    def _process_messages(kwargs: _MistralKwargs) -> list[MessageEvent]:
        """Returns standardized message events converted from Mistral messages."""
        message_events: list[MessageEvent] = []
        for raw_message in kwargs.get("messages", []):
            message = _message_to_dict(raw_message)
            role = message.get("role") if isinstance(message.get("role"), str) else ""
            content = _stringify_content(message.get("content"))
            match role:
                case "system":
                    message_events.append(
                        SystemMessageEvent(system=_MISTRAL_SYSTEM, content=content)
                    )
                case "user":
                    message_events.append(
                        UserMessageEvent(system=_MISTRAL_SYSTEM, content=content)
                    )
                case "assistant":
                    tool_calls_value = message.get("tool_calls")
                    tool_calls_payload = (
                        cast(ToolCallPayload, tool_calls_value)
                        if isinstance(tool_calls_value, list)
                        else None
                    )
                    tool_calls = _convert_tool_calls(tool_calls_payload)
                    message_events.append(
                        AssistantMessageEvent(
                            system=_MISTRAL_SYSTEM,
                            content=content,
                            tool_calls=tool_calls,
                        )
                    )
                case "tool":
                    tool_call_id = message.get("tool_call_id")
                    tool_name = message.get("name")
                    message_events.append(
                        ToolMessageEvent(
                            system=_MISTRAL_SYSTEM,
                            content=content,
                            id=tool_call_id
                            if isinstance(tool_call_id, str)
                            else tool_name
                            if isinstance(tool_name, str)
                            else None,
                        )
                    )
        return message_events

    @staticmethod
    def _process_response(
        response: MistralResponse,
    ) -> tuple[list[ChoiceEvent], GenAIResponseAttributes]:
        """Returns choice events and response attributes from a Mistral response."""
        response_attributes = GenAIResponseAttributes(
            GEN_AI_RESPONSE_ID=response.id,
            GEN_AI_RESPONSE_MODEL=response.model,
        )
        if response.usage:
            response_attributes.GEN_AI_USAGE_INPUT_TOKENS = response.usage.prompt_tokens
            response_attributes.GEN_AI_USAGE_OUTPUT_TOKENS = (
                response.usage.completion_tokens
            )
        choice_events: list[ChoiceEvent] = []
        finish_reasons: list[str] = []
        for choice in response.choices or []:
            raw_finish_reason = choice.finish_reason
            if isinstance(raw_finish_reason, str):
                finish_reasons.append(raw_finish_reason)
            message: Message = {"role": "assistant"}
            tool_calls = None
            if choice.message:
                message_dict = _to_dict(choice.message)
                content = _stringify_content(message_dict.get("content"))
                if content:
                    message["content"] = content
                tool_calls_value = message_dict.get("tool_calls")
                tool_calls_payload = (
                    cast(ToolCallPayload, tool_calls_value)
                    if isinstance(tool_calls_value, list)
                    else None
                )
                tool_calls = _convert_tool_calls(tool_calls_payload)
            choice_events.append(
                ChoiceEvent(
                    system=_MISTRAL_SYSTEM,
                    index=choice.index,
                    message=message,
                    finish_reason=raw_finish_reason
                    if isinstance(raw_finish_reason, str)
                    else None,
                    tool_calls=tool_calls,
                )
            )
        if finish_reasons:
            response_attributes.GEN_AI_RESPONSE_FINISH_REASONS = finish_reasons
        return choice_events, response_attributes

    @staticmethod
    def _process_chunk(
        chunk: CompletionEvent,
    ) -> tuple[GenAIResponseAttributes, list[ChoiceDelta]]:
        """Returns response attributes and choice deltas from Mistral streaming chunks."""
        completion = chunk.data
        response_attributes = GenAIResponseAttributes(
            GEN_AI_RESPONSE_ID=completion.id,
            GEN_AI_RESPONSE_MODEL=completion.model,
        )
        if completion.usage:
            response_attributes.GEN_AI_USAGE_INPUT_TOKENS = (
                completion.usage.prompt_tokens
            )
            response_attributes.GEN_AI_USAGE_OUTPUT_TOKENS = (
                completion.usage.completion_tokens
            )
        choice_deltas: list[ChoiceDelta] = []
        finish_reasons: list[str] = []
        for choice in completion.choices:
            raw_finish_reason = choice.finish_reason
            if isinstance(raw_finish_reason, str):
                finish_reasons.append(raw_finish_reason)
            delta_dict = choice.delta.model_dump()
            delta_value = delta_dict.get("tool_calls")
            tool_calls_payload = (
                cast(ToolCallPayload, delta_value)
                if isinstance(delta_value, list)
                else None
            )
            choice_deltas.append(
                ChoiceDelta(
                    system=_MISTRAL_SYSTEM,
                    index=choice.index,
                    content=_stringify_content(delta_dict.get("content")),
                    tool_calls=_convert_tool_call_deltas(tool_calls_payload),
                    finish_reason=raw_finish_reason
                    if isinstance(raw_finish_reason, str)
                    else None,
                )
            )
        if finish_reasons:
            response_attributes.GEN_AI_RESPONSE_FINISH_REASONS = finish_reasons
        return response_attributes, choice_deltas


def instrument_mistral(client: Mistral) -> None:
    """Instruments a Mistral client for telemetry collection."""
    if _utils.client_is_already_instrumented(client):
        return
    chat = client.chat
    instrumentor = _MistralInstrumentor()
    instrumentor.instrument_generate(chat.complete)
    instrumentor.instrument_async_generate(chat.complete_async)
    instrumentor.instrument_generate(chat.stream)
    instrumentor.instrument_async_generate(chat.stream_async)
    _utils.mark_client_as_instrumented(client)


if not hasattr(EventStreamAsync, "close"):

    async def _event_stream_async_close(self: EventStreamAsync) -> None:
        """Returns an awaited close operation for async event streams."""

        await self.response.aclose()

    EventStreamAsync.close = _event_stream_async_close  # type: ignore[attr-defined]
