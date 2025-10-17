"""Types for OpenTelemetry provider-agnostic LLM handling."""

from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from dataclasses import dataclass, fields
from types import TracebackType
from typing import (
    Any,
    Literal,
    ParamSpec,
    Protocol,
    TypeAlias,
    TypeVar,
    runtime_checkable,
)
from typing_extensions import Required, TypedDict

from opentelemetry.semconv._incubating.attributes import (
    gen_ai_attributes,
    server_attributes,
)
from opentelemetry.util.types import AttributeValue

from ..types import Jsonable
from . import _utils

# SerializableValue: TypeAlias = (
#     str
#     | bool
#     | int
#     | float
#     | list[str]
#     | list["SystemInstruction"]
#     | list["InputMessage"]
#     | list["OutputMessage"]
# )


# def _is_str_list(value: list) -> TypeIs[list[str]]:
#     """Returns True if value is a non-empty list of strings."""
#     return (
#         bool(value)
#         and isinstance(value[0], str)
#         and all(isinstance(item, str) for item in value)
#     )


# def serialize_attribute_value(value: SerializableValue) -> AttributeValue:
#     """Returns a serialized attribute value suitable for OpenTelemetry."""
#     if isinstance(value, str | bool | int | float):
#         return value

#     if isinstance(value, list) and _is_str_list(value):
#         return value

#     return json_dumps(value)


P = ParamSpec("P")
ClientT = TypeVar("ClientT")
ContravariantClientT = TypeVar("ContravariantClientT", contravariant=True)
ResponseT = TypeVar("ResponseT")
CovariantResponseT = TypeVar("CovariantResponseT", covariant=True)
ChunkT = TypeVar("ChunkT")
CovariantChunkT = TypeVar("CovariantChunkT", covariant=True)
ContravariantChunkT = TypeVar("ContravariantChunkT", contravariant=True)
KwargsT = TypeVar("KwargsT", bound="BaseKwargs")
StreamT = TypeVar("StreamT", bound="Stream | AsyncStream")


class FunctionCall(TypedDict):
    """The function call parameter for a tool call parameter."""

    name: str
    """The name of the function to call."""

    arguments: str
    """The arguments of the function call as a JSON string."""


class ToolCall(TypedDict):
    """A provider-agnostic type for tool call parameters."""

    id: str
    """The ID of the tool call."""

    type: Literal["function"]
    """The discriminated union type "tool_call" for this type."""

    function: FunctionCall
    """The function call"""


class FunctionCallDeltaProtocol(Protocol):
    """The function call protocol for a tool call."""

    @property
    def name(self) -> str | None:
        """The name of the function."""
        raise NotImplementedError

    @property
    def arguments(self) -> str | None:
        """The arguments of the function call."""
        raise NotImplementedError


class ToolCallDeltaProtocol(Protocol):
    """A provider-agnostic protocol for tool calls."""

    @property
    def id(self) -> str | None:
        """The ID of the tool call."""
        raise NotImplementedError

    @property
    def type(self) -> Literal["function"] | None:
        """The type of the tool call."""
        raise NotImplementedError

    @property
    def function(self) -> FunctionCallDeltaProtocol | None:
        """The function call."""
        raise NotImplementedError

    @property
    def index(self) -> int | None:
        """The index of the tool call, if any."""
        raise NotImplementedError


@dataclass
class FunctionCallDelta:
    """The function call for a tool call."""

    name: str | None
    """The name of the function."""

    arguments: str | None
    """The arguments of the function call."""


@dataclass
class ToolCallDelta:
    """A provider-agnostic type for tool calls."""

    id: str | None
    """The ID of the tool call."""

    type: Literal["function"] | None
    """The type of the tool call."""

    function: FunctionCallDelta | None
    """The function call."""

    index: int | None
    """The index of the tool call, if any."""


@dataclass
class ChoiceDelta:
    """Represents a streaming choice delta from LLM provider response."""

    index: int
    """The index of this choice in the response."""

    content: str | None
    """The content delta for this streaming chunk."""

    tool_calls: Sequence[ToolCallDelta | ToolCallDeltaProtocol] | None
    """The tool call deltas if any."""

    finish_reason: str | None
    """The reason for finishing this choice, if finished."""


class InputTextPart(TypedDict):
    """An input text part of a message."""

    type: Literal["text"]
    """The type of the message part."""

    content: str
    """The text content."""


class OutputTextPart(TypedDict):
    """An output text part of a message."""

    type: Literal["text"]
    """The type of the message part."""

    content: str
    """The text content."""


class InputOtherPart(TypedDict):
    """A non-text part of an input message (image, audio, etc)."""

    type: str
    """The type of the message part (e.g., 'image_url', 'input_audio')."""

    data: Mapping[str, Any]
    """The content data."""


class ToolCallPart(TypedDict):
    """A tool call part of an output message."""

    type: Literal["tool_call"]
    """The type of the message part."""

    id: str
    """The ID of the tool call."""

    name: str
    """The name of the function to call."""

    arguments: Mapping[str, Jsonable] | str
    """The arguments of the function call as a dictionary or string."""


class ToolCallResponsePart(TypedDict):
    """A tool call response part of an input message."""

    type: Literal["tool_call_response"]
    """The type of the message part."""

    id: str
    """The ID of the tool call this result is responding to."""

    result: str
    """The result content from the tool execution."""


class OutputOtherPart(TypedDict):
    """A non-text part of an output message for multimodal content."""

    type: str
    """The type of the message part."""

    data: Mapping[str, Any]
    """The data payload for this part."""


InputMessagePart: TypeAlias = (
    InputTextPart | InputOtherPart | ToolCallPart | ToolCallResponsePart
)

OutputMessagePart: TypeAlias = OutputTextPart | ToolCallPart | OutputOtherPart


class InputMessage(TypedDict):
    """An input message following OpenTelemetry GenAI conventions."""

    role: Literal["system", "user", "assistant", "tool"]
    """The role of the message."""

    parts: list[InputMessagePart]
    """The parts of the message."""


class OutputMessage(TypedDict, total=False):
    """An output message following OpenTelemetry GenAI conventions."""

    role: Required[Literal["assistant"]]
    """The role of the message."""

    parts: Required[list[OutputMessagePart]]
    """The parts of the message."""

    finish_reason: str | None
    """The reason for finishing this choice."""


class SystemInstruction(TypedDict):
    """A system instruction following OpenTelemetry GenAI conventions."""

    type: Literal["text"]
    """The type of the system instruction."""

    content: str
    """The instruction content."""


class BaseKwargs(TypedDict):
    """Base TypedDict for LLM provider kwargs."""


class SpanEvent(TypedDict, total=False):
    """TypedDict for OpenTelemetry span events."""

    name: Required[str]
    """The name of the span event."""

    attributes: dict[str, AttributeValue] | None
    """The attributes for the span event."""

    timestamp: int | None
    """The timestamp for the span event."""


class BoundMethod(Protocol[P, CovariantResponseT]):
    """Protocol for bound synchronous methods."""

    @property
    def __self__(self) -> object: ...

    @property
    def __name__(self) -> str: ...

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> CovariantResponseT:
        """Calls the bound method."""
        raise NotImplementedError


class BoundAsyncMethod(Protocol[P, CovariantResponseT]):
    """Protocol for bound asynchronous methods."""

    @property
    def __self__(self) -> object: ...

    @property
    def __name__(self) -> str: ...

    async def __call__(self, *args: P.args, **kwargs: P.kwargs) -> CovariantResponseT:
        """Calls the bound async method."""
        raise NotImplementedError


class MethodWrapper(Protocol[P, ResponseT, ContravariantClientT]):
    """Protocol for method wrapper functions."""

    def __call__(
        self,
        wrapped: BoundMethod[P, ResponseT],
        client: ContravariantClientT,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> ResponseT:
        """Calls the wrapper with the method and arguments."""
        raise NotImplementedError


class AsyncMethodWrapper(Protocol[P, ResponseT, ContravariantClientT]):
    """Protocol for async method wrapper functions."""

    async def __call__(
        self,
        wrapped: BoundAsyncMethod[P, ResponseT],
        client: ContravariantClientT,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> ResponseT:
        """Calls the async wrapper with the method and arguments."""
        raise NotImplementedError


@dataclass(kw_only=True)
class GenAIRequestAttributes:
    """Dataclass for LLM request attributes used in OpenTelemetry spans."""

    GEN_AI_PROVIDER_NAME: str
    """The provider name."""

    GEN_AI_OPERATION_NAME: str = gen_ai_attributes.GenAiOperationNameValues.CHAT.value
    """The name of the LLM operation."""

    SERVER_ADDRESS: str | None = None
    """The server address for the LLM service."""

    SERVER_PORT: int | None = None
    """The server port for the LLM service."""

    GEN_AI_REQUEST_MODEL: str | None = None
    """The model name for the LLM request."""

    GEN_AI_REQUEST_TEMPERATURE: float | None = None
    """The temperature parameter for the LLM request."""

    GEN_AI_REQUEST_TOP_P: float | None = None
    """The top_p parameter for the LLM request."""

    GEN_AI_REQUEST_TOP_K: int | None = None
    """The top_k parameter for the LLM request."""

    GEN_AI_REQUEST_MAX_TOKENS: int | None = None
    """The maximum tokens for the LLM request."""

    GEN_AI_REQUEST_PRESENCE_PENALTY: float | None = None
    """The presence penalty for the LLM request."""

    GEN_AI_REQUEST_FREQUENCY_PENALTY: float | None = None
    """The frequency penalty for the LLM request."""

    GEN_AI_REQUEST_STOP_SEQUENCES: list[str] | None = None
    """The stop sequences for the LLM request."""

    GEN_AI_OPENAI_REQUEST_RESPONSE_FORMAT: str | None = None
    """The OpenAI response format for the request."""

    GEN_AI_OPENAI_REQUEST_SEED: int | None = None
    """The OpenAI seed for the request."""

    GEN_AI_OPENAI_REQUEST_SERVICE_TIER: str | None = None
    """The OpenAI service tier for the request."""

    GEN_AI_SYSTEM_INSTRUCTIONS: list[SystemInstruction] | None = None
    """The system instructions for the LLM request."""

    GEN_AI_INPUT_MESSAGES: list[InputMessage] | None = None
    """The input messages for the LLM request."""

    def dump(self) -> dict[str, AttributeValue]:
        """Returns the attributes as a dictionary suitable for OpenTelemetry spans."""
        attributes: dict[str, AttributeValue] = {}

        if self.SERVER_ADDRESS:
            attributes[server_attributes.SERVER_ADDRESS] = self.SERVER_ADDRESS
        if self.SERVER_PORT and self.SERVER_ADDRESS != 443:  # pragma: no cover
            attributes[server_attributes.SERVER_PORT] = self.SERVER_PORT

        for field in fields(self):
            if field.name in ["SERVER_ADDRESS", "SERVER_PORT"]:
                continue

            field_value = getattr(self, field.name)
            serialized_value = _utils.serialize_attribute_value(field_value)

            if serialized_value is None:
                continue

            attributes[getattr(gen_ai_attributes, field.name)] = serialized_value

        return attributes


@dataclass(kw_only=True)
class GenAIResponseAttributes:
    """Dataclass for LLM response attributes used in OpenTelemetry spans."""

    GEN_AI_RESPONSE_ID: str | None = None
    """The unique identifier for the LLM response."""

    GEN_AI_RESPONSE_MODEL: str | None = None
    """The model used for the LLM response."""

    GEN_AI_RESPONSE_FINISH_REASONS: list[str] | None = None
    """The finish reasons for the LLM response choices."""

    GEN_AI_OPENAI_RESPONSE_SERVICE_TIER: str | None = None
    """The OpenAI service tier for the response."""

    GEN_AI_USAGE_INPUT_TOKENS: int | None = None
    """The number of input tokens used in the LLM request."""

    GEN_AI_USAGE_OUTPUT_TOKENS: int | None = None
    """The number of output tokens generated by the LLM."""

    GEN_AI_OUTPUT_MESSAGES: list[OutputMessage] | None = None
    """The output messages from the LLM response."""

    def dump(self) -> dict[str, AttributeValue]:
        """Returns the attributes as a dictionary suitable for OpenTelemetry spans."""
        attributes: dict[str, AttributeValue] = {}

        for field in fields(self):
            field_value = getattr(self, field.name)
            serialized_value = _utils.serialize_attribute_value(field_value)

            if serialized_value is None:
                continue

            attributes[getattr(gen_ai_attributes, field.name)] = serialized_value

        return attributes

    def update(self, attributes: "GenAIResponseAttributes") -> None:
        """Updates this instance with non-null values from another `GenAIResponseAttributes`."""
        for field in fields(attributes):
            if not getattr(self, field.name):
                setattr(self, field.name, getattr(attributes, field.name))


@runtime_checkable
class Stream(Protocol[CovariantChunkT]):
    """Protocol for synchronous stream objects."""

    def __iter__(self) -> Iterator[CovariantChunkT]:
        """Returns an iterator for the stream."""
        raise NotImplementedError

    def __next__(self) -> CovariantChunkT:
        """Get the next item from the stream."""
        raise NotImplementedError

    def close(self) -> None:
        """Close the stream and release resources."""
        raise NotImplementedError


@runtime_checkable
class StreamContextManager(Protocol[CovariantChunkT]):
    """Protocol for context manager objects that yield synchronous stream objects."""

    def __enter__(self) -> Stream[CovariantChunkT]:
        """Enter the context and return a stream."""
        raise NotImplementedError

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool | None:
        """Exit the context and clean up resources."""
        raise NotImplementedError


@runtime_checkable
class AsyncStream(Protocol[CovariantChunkT]):
    """Protocol for asynchronous stream objects."""

    def __aiter__(self) -> AsyncIterator[CovariantChunkT]:
        """Returns an async iterator for the stream."""
        raise NotImplementedError

    async def __anext__(self) -> CovariantChunkT:
        """Get the next item from the async stream."""
        raise NotImplementedError

    async def close(self) -> None:
        """Close the async stream and release resources."""
        raise NotImplementedError


@runtime_checkable
class AsyncStreamContextManager(Protocol[CovariantChunkT]):
    """Protocol for async context manager objects that yield asynchronous stream objects."""

    async def __aenter__(self) -> AsyncStream[CovariantChunkT]:
        """Enter the async context and return an async stream."""
        raise NotImplementedError

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool | None:
        """Exit the async context and clean up resources."""
        raise NotImplementedError
