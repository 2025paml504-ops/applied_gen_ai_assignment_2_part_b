"""Core types for the versioned Prompt Registry."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Dict, List, Type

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
    task_type: str = "general"
    created_at: str = "2026-11-29"
    changelog: List[Dict[str, Any]] | None = None
    default_params: Dict[str, Any] | None = None
    model_variants: Dict[str, Dict[str, Any]] | None = None

    @property
    def owner(self) -> str:
        return self.author

    @property
    def template(self) -> str:
        return self.system_prompt + "\n\n" + self.user_template


class VersionedRegistry:
    """Stores prompt specs and resolves exact or latest prompt versions."""

    def __init__(self) -> None:
        self._specs: dict[tuple[str, str], PromptSpec] = {}

    def register(self, spec: PromptSpec) -> None:
        key = (spec.name, spec.version)
        if key in self._specs:
            raise ValueError(f"Duplicate prompt registration: {spec.name}@{spec.version}")
        self._specs[key] = spec

    def get(self, name: str, version: str | None = None, model: str | None = None) -> PromptSpec:
        if version is not None:
            try:
                spec = self._specs[(name, version)]
            except KeyError as exc:
                raise KeyError(f"Prompt not found: {name}@{version}") from exc
        else:
            candidates = [spec for (prompt_name, _), spec in self._specs.items() if prompt_name == name]
            if not candidates:
                raise KeyError(f"Prompt not found: {name}")
            spec = max(candidates, key=lambda item: tuple(int(part) for part in item.version.strip("v").split(".")))

        if model:
            variants = spec.model_variants or {}
            model_variants = variants.get(model)
            if model_variants is None:
                normalized = model.lower()
                model_variants = next(
                    (settings for key, settings in variants.items() if key.lower() in normalized),
                    {},
                )
            params = dict(spec.default_params or {})
            params.update(model_variants)
            params["model"] = model
            spec = replace(spec, default_params=params)
        return spec

    def get_prompt(self, name: str, version: str | None = None, model: str | None = None) -> PromptSpec:
        """Confluence-compatible alias for registry resolution."""
        return self.get(name, version, model)

    def all(self) -> tuple[PromptSpec, ...]:
        return tuple(self._specs.values())
