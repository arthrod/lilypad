"""Session context management for grouping traces."""

from __future__ import annotations

import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass

from .types import Jsonable

SESSION_HEADER_NAME = "Lilypad-Session-Id"

SESSION_CONTEXT: ContextVar[SessionContext | None] = ContextVar(
    "SESSION_CONTEXT", default=None
)


@dataclass
class SessionContext:
    """Represents a session context for grouping related traces."""

    id: str | None = None
    """Unique identifier for the session. Auto-generated if not provided."""

    attributes: dict[str, Jsonable] | None = None
    """Optional JSON-serializable metadata associated with the session."""

    def __post_init__(self) -> None:
        """Initialize session context, generating ID if needed.

        Raises:
            ValueError: If session ID is an empty string or not a string type.
        """
        if self.id is None:
            self.id = str(uuid.uuid4())
        elif not isinstance(self.id, str) or not self.id:
            raise ValueError("Session ID must be a non-empty string")


@contextmanager
def session(
    *, id: str | None = None, attributes: dict[str, Jsonable] | None = None
) -> Iterator[SessionContext]:
    """Context manager for setting session context.

    Sessions are used to group related traces together. The session ID and
    optional attributes are automatically propagated to all spans created
    within the session context and are included in outgoing HTTP requests.

    Args:
        id: Unique identifier for the session. If not provided, a UUID will be
            automatically generated.
        attributes: Optional dictionary of JSON-serializable attributes to
            attach to the session.

    Example:
        ```python
        # With explicit ID
        with lilypad.session(id="user-123") as ctx:
            print(ctx.id)  # "user-123"
            result = requests.get("https://api.example.com")

        # With auto-generated ID
        with lilypad.session() as ctx:
            print(ctx.id)  # Auto-generated UUID
            result = requests.get("https://api.example.com")

        # Nested sessions override parent session
        with lilypad.session(id="1"):
            # Session ID: 1
            with lilypad.session(id="2"):
                # Session ID: 2
            # Session ID: 1
        ```
    """
    session_ctx = SessionContext(id=id, attributes=attributes)
    token: Token[SessionContext | None] = SESSION_CONTEXT.set(session_ctx)
    try:
        yield session_ctx
    finally:
        SESSION_CONTEXT.reset(token)


def current_session() -> SessionContext | None:
    """Get the current session context if one is active.

    Returns:
        The active SessionContext or None if no session is active.

    Example:
        ```python
        with lilypad.session(id="user-123"):
            ctx = lilypad.current_session()
            print(ctx.id)  # "user-123"

        ctx = lilypad.current_session()
        print(ctx)  # None
        ```
    """
    return SESSION_CONTEXT.get()


def extract_session_id(headers: Mapping[str, str | list[str]]) -> str | None:
    """Extract session ID from carrier headers.

    Performs case-insensitive header name matching and handles both string
    and list[str] header values.

    Args:
        headers: Dictionary of HTTP headers or similar carrier data.

    Returns:
        The extracted session ID or None if not present.

    Example:
        ```python
        headers = {"lilypad-session-id": "session-123"}
        session_id = extract_session_id(headers)
        print(session_id)  # "session-123"
        ```
    """
    normalized_headers = {key.lower(): value for key, value in headers.items()}
    header_name_lower = SESSION_HEADER_NAME.lower()

    if header_name_lower not in normalized_headers:
        return None

    value = normalized_headers[header_name_lower]

    if isinstance(value, list):
        if len(value) > 0:
            return value[0]
        return None

    return value if value else None


__all__ = [
    "SESSION_HEADER_NAME",
    "SessionContext",
    "current_session",
    "extract_session_id",
    "session",
]
