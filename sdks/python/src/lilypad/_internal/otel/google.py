"""The `GoogleGenAIInstrumentor` implementation for instrumenting Google GenAI clients."""

import base64
import json
from collections.abc import Iterable
from typing import Literal, TypeAlias, cast
from typing_extensions import Required

import PIL.Image
from google.genai import Client
from google.genai.types import (
    Content,
    File,
    FileDict,
    FunctionCall as GoogleFunctionCall,
    FunctionCallDict as GoogleFunctionCallDict,
    FunctionResponse as GoogleFunctionResponse,
    GenerateContentConfig,
    GenerateContentConfigDict,
    GenerateContentResponse,
    Part,
    PartDict,
    ContentListUnion,
    ContentListUnionDict,
)
from .types import FunctionCallDelta, ToolCallDelta
from ..utils import json_dumps

from . import _utils
from .base_instrumentor import BaseInstrumentor
from .types import (
    BaseKwargs,
    ChoiceDelta,
    FunctionCall,
    GenAIRequestAttributes,
    GenAIResponseAttributes,
    InputMessage,
    InputMessagePart,
    InputTextPart,
    OutputMessage,
    OutputMessagePart,
    OutputTextPart,
    SystemInstruction,
    ToolCall,
    ToolCallPart,
    ToolCallResponsePart,
)

GoogleClient: TypeAlias = Client
PartLike: TypeAlias = str | Part | PartDict | File | FileDict | PIL.Image.Image


class _GoogleGenAIKwargs(BaseKwargs, total=False):
    """TypedDict for Google GenAI generate content parameters."""

    # REQUIRED
    model: Required[str]
    contents: Required[ContentListUnion | ContentListUnionDict]

    # NOT REQUIRED
    config: GenerateContentConfig | GenerateContentConfigDict | None


def _tool_call_from_google(
    func_call: GoogleFunctionCall | GoogleFunctionCallDict,
) -> ToolCall:
    """Convert a Google function call into the standard `ToolCall` structure."""
    if not isinstance(func_call, GoogleFunctionCall):
        func_call = GoogleFunctionCall.model_validate(func_call)
    arguments_json = (
        json_dumps(dict(func_call.args.items())) if func_call.args else "{}"
    )
    return ToolCall(
        id=func_call.id or "",
        type="function",
        function=FunctionCall(name=func_call.name or "", arguments=arguments_json),
    )


def _tool_messages_from_response(
    response: GoogleFunctionResponse | None,
) -> list[InputMessage]:
    """Translate a Google tool response into telemetry tool message events."""
    if response is None:
        return []
    payload = json_dumps(dict(response.response.items())) if response.response else None
    parts: list[InputMessagePart] = []
    if payload:
        parts.append(
            ToolCallResponsePart(
                type="tool_call_response",
                id=response.id or "",
                result=payload,
            )
        )
    return [InputMessage(role="tool", parts=parts)] if parts else []


def _parse_part(
    part_like: PartLike,
) -> tuple[str | None, ToolCall | None, list[InputMessage]]:
    """Extract text, tool calls, and tool messages from a provider part."""
    text: str | None = None
    tool_call: ToolCall | None = None
    tool_messages: list[InputMessage] = []

    if isinstance(part_like, str):
        return part_like, None, []

    if isinstance(part_like, Part):
        signature_text: str | None = None
        if part_like.thought_signature:
            encoded_sig = base64.b64encode(part_like.thought_signature).decode("utf-8")
            signature_text = f"[thought_signature:{encoded_sig[:32]}...]"

        if part_like.thought:
            text = part_like.text if part_like.text else "[thought]"
        elif part_like.text:
            text = part_like.text
        elif part_like.executable_code and part_like.executable_code.language:
            text = f"[code:{part_like.executable_code.language.value}]"
        elif (
            part_like.code_execution_result and part_like.code_execution_result.outcome
        ):
            text = f"[code_result:{part_like.code_execution_result.outcome.value}]"
        elif part_like.video_metadata:
            metadata_parts = []
            if part_like.video_metadata.start_offset:
                metadata_parts.append(f"start={part_like.video_metadata.start_offset}")
            if part_like.video_metadata.end_offset:
                metadata_parts.append(f"end={part_like.video_metadata.end_offset}")
            if part_like.video_metadata.fps:
                metadata_parts.append(f"fps={part_like.video_metadata.fps}")
            text = (
                f"[video:{','.join(metadata_parts) if metadata_parts else 'metadata'}]"
            )
        elif part_like.file_data and part_like.file_data.mime_type:
            text = f"[file:{part_like.file_data.mime_type}]"
        elif part_like.inline_data and part_like.inline_data.mime_type:
            text = f"[inline:{part_like.inline_data.mime_type}]"

        if part_like.function_call:
            tool_call = _tool_call_from_google(part_like.function_call)
        tool_messages.extend(_tool_messages_from_response(part_like.function_response))
        if signature_text and not bool(tool_call):
            if text:
                text = f"{text} {signature_text}"
            else:
                text = signature_text
    elif isinstance(part_like, dict):
        signature_text: str | None = None
        thought_sig = part_like.get("thought_signature") or part_like.get(
            "thoughtSignature"
        )
        if isinstance(thought_sig, bytes):
            encoded_sig = base64.b64encode(thought_sig).decode("utf-8")
            signature_text = f"[thought_signature:{encoded_sig[:32]}...]"

        if part_like.get("thought"):
            thought_text = part_like.get("text")
            text = str(thought_text) if thought_text is not None else "[thought]"
        elif (value := part_like.get("text")) is not None:
            text = str(value)
        elif "executable_code" in part_like or "executableCode" in part_like:
            code_data = part_like.get("executable_code") or part_like.get(
                "executableCode"
            )
            language_raw = (
                code_data.get("language") if isinstance(code_data, dict) else None
            )
            language = (
                language_raw.value
                if language_raw and hasattr(language_raw, "value")
                else str(language_raw)
                if language_raw
                else "unknown"
            )
            text = f"[code:{language}]"
        elif "video_metadata" in part_like or "videoMetadata" in part_like:
            video_metadata = part_like.get("video_metadata") or part_like.get(
                "videoMetadata"
            )
            metadata_parts = []
            if isinstance(video_metadata, dict):
                if start := video_metadata.get("start_offset") or video_metadata.get(
                    "startOffset"
                ):
                    metadata_parts.append(f"start={start}")
                if end := video_metadata.get("end_offset") or video_metadata.get(
                    "endOffset"
                ):
                    metadata_parts.append(f"end={end}")
                if fps := video_metadata.get("fps"):
                    metadata_parts.append(f"fps={fps}")
            text = (
                f"[video:{','.join(metadata_parts) if metadata_parts else 'metadata'}]"
            )
        elif "file_data" in part_like or "fileData" in part_like:
            file_data = part_like.get("file_data") or part_like.get("fileData")
            mime = (
                (file_data.get("mime_type") or file_data.get("mimeType"))
                if isinstance(file_data, dict)
                else None
            )
            text = f"[file:{mime or 'unknown'}]"
        elif "inline_data" in part_like or "inlineData" in part_like:
            inline_data = part_like.get("inline_data") or part_like.get("inlineData")
            mime = (
                (inline_data.get("mime_type") or inline_data.get("mimeType"))
                if isinstance(inline_data, dict)
                else None
            )
            text = f"[inline:{mime or 'unknown'}]"

        function_call = part_like.get("function_call") or part_like.get("functionCall")
        if function_call:
            tool_call = _tool_call_from_google(function_call)

        function_response = part_like.get("function_response") or part_like.get(
            "functionResponse"
        )
        if function_response:
            response_obj = (
                function_response
                if isinstance(function_response, GoogleFunctionResponse)
                else GoogleFunctionResponse.model_validate(function_response)
            )
            tool_messages.extend(_tool_messages_from_response(response_obj))
        if signature_text and not bool(tool_call):
            if text:
                text = f"{text} {signature_text}"
            else:
                text = signature_text
    elif isinstance(part_like, File):
        text = f"[file:{part_like.mime_type or 'unknown'}]"
    elif isinstance(part_like, PIL.Image.Image):
        image_format = getattr(part_like, "format", None)
        text = f"[image/{image_format.lower()}]" if image_format else "[image]"

    return text, tool_call, tool_messages


def _combine_parts(
    parts: Iterable[PartLike] | None,
) -> tuple[str | None, list[ToolCall], list[InputMessage]]:
    """Aggregate text and tool metadata across the supplied part collection."""
    text_segments: list[str] = []
    tool_calls: list[ToolCall] = []
    all_tool_messages: list[InputMessage] = []

    for part in parts or []:
        text, tool_call, tool_messages = _parse_part(part)
        if text:
            text_segments.append(text)
        if tool_call:
            tool_calls.append(tool_call)
        all_tool_messages.extend(tool_messages)

    combined = "".join(text_segments) or None
    return combined, tool_calls, all_tool_messages


class _GoogleGenAIInstrumentor(
    BaseInstrumentor[
        GoogleClient,
        _GoogleGenAIKwargs,
        GenerateContentResponse,
        GenerateContentResponse,
    ]
):
    """Google GenAI client instrumentor for telemetry and tracing."""

    @staticmethod
    def _process_request(
        kwargs: _GoogleGenAIKwargs,
        client: GoogleClient,
    ) -> GenAIRequestAttributes:
        """Return span attributes derived from the request parameters."""
        config: GenerateContentConfig | GenerateContentConfigDict = (
            kwargs.get("config") or {}
        )
        if isinstance(config, GenerateContentConfig):
            config = cast(GenerateContentConfigDict, config.model_dump())

        system_instructions, input_messages = (
            _GoogleGenAIInstrumentor._process_messages(kwargs)
        )

        return GenAIRequestAttributes(
            GEN_AI_PROVIDER_NAME="google",
            SERVER_ADDRESS="generativelanguage.googleapis.com",
            SERVER_PORT=443,
            GEN_AI_REQUEST_MODEL=kwargs.get("model"),
            GEN_AI_REQUEST_TEMPERATURE=config.get("temperature"),
            GEN_AI_REQUEST_TOP_P=config.get("top_p"),
            GEN_AI_REQUEST_TOP_K=int(top_k)
            if (top_k := config.get("top_k")) is not None
            else None,
            GEN_AI_REQUEST_MAX_TOKENS=config.get("max_output_tokens"),
            GEN_AI_REQUEST_PRESENCE_PENALTY=config.get("presence_penalty"),
            GEN_AI_REQUEST_FREQUENCY_PENALTY=config.get("frequency_penalty"),
            GEN_AI_REQUEST_STOP_SEQUENCES=config.get("stop_sequences"),
            GEN_AI_OPENAI_REQUEST_RESPONSE_FORMAT=str(
                config.get("response_mime_type") or config.get("response_json_schema")
            )
            if (config.get("response_mime_type") or config.get("response_json_schema"))
            else None,
            GEN_AI_OPENAI_REQUEST_SEED=config.get("seed"),
            GEN_AI_SYSTEM_INSTRUCTIONS=system_instructions or None,
            GEN_AI_INPUT_MESSAGES=input_messages or None,
        )

    @staticmethod
    def _process_messages(
        kwargs: _GoogleGenAIKwargs,
    ) -> tuple[list[SystemInstruction], list[InputMessage]]:
        """Convert request contents into system instructions and input messages."""
        system_instructions: list[SystemInstruction] = []
        input_messages: list[InputMessage] = []
        contents = kwargs["contents"]

        if not isinstance(contents, Iterable) or isinstance(
            contents, (str, dict, Content, Part, File, PIL.Image.Image)
        ):
            contents = [contents]

        for content in contents:
            if isinstance(content, Content):
                text, tool_calls, tool_messages = _combine_parts(content.parts)
                if content.role in {"assistant", "model"} or bool(tool_calls):
                    message_role: Literal["user", "assistant"] = "assistant"
                else:
                    message_role = "user"

            elif isinstance(content, dict) and "parts" in content:
                text, tool_calls, tool_messages = _combine_parts(content.get("parts"))
                if content.get("role") in {"assistant", "model"} or bool(tool_calls):
                    message_role = "assistant"
                else:
                    message_role = "user"

            elif isinstance(content, Iterable) and not isinstance(
                content, (str, Part, File, PIL.Image.Image)
            ):
                text, tool_calls, tool_messages = _combine_parts(content)
                message_role = "assistant" if tool_calls else "user"

            else:
                text, tool_call, tool_messages = _parse_part(content)
                message_role = "assistant" if tool_call else "user"
                tool_calls = [tool_call] if tool_call else None

            parts: list[InputMessagePart] = []

            if text:
                parts.append(InputTextPart(type="text", content=text))

            if tool_calls:
                for tool_call in tool_calls:
                    arguments = json.loads(tool_call["function"]["arguments"])
                    parts.append(
                        ToolCallPart(
                            type="tool_call",
                            id=tool_call["id"],
                            name=tool_call["function"]["name"],
                            arguments=arguments,
                        )
                    )

            if parts:
                input_messages.append(InputMessage(role=message_role, parts=parts))
            input_messages.extend(tool_messages)

        return system_instructions, input_messages

    @staticmethod
    def _process_response(
        response: GenerateContentResponse,
    ) -> GenAIResponseAttributes:
        """Summarize a non-streaming response into events and attributes."""
        output_messages: list[OutputMessage] = []
        finish_reasons: list[str] = []

        for candidate in response.candidates or []:
            text, tool_calls, _ = _combine_parts(
                candidate.content.parts if candidate.content else None
            )
            finish_reason = None
            if candidate.finish_reason and candidate.finish_reason.value:
                finish_reason = candidate.finish_reason.value
                finish_reasons.append(finish_reason)

            parts: list[OutputMessagePart] = []
            if text is not None:
                parts.append(OutputTextPart(type="text", content=text))

            if tool_calls:
                for tool_call in tool_calls:
                    arguments = json.loads(tool_call["function"]["arguments"])
                    parts.append(
                        ToolCallPart(
                            type="tool_call",
                            id=tool_call["id"],
                            name=tool_call["function"]["name"],
                            arguments=arguments,
                        )
                    )

            output_messages.append(
                OutputMessage(
                    role="assistant",
                    parts=parts,
                    finish_reason=finish_reason,
                )
            )

        usage = response.usage_metadata
        response_attributes = GenAIResponseAttributes(
            GEN_AI_RESPONSE_ID=response.response_id,
            GEN_AI_RESPONSE_MODEL=response.model_version,
            GEN_AI_RESPONSE_FINISH_REASONS=finish_reasons or None,
            GEN_AI_USAGE_INPUT_TOKENS=usage.prompt_token_count if usage else None,
            GEN_AI_USAGE_OUTPUT_TOKENS=usage.candidates_token_count if usage else None,
            GEN_AI_OUTPUT_MESSAGES=output_messages,
        )

        return response_attributes

    @staticmethod
    def _process_chunk(
        chunk: GenerateContentResponse,
    ) -> tuple[GenAIResponseAttributes, list[ChoiceDelta]]:
        """Summarize a streaming chunk into response attributes and choice deltas."""
        choice_deltas: list[ChoiceDelta] = []
        finish_reasons: list[str] = []

        for candidate in chunk.candidates or []:
            text, tool_calls, _ = _combine_parts(
                candidate.content.parts if candidate.content else None
            )
            finish_reason = None
            if candidate.finish_reason and candidate.finish_reason.value:
                finish_reason = candidate.finish_reason.value
                finish_reasons.append(finish_reason)

            tool_call_deltas = None
            if tool_calls:
                tool_call_deltas = [
                    ToolCallDelta(
                        id=tool_call["id"],
                        type=tool_call["type"],
                        function=FunctionCallDelta(
                            name=tool_call["function"]["name"],
                            arguments=tool_call["function"]["arguments"],
                        ),
                        index=index,
                    )
                    for index, tool_call in enumerate(tool_calls)
                ]

            choice_deltas.append(
                ChoiceDelta(
                    index=candidate.index or 0,
                    content=text,
                    tool_calls=tool_call_deltas,
                    finish_reason=finish_reason,
                )
            )

        usage = chunk.usage_metadata
        response_attributes = GenAIResponseAttributes(
            GEN_AI_RESPONSE_ID=chunk.response_id,
            GEN_AI_RESPONSE_MODEL=chunk.model_version,
            GEN_AI_RESPONSE_FINISH_REASONS=finish_reasons or None,
            GEN_AI_USAGE_INPUT_TOKENS=usage.prompt_token_count if usage else None,
            GEN_AI_USAGE_OUTPUT_TOKENS=usage.candidates_token_count if usage else None,
        )

        return response_attributes, choice_deltas


def instrument_google(
    client: GoogleClient,
) -> None:
    """Instruments a Google GenAI client for telemetry collection."""
    if _utils.client_is_already_instrumented(client):
        return

    instrumentor = _GoogleGenAIInstrumentor()

    instrumentor.instrument_generate(client.models.generate_content, client)
    instrumentor.instrument_generate(client.models.generate_content_stream, client)
    instrumentor.instrument_async_generate(client.aio.models.generate_content, client)
    instrumentor.instrument_async_generate(
        client.aio.models.generate_content_stream, client
    )

    _utils.mark_client_as_instrumented(client)


def uninstrument_google(
    client: GoogleClient,
) -> None:
    """Removes instrumentation from a Google GenAI client.

    This function restores the client's original methods and clears instrumentation flags.
    It is safe to call on non-instrumented clients (no-op).

    Args:
        client: The Google GenAI client instance to uninstrument
    """
    if not _utils.client_is_already_instrumented(client):
        return

    instrumentor = _GoogleGenAIInstrumentor()
    instrumentor._unwrap_methods(client)
    _utils.unmark_client_as_instrumented(client)
