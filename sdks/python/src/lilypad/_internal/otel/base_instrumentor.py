"""The `BaseInstrumentor` abstract class for instrumenting LLM provider clients."""

import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Generic, Protocol, cast, overload, runtime_checkable


@runtime_checkable
class _WrappedClient(Protocol):
    """Protocol for clients with wrapped methods registry."""

    __lilypad_wrapped_methods__: list[tuple[Any, str, Any]]


from opentelemetry.semconv.attributes import error_attributes
from opentelemetry.semconv.schemas import Schemas
from opentelemetry.trace import Span, SpanKind, Status, StatusCode, Tracer, get_tracer
from wrapt import FunctionWrapper

from .stream_wrappers import (
    AsyncIteratorStream,
    AsyncStream,
    AsyncStreamWrapper,
    Stream,
    StreamWrapper,
)
from .types import (
    AsyncMethodWrapper,
    AsyncStreamContextManager,
    BoundAsyncMethod,
    BoundMethod,
    ChoiceDelta,
    ChunkT,
    ClientT,
    GenAIRequestAttributes,
    GenAIResponseAttributes,
    KwargsT,
    MethodWrapper,
    P,
    ResponseT,
    StreamContextManager,
)

logger = logging.getLogger(__name__)


class BaseInstrumentor(Generic[ClientT, KwargsT, ResponseT, ChunkT], ABC):
    """Abstract base class for instrumenting LLM provider clients with OpenTelemetry."""

    tracer: Tracer
    """OpenTelemetry tracer instance for creating spans."""

    def __init__(self) -> None:
        """Initializes the instrumentor with a configured tracer."""
        try:
            lilypad_version = version("lilypad-sdk")
        except PackageNotFoundError:  # pragma: no cover
            lilypad_version = "unknown"
            logger.debug("Could not determine lilypad-sdk version")

        self.tracer = get_tracer(
            __name__,
            lilypad_version,
            schema_url=Schemas.V1_28_0.value,
        )

    @contextmanager
    def _span(self, attributes: GenAIRequestAttributes) -> Iterator[Span]:
        """Yields a configured span for the LLM operation."""
        with self.tracer.start_as_current_span(
            name=f"{attributes.GEN_AI_OPERATION_NAME} {attributes.GEN_AI_REQUEST_MODEL or 'unknown'}",
            kind=SpanKind.CLIENT,
            attributes=attributes.dump(),
            end_on_exit=False,
        ) as span:
            yield span

    @overload
    @staticmethod
    def _wrap(
        method: BoundMethod[P, ResponseT],
        wrapper: MethodWrapper[P, ResponseT, ClientT],
        client: ClientT,
    ) -> None:
        """Wraps a synchronous method with instrumentation."""
        ...

    @overload
    @staticmethod
    def _wrap(
        method: BoundAsyncMethod[P, ResponseT],
        wrapper: AsyncMethodWrapper[P, ResponseT, ClientT],
        client: ClientT,
    ) -> None:
        """Wraps an asynchronous method with instrumentation."""
        ...

    @staticmethod
    def _wrap(
        method: BoundMethod[P, ResponseT] | BoundAsyncMethod[P, ResponseT],
        wrapper: MethodWrapper[P, ResponseT, ClientT]
        | AsyncMethodWrapper[P, ResponseT, ClientT],
        client: ClientT,
    ) -> None:
        """Wraps a method with the provided wrapper function and stores the original for uninstrumentation.

        Args:
            method: The bound method to wrap
            wrapper: The wrapper function to apply
            client: The client instance that owns this method (used for registry storage)
        """
        parent = method.__self__
        name = method.__name__
        target = f"{parent.__class__.__name__}.{name}"
        try:
            if not isinstance(client, _WrappedClient):
                cast(_WrappedClient, client).__lilypad_wrapped_methods__ = []
            cast(_WrappedClient, client).__lilypad_wrapped_methods__.append(
                (parent, name, method)
            )

            setattr(parent, name, FunctionWrapper(method, wrapper))
            logger.debug(f"Successfully wrapped {target}")
        except Exception as e:  # pragma: no cover
            logger.warning(f"Failed to wrap {target}. {type(e).__name__}: {e}")

    @staticmethod
    def _unwrap_methods(client: ClientT) -> None:
        """Unwraps all methods that were instrumented on this client.

        Args:
            client: The client instance to uninstrument
        """
        if not isinstance(client, _WrappedClient):
            logger.debug("Client has no methods to unwrap.")
            return

        for parent, name, original in client.__lilypad_wrapped_methods__:
            target = f"{parent.__class__.__name__}.{name}"
            try:
                setattr(parent, name, original)
                logger.debug(f"Successfully unwrapped {target}")
            except Exception as e:  # pragma: no cover
                logger.warning(f"Failed to unwrap {target}. {type(e).__name__}: {e}")

        delattr(client, "__lilypad_wrapped_methods__")

    def instrument_generate(
        self,
        method: BoundMethod[P, ResponseT],
        client: ClientT,
    ) -> None:
        """Instruments a synchronous generation method with telemetry.

        Args:
            method: The bound method to instrument
            client: The client instance that owns this method
        """

        def wrapper(
            wrapped: BoundMethod[P, ResponseT],
            client: ClientT,
            args: tuple[Any, ...],
            kwargs: dict[str, Any],
        ) -> ResponseT:
            provider_kwargs = cast(KwargsT, kwargs)
            request_attributes = self._process_request(provider_kwargs, client)
            with self._span(request_attributes) as span:
                try:
                    response = wrapped(*args, **kwargs)
                    if isinstance(response, Stream):
                        wrapped_stream = StreamWrapper[ChunkT](
                            span, response, self._process_chunk
                        )
                        return cast(ResponseT, wrapped_stream)
                    if isinstance(response, StreamContextManager):

                        @contextmanager
                        def stream_context_manager() -> Iterator[Stream]:
                            with response as stream:
                                yield StreamWrapper[ChunkT](
                                    span, stream, self._process_chunk
                                )

                        return cast(ResponseT, stream_context_manager())
                    if isinstance(response, AsyncStreamContextManager):

                        @asynccontextmanager
                        async def async_stream_context_manager() -> AsyncIterator[
                            AsyncStream
                        ]:
                            async with response as async_stream:
                                yield AsyncStreamWrapper[ChunkT](
                                    span, async_stream, self._process_chunk
                                )

                        return cast(ResponseT, async_stream_context_manager())
                    if span.is_recording():
                        response_attributes = self._process_response(response)
                        span.set_attributes(response_attributes.dump())
                    span.end()
                    return response
                except Exception as e:  # pragma: no cover
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    if span.is_recording():
                        span.set_attribute(
                            error_attributes.ERROR_TYPE, type(e).__qualname__
                        )
                    span.end()
                    raise

        self._wrap(method, wrapper, client)

    def instrument_async_generate(
        self,
        method: BoundAsyncMethod[P, ResponseT],
        client: ClientT,
    ) -> None:
        """Instruments an asynchronous generation method with telemetry.

        Args:
            method: The bound async method to instrument
            client: The client instance that owns this method
        """

        async def wrapper(
            wrapped: BoundAsyncMethod[P, ResponseT],
            client: ClientT,
            args: tuple[Any, ...],
            kwargs: dict[str, Any],
        ) -> ResponseT:
            provider_kwargs = cast(KwargsT, kwargs)
            request_attributes = self._process_request(provider_kwargs, client)
            with self._span(request_attributes) as span:
                try:
                    response = await wrapped(*args, **kwargs)
                    if isinstance(response, (AsyncStream, AsyncIterator)):
                        stream = (
                            response
                            if isinstance(response, AsyncStream)
                            else AsyncIteratorStream[ChunkT](response)
                        )
                        wrapped_async_stream = AsyncStreamWrapper[ChunkT](
                            span, stream, self._process_chunk
                        )
                        return cast(ResponseT, wrapped_async_stream)
                    if span.is_recording():
                        response_attributes = self._process_response(response)
                        span.set_attributes(response_attributes.dump())
                    span.end()
                    return response
                except Exception as e:  # pragma: no cover
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    if span.is_recording():
                        span.set_attribute(
                            error_attributes.ERROR_TYPE, type(e).__qualname__
                        )
                    span.end()
                    raise

        self._wrap(method, wrapper, client)

    @staticmethod
    @abstractmethod
    def _process_request(
        kwargs: KwargsT,
        client: ClientT,
    ) -> GenAIRequestAttributes:
        """Returns request attributes extracted from provider kwargs."""
        raise NotImplementedError

    @staticmethod
    @abstractmethod
    def _process_response(
        response: ResponseT,
    ) -> GenAIResponseAttributes:
        """Returns response attributes with output messages from provider response."""
        raise NotImplementedError

    @staticmethod
    @abstractmethod
    def _process_chunk(
        chunk: ChunkT,
    ) -> tuple[GenAIResponseAttributes, list[ChoiceDelta]]:
        """Returns response attributes and choice deltas from streaming chunk."""
        raise NotImplementedError
