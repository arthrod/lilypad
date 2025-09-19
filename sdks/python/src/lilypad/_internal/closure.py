from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Any


@dataclass(frozen=True, kw_only=True)
class DependencyInfo:
    """Represents the dependency information for a closure."""

    version: str
    """The version of the dependency."""

    extras: list[str] | None
    """The extras required for the dependency."""


@dataclass(frozen=True, kw_only=True)
class Closure:
    """Represents the closure of a function."""

    name: str
    """The name of the function."""

    signature: str
    """The signature of the function."""

    code: str
    """The code of the function."""

    hash: str
    """The hash of the closure."""

    dependencies: dict[str, DependencyInfo]
    """The dependencies of the closure."""

    @classmethod
    @lru_cache(maxsize=128)
    def from_fn(cls, fn: Callable[..., Any]) -> Closure:
        """Create a closure from a function.

        Args:
            fn: The function to analyze

        Returns:
            Closure: The closure of the function.
        """
        raise NotImplementedError("Closure.from_fn not yet implemented")
