"""Tests for Google GenAI instrumentation."""

import os
from io import StringIO

import PIL.Image
import pytest
from dotenv import load_dotenv

from google.genai import Client
from google.genai.types import (
    Blob,
    CodeExecutionResult,
    Content,
    ExecutableCode,
    File,
    FileData,
    FunctionCall,
    FunctionCallingConfig,
    FunctionCallingConfigMode,
    FunctionDeclaration,
    FunctionResponse,
    GenerateContentConfig,
    GenerateContentResponse,
    Language,
    Outcome,
    Part,
    Schema,
    ThinkingConfig,
    Tool,
    ToolCodeExecution,
    ToolConfig,
    Type,
    VideoMetadata,
    UploadFileConfig,
)
from inline_snapshot import snapshot
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from lilypad._internal.otel._utils import client_is_already_instrumented
from lilypad._internal.otel.google import instrument_google
from lilypad._internal.otel.stream_wrappers import AsyncStreamWrapper
from google.genai.types import HttpOptions
import httpx
from .test_utils import extract_span_data


@pytest.fixture
def google_genai_api_key() -> str:
    """Get Google GenAI API key from environment or return dummy key."""

    load_dotenv()
    return os.getenv("GOOGLE_API_KEY") or "test-api-key"


@pytest.fixture
def client(google_genai_api_key: str) -> Client:
    """Create an instrumented Google GenAI client.

    Forces httpx for async streaming to ensure VCR compatibility.
    Google SDK uses aiohttp by default for streaming when available,
    but VCR has better support for httpx.
    """

    # Force httpx by providing a custom transport
    # This prevents Google SDK from using aiohttp for streaming
    http_options = HttpOptions(
        async_client_args={"transport": httpx.AsyncHTTPTransport()}
    )

    client = Client(api_key=google_genai_api_key, http_options=http_options)
    instrument_google(client)
    return client


@pytest.fixture
def uploaded_file(client: Client) -> File:
    """Returns uploaded test file."""
    return client.files.upload(
        file=StringIO("temporary file for instrumentation\nsecond line"),
        config=UploadFileConfig(mime_type="text/plain"),
    )


@pytest.fixture
def image_fixture() -> PIL.Image.Image:
    """Returns test image."""
    image = PIL.Image.new("RGB", (2, 2), color="blue")
    image.format = "PNG"
    return image


@pytest.fixture
def config_fixture() -> GenerateContentConfig:
    """Returns test config with tools and thinking."""
    return GenerateContentConfig(
        system_instruction=["You analyze artifacts."],
        temperature=0.3,
        top_p=0.8,
        top_k=16,
        max_output_tokens=200,
        tools=[
            Tool(
                function_declarations=[
                    FunctionDeclaration(
                        name="summarize_csv",
                        description="Summarize CSV rows.",
                        parameters=Schema(
                            type=Type.OBJECT,
                            properties={"rows": Schema(type=Type.INTEGER)},
                            required=["rows"],
                        ),
                    ),
                    FunctionDeclaration(
                        name="multiply",
                        description="Multiply ints.",
                        parameters=Schema(
                            type=Type.OBJECT,
                            properties={
                                "a": Schema(type=Type.INTEGER),
                                "b": Schema(type=Type.INTEGER),
                            },
                            required=["a", "b"],
                        ),
                    ),
                    FunctionDeclaration(
                        name="inspect_video",
                        description="Inspect video clip.",
                        parameters=Schema(type=Type.OBJECT),
                    ),
                ],
                code_execution=ToolCodeExecution(),
            )
        ],
        thinking_config=ThinkingConfig(include_thoughts=True),
    )


@pytest.fixture
def video_metadata() -> VideoMetadata:
    """Returns test video metadata."""
    return VideoMetadata(start_offset="0s", end_offset="1s", fps=24)


@pytest.fixture
def file_data() -> FileData:
    """Returns test file data."""
    return FileData(
        file_uri="https://www.youtube.com/watch?v=pqBqdNIPrbo",
        mime_type="video/mp4",
    )


@pytest.fixture
def executable_code() -> ExecutableCode:
    """Returns test executable code."""
    return ExecutableCode(language=Language.PYTHON, code="print(1)")


@pytest.fixture
def code_execution_result() -> CodeExecutionResult:
    """Returns test code execution result."""
    return CodeExecutionResult(outcome=Outcome.OUTCOME_OK)


@pytest.mark.vcr()
def test_google_genai_simple(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    """Test simple text-only generation."""
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents="Explain observability in one sentence.",
        config=GenerateContentConfig(max_output_tokens=50),
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {
                        "type": "text",
                        "content": "Explain observability in one sentence.",
                    }
                ],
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
                        "content": "Observability is the ability to understand the internal state of a system based solely on its external outputs.\n",
                    }
                ],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 50,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "LofvaNXHBbqg1e8PsuzvqAc",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 7,
                "gen_ai.usage.output_tokens": 21,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_google_genai_simple(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    """Test simple async generation."""
    response = await client.aio.models.generate_content(
        model="gemini-2.0-flash",
        contents="What is observability?",
        config=GenerateContentConfig(max_output_tokens=50),
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "What is observability?"}],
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
                        "content": "Observability is the ability to understand the internal state of a system based only on its external outputs. In simpler terms, it's about figuring out what's going on inside a complex system by looking at what it's doing on the outside",
                    }
                ],
                "finish_reason": "MAX_TOKENS",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 50,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "PYfvaLW_Ld-p1e8P6sSU6AE",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("MAX_TOKENS",),
                "gen_ai.usage.input_tokens": 5,
                "gen_ai.usage.output_tokens": 50,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_pydantic_parts(
    client: Client,
    span_exporter: InMemorySpanExporter,
    uploaded_file: File,
    image_fixture: PIL.Image.Image,
) -> None:
    """Test Pydantic Content and Part with various types (text, inline_data, thought, file, image)."""
    content = [
        Content(
            role="user",
            parts=[
                Part(text="Analyze this."),
                Part(inline_data=Blob(mime_type="text/csv", data=b"a,b\n1,2\n")),
                Part(thought=True, text="Planning."),
            ],
        ),
        Content(role="user", parts=[Part(thought_signature=b"sig")]),
        Content(
            role="user",
            parts=[
                Part(
                    file_data=FileData(
                        file_uri=uploaded_file.uri, mime_type="text/plain"
                    )
                )
            ],
        ),
        uploaded_file,
        image_fixture,
    ]
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=content,
        config=GenerateContentConfig(max_output_tokens=50),
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {
                        "type": "text",
                        "content": "Analyze this.[inline:text/csv]Planning.",
                    }
                ],
            },
            {
                "role": "user",
                "parts": [{"type": "text", "content": "[thought_signature:c2ln...]"}],
            },
            {
                "role": "user",
                "parts": [{"type": "text", "content": "[file:text/plain]"}],
            },
            {
                "role": "user",
                "parts": [{"type": "text", "content": "[file:text/plain]"}],
            },
            {"role": "user", "parts": [{"type": "text", "content": "[image/png]"}]},
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": """\
Okay, I've analyzed both prompts. Here's a breakdown:

**First Prompt:**

*   **Data Structure:** The initial data looks like comma-separated values (CSV).
*   **Possible Interpretation:** It appears to be\
""",
                    }
                ],
                "finish_reason": "MAX_TOKENS",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 50,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "9I7vaIiYD-ai1e8Ptc_BUA",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("MAX_TOKENS",),
                "gen_ai.usage.input_tokens": 285,
                "gen_ai.usage.output_tokens": 50,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_dict_parts(
    client: Client,
    span_exporter: InMemorySpanExporter,
    uploaded_file: File,
    image_fixture: PIL.Image.Image,
) -> None:
    """Test dict Content and Part with various types."""
    contents = [
        {
            "role": "user",
            "parts": [
                {"text": "Analyze."},
                {"inline_data": {"mime_type": "text/csv", "data": b"x,y\n1,2\n"}},
                {"thought": True, "text": "Thinking."},
            ],
        },
        {"role": "user", "parts": [{"thought_signature": b"sig"}]},
        {"role": "user", "parts": [{"file_data": {"file_uri": uploaded_file.uri}}]},
        uploaded_file,
        image_fixture,
    ]
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=contents,
        config=GenerateContentConfig(max_output_tokens=50),
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "content": "Analyze.[inline:text/csv]Thinking."}
                ],
            },
            {
                "role": "user",
                "parts": [{"type": "text", "content": "[thought_signature:c2ln...]"}],
            },
            {"role": "user", "parts": [{"type": "text", "content": "[file:unknown]"}]},
            {
                "role": "user",
                "parts": [{"type": "text", "content": "[file:text/plain]"}],
            },
            {"role": "user", "parts": [{"type": "text", "content": "[image/png]"}]},
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": "That image is a solid blue rectangle. There are no other visual elements present.\n",
                    }
                ],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 50,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "NYfvaMqqEpCa1e8Pn4fXiAE",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 284,
                "gen_ai.usage.output_tokens": 17,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_pydantic_advanced_parts(
    client: Client,
    span_exporter: InMemorySpanExporter,
    video_metadata: VideoMetadata,
    file_data: FileData,
    executable_code: ExecutableCode,
    code_execution_result: CodeExecutionResult,
) -> None:
    """Test Pydantic Part with video_metadata, executable_code, code_execution_result."""

    content = [
        Content(role="user", parts=[Part(thought=True)]),
        Content(
            role="model",
            parts=[
                Part(text="Processing", thought_signature=b"model_sig"),
                Part(video_metadata=video_metadata, file_data=file_data),
                Part(executable_code=executable_code),
                Part(code_execution_result=code_execution_result),
            ],
        ),
        [
            Part(text="Multiply"),
            Part(function_call=FunctionCall(name="multiply", args={"a": 2, "b": 3})),
        ],
    ]
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=content,
        config=GenerateContentConfig(max_output_tokens=50),
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "[thought]"}]},
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": "Processing [thought_signature:bW9kZWxfc2ln...][video:start=0s,end=1s,fps=24.0][code:PYTHON][code_result:OUTCOME_OK]",
                    }
                ],
            },
            {
                "role": "assistant",
                "parts": [
                    {"type": "text", "content": "Multiply"},
                    {
                        "type": "tool_call",
                        "id": "",
                        "name": "multiply",
                        "arguments": {"a": 2, "b": 3},
                    },
                ],
            },
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "6\n"}],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 50,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "bY_vaImeGf6g1e8Pr5zW0Ac",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 6228,
                "gen_ai.usage.output_tokens": 2,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_dict_advanced_parts(
    client: Client,
    span_exporter: InMemorySpanExporter,
    video_metadata: VideoMetadata,
    file_data: FileData,
    executable_code: ExecutableCode,
    code_execution_result: CodeExecutionResult,
) -> None:
    """Test dict Part with video_metadata, executable_code, code_execution_result."""

    contents = [
        {"role": "user", "parts": [{"thought": True}]},
        {
            "role": "model",
            "parts": [
                {"text": "OK", "thought_signature": b"m_sig"},
                {
                    "video_metadata": {
                        "start_offset": video_metadata.start_offset,
                        "end_offset": video_metadata.end_offset,
                        "fps": int(video_metadata.fps) if video_metadata.fps else None,
                    },
                    "file_data": {
                        "file_uri": file_data.file_uri,
                        "mime_type": file_data.mime_type,
                    },
                },
                {
                    "executable_code": {
                        "language": executable_code.language,
                        "code": executable_code.code,
                    }
                },
                {"code_execution_result": {"outcome": code_execution_result.outcome}},
            ],
        },
        [
            {"text": "Add"},
            {"function_call": {"name": "multiply", "args": {"a": 4, "b": 5}}},
        ],
    ]
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=contents,
        config=GenerateContentConfig(max_output_tokens=50),
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {"role": "user", "parts": [{"type": "text", "content": "[thought]"}]},
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": "OK [thought_signature:bV9zaWc=...][video:start=0s,end=1s,fps=24][code:PYTHON]",
                    }
                ],
            },
            {
                "role": "assistant",
                "parts": [
                    {"type": "text", "content": "Add"},
                    {
                        "type": "tool_call",
                        "id": "",
                        "name": "multiply",
                        "arguments": {"a": 4, "b": 5},
                    },
                ],
            },
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "text",
                        "content": """\
OK.
```tool_code
print(default_api.multiply(a = 4, b = 5))
```\
""",
                    }
                ],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 50,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "fI_vaMjOBt-p1e8P6sSU6AE",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 6228,
                "gen_ai.usage.output_tokens": 28,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_iterable_parts(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    """Test iterable parts (list of Parts without Content wrapper)."""
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=[
            Part(text="What is 5 times 7?"),
        ],
        config=GenerateContentConfig(max_output_tokens=50),
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [{"role": "user", "parts": [{"type": "text", "content": "What is 5 times 7?"}]}]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "5 times 7 is 35.\n"}],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 50,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "N4fvaLvGAZqb1e8PqsKSWQ",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 8,
                "gen_ai.usage.output_tokens": 10,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_tool_reinsertion(
    client: Client,
    span_exporter: InMemorySpanExporter,
    config_fixture: GenerateContentConfig,
) -> None:
    """Test tool call and function response reinsertion with Pydantic."""
    content = [
        "What is 3 times 7?",
        Content(
            role="model",
            parts=[
                Part(function_call=FunctionCall(name="multiply", args={"a": 3, "b": 7}))
            ],
        ),
        Content(
            role="user",
            parts=[
                Part(
                    function_response=FunctionResponse(
                        name="multiply", response={"result": 21}
                    )
                )
            ],
        ),
    ]
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=content,
        config=config_fixture,
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "What is 3 times 7?"}],
            },
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "",
                        "name": "multiply",
                        "arguments": {"a": 3, "b": 7},
                    }
                ],
            },
            {
                "role": "tool",
                "parts": [
                    {"type": "tool_call_response", "id": "", "result": '{"result":21}'}
                ],
            },
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "3 times 7 is 21.\n"}],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.temperature": 0.3,
                "gen_ai.request.top_p": 0.8,
                "gen_ai.request.top_k": 16,
                "gen_ai.request.max_tokens": 200,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "OYfvaO-pOv6V1e8P3dq6YA",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 52,
                "gen_ai.usage.output_tokens": 10,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_dict_tool_reinsertion(
    client: Client,
    span_exporter: InMemorySpanExporter,
    config_fixture: GenerateContentConfig,
) -> None:
    """Test tool call and function response reinsertion with dict."""
    contents = [
        "What is 5 times 8?",
        {
            "role": "model",
            "parts": [
                {"function_call": {"name": "multiply", "args": {"a": 5, "b": 8}}}
            ],
        },
        {
            "role": "user",
            "parts": [
                {
                    "function_response": {
                        "name": "multiply",
                        "response": {"result": 40},
                    }
                }
            ],
        },
    ]
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=contents,
        config=config_fixture,
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "What is 5 times 8?"}],
            },
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "",
                        "name": "multiply",
                        "arguments": {"a": 5, "b": 8},
                    }
                ],
            },
            {
                "role": "tool",
                "parts": [
                    {"type": "tool_call_response", "id": "", "result": '{"result":40}'}
                ],
            },
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [{"type": "text", "content": "The answer is 40.\n"}],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.temperature": 0.3,
                "gen_ai.request.top_p": 0.8,
                "gen_ai.request.top_k": 16,
                "gen_ai.request.max_tokens": 200,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "PIfvaI3kNMHI1e8P-82lKA",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 52,
                "gen_ai.usage.output_tokens": 8,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_streaming(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    stream = client.models.generate_content_stream(
        model="gemini-2.0-flash",
        contents="Write a short poem about reliable telemetry.",
        config=GenerateContentConfig(max_output_tokens=60),
    )
    chunks = list(stream)
    assert all(isinstance(chunk, GenerateContentResponse) for chunk in chunks)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {
                        "type": "text",
                        "content": "Write a short poem about reliable telemetry.",
                    }
                ],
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
                        "content": """\
Across the wires, a steady stream,
Data flows, a waking dream.
No gaps, no breaks, a faithful guide,
Where sensors watch, and truths reside.

From distant lands, or depths unseen,
The story told, precise and keen.
With every pulse, a\
""",
                    }
                ],
                "finish_reason": "MAX_TOKENS",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 60,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "adffaPPkE8-A3NoPkdK1sAs",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("MAX_TOKENS",),
                "gen_ai.usage.input_tokens": 9,
                "gen_ai.usage.output_tokens": 60,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_google_genai_streaming(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    """Test async streaming generation."""
    stream = await client.aio.models.generate_content_stream(
        model="gemini-2.0-flash",
        contents="List two benefits of observability.",
        config=GenerateContentConfig(max_output_tokens=40),
    )
    collected = []
    async for chunk in stream:
        collected.append(chunk)
    assert isinstance(stream, AsyncStreamWrapper)
    assert aiter(stream.stream) is stream.stream
    await stream.close()

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "content": "List two benefits of observability."}
                ],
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
                        "content": """\
Here are two benefits of observability:

1.  **Faster Root Cause Analysis:** Observability provides a deep understanding of a system's internal state, making it easier to pinpoint the root cause of\
""",
                    }
                ],
                "finish_reason": "MAX_TOKENS",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 40,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "P4fvaPK_D8S2mNAPso6noQQ",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("MAX_TOKENS",),
                "gen_ai.usage.input_tokens": 7,
                "gen_ai.usage.output_tokens": 41,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


@pytest.mark.vcr()
def test_google_genai_streaming_with_tools(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    """Test streaming with tool calls to cover stream_wrappers tool call buffering."""
    config = GenerateContentConfig(
        tools=[
            Tool(
                function_declarations=[
                    FunctionDeclaration(
                        name="get_weather",
                        description="Get the weather for a location.",
                        parameters=Schema(
                            type=Type.OBJECT,
                            properties={
                                "location": Schema(
                                    type=Type.STRING, description="City name"
                                ),
                                "unit": Schema(
                                    type=Type.STRING, description="Temperature unit"
                                ),
                            },
                            required=["location"],
                        ),
                    )
                ]
            )
        ],
        tool_config=ToolConfig(
            function_calling_config=FunctionCallingConfig(
                mode=FunctionCallingConfigMode.ANY
            )
        ),
        max_output_tokens=100,
    )
    stream = client.models.generate_content_stream(
        model="gemini-2.0-flash",
        contents="What's the weather like in Paris?",
        config=config,
    )
    chunks = list(stream)
    assert all(isinstance(chunk, GenerateContentResponse) for chunk in chunks)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "content": "What's the weather like in Paris?"}
                ],
            }
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "",
                        "name": "get_weather",
                        "arguments": {"location": "Paris"},
                    }
                ],
                "finish_reason": "STOP",
            }
        ]
    )


@pytest.mark.vcr()
@pytest.mark.asyncio
async def test_async_google_genai_streaming_with_tools(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    """Test async streaming with tool calls to cover stream_wrappers tool call buffering."""
    config = GenerateContentConfig(
        tools=[
            Tool(
                function_declarations=[
                    FunctionDeclaration(
                        name="get_weather",
                        description="Get the weather for a location.",
                        parameters=Schema(
                            type=Type.OBJECT,
                            properties={
                                "location": Schema(
                                    type=Type.STRING, description="City name"
                                ),
                                "unit": Schema(
                                    type=Type.STRING, description="Temperature unit"
                                ),
                            },
                            required=["location"],
                        ),
                    )
                ]
            )
        ],
        tool_config=ToolConfig(
            function_calling_config=FunctionCallingConfig(
                mode=FunctionCallingConfigMode.ANY
            )
        ),
        max_output_tokens=100,
    )
    stream = await client.aio.models.generate_content_stream(
        model="gemini-2.0-flash",
        contents="What's the weather like in London?",
        config=config,
    )
    collected = []
    async for chunk in stream:
        collected.append(chunk)
    assert isinstance(stream, AsyncStreamWrapper)
    await stream.close()
    assert collected

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "content": "What's the weather like in London?"}
                ],
            }
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "",
                        "name": "get_weather",
                        "arguments": {"location": "London"},
                    }
                ],
                "finish_reason": "STOP",
            }
        ]
    )


@pytest.mark.vcr
def test_google_genai_tool_calls(
    client: Client, span_exporter: InMemorySpanExporter
) -> None:
    """Test Google GenAI with tool calls to cover argument parsing edge cases."""
    config = GenerateContentConfig(
        tools=[
            Tool(
                function_declarations=[
                    FunctionDeclaration(
                        name="get_weather",
                        description="Get weather for a location.",
                        parameters=Schema(
                            type=Type.OBJECT,
                            properties={
                                "location": Schema(
                                    type=Type.STRING, description="City name"
                                )
                            },
                            required=["location"],
                        ),
                    )
                ]
            )
        ],
        max_output_tokens=100,
    )
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents="What's the weather in Tokyo?",
        config=config,
    )
    assert isinstance(response, GenerateContentResponse)

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1

    span_data = extract_span_data(spans[0])
    attrs = span_data["attributes"]

    assert attrs.pop("gen_ai.input.messages") == snapshot(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "What's the weather in Tokyo?"}],
            }
        ]
    )
    assert attrs.pop("gen_ai.output.messages") == snapshot(
        [
            {
                "role": "assistant",
                "parts": [
                    {
                        "type": "tool_call",
                        "id": "",
                        "name": "get_weather",
                        "arguments": {"location": "Tokyo"},
                    }
                ],
                "finish_reason": "STOP",
            }
        ]
    )

    assert span_data == snapshot(
        {
            "name": "chat gemini-2.0-flash",
            "attributes": {
                "server.address": "generativelanguage.googleapis.com",
                "server.port": 443,
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": "gemini-2.0-flash",
                "gen_ai.request.max_tokens": 100,
                "gen_ai.provider.name": "google",
                "gen_ai.response.id": "aEzvaIiDF5y-vr0PmsTX0Ac",
                "gen_ai.response.model": "gemini-2.0-flash",
                "gen_ai.response.finish_reasons": ("STOP",),
                "gen_ai.usage.input_tokens": 23,
                "gen_ai.usage.output_tokens": 5,
            },
            "status": {"status_code": "UNSET", "description": None},
            "events": [],
        }
    )


def test_google_genai_instrumentation_idempotent() -> None:
    """Test that instrumentation is truly idempotent."""
    client = Client(api_key="test")

    assert not client_is_already_instrumented(client)

    instrument_google(client)
    first_create = client.models.generate_content
    first_stream = client.models.generate_content_stream

    assert client_is_already_instrumented(client)

    instrument_google(client)
    second_create = client.models.generate_content
    second_stream = client.models.generate_content_stream

    assert second_create is first_create
    assert second_stream is first_stream


def test_google_genai_uninstrument_on_non_instrumented_client() -> None:
    """Test that uninstrumentation is safe on non-instrumented clients."""
    from wrapt import FunctionWrapper
    from lilypad._internal.otel.google import uninstrument_google

    client = Client(api_key="test")

    assert not isinstance(client.models.generate_content, FunctionWrapper)

    uninstrument_google(client)

    assert not isinstance(client.models.generate_content, FunctionWrapper)
    assert not client_is_already_instrumented(client)


def test_google_genai_uninstrument_instrumented_client() -> None:
    """Test uninstrumentation of an instrumented client."""
    from wrapt import FunctionWrapper
    from lilypad._internal.otel.google import uninstrument_google

    client = Client(api_key="test")
    instrument_google(client)

    assert isinstance(client.models.generate_content, FunctionWrapper)
    assert client_is_already_instrumented(client)

    uninstrument_google(client)

    assert not isinstance(client.models.generate_content, FunctionWrapper)
    assert not client_is_already_instrumented(client)
