"""Type definitions for Lilypad SDK tracing and capabilities."""

from typing import Mapping, ParamSpec, Sequence, TypeAlias
from typing_extensions import TypeVar

P = ParamSpec("P")
R = TypeVar("R", infer_variance=True)

Jsonable: TypeAlias = (
    None | str | int | float | bool | Sequence["Jsonable"] | Mapping[str, "Jsonable"]
)
"""Simple type alias for JSON-serializable types."""
