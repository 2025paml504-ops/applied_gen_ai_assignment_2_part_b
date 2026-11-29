"""Core types for the versioned Prompt Registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Type

from pydantic import BaseModel


@dataclass(frozen=True)
class PromptSpec:
    """Immutable metadata and templates for one versioned prompt."""

    name: str
    version: str
    author: str
    description: str
    input_schema: Type[BaseModel]
    output_schema: Type[BaseModel]
    system_prompt: str
    user_template: str
    token_count: int


class VersionedRegistry:
    """Stores prompt specs and resolves exact or latest prompt versions."""

    def __init__(self) -> None:
        self._specs: dict[tuple[str, str], PromptSpec] = {}

    def register(self, spec: PromptSpec) -> None:
        key = (spec.name, spec.version)
        if key in self._specs:
            raise ValueError(f"Duplicate prompt registration: {spec.name}@{spec.version}")
        self._specs[key] = spec

    def get(self, name: str, version: str | None = None) -> PromptSpec:
        if version is not None:
            try:
                return self._specs[(name, version)]
            except KeyError as exc:
                raise KeyError(f"Prompt not found: {name}@{version}") from exc

        candidates = [spec for (prompt_name, _), spec in self._specs.items() if prompt_name == name]
        if not candidates:
            raise KeyError(f"Prompt not found: {name}")
        return max(candidates, key=lambda spec: tuple(int(part) for part in spec.version.strip("v").split(".")))

    def get_prompt(self, name: str, version: str | None = None) -> PromptSpec:
        """Confluence-compatible alias for registry resolution."""
        return self.get(name, version)

    def all(self) -> tuple[PromptSpec, ...]:
        return tuple(self._specs.values())
