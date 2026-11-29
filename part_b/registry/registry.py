"""Prompt registry with SemVer YAML manifests and compatibility retrieval APIs."""

from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import Any

from .prompts import PROMPT_REGISTRY


MODEL_FORMATS = {
    "qwen": {"response_format": "json_object"},
    "deepseek-r1": {"strip_think_tags": True},
    "gpt-oss": {"format": "json"},
}


class PromptRegistry:
    """Loads versioned prompt manifests and exposes the supported registry API."""

    def __init__(self, manifest_root: str | Path | None = None) -> None:
        self.manifest_root = Path(manifest_root) if manifest_root else Path(__file__).parent / "prompts"
        self._versions = {
            "techdocs_audit": ("2.1.0", "2.0.0"),
            "runbook_triage": ("1.4.0",),
            "architecture_contract": ("1.3.0",),
            "remediation_patch": ("1.2.0",),
        }

    def get(self, prompt_id: str, version: str | None = None, model: str | None = None) -> Any:
        return self.get_prompt(prompt_id, version, model)

    def get_prompt(self, prompt_id: str, version: str | None = None, model: str | None = None) -> Any:
        if version == "canonical" or version is None:
            version = self._versions.get(prompt_id, (None,))[0]
        manifest = self._load_manifest(prompt_id, version)
        if model:
            variants = manifest.get("model_variants", {})
            model_settings = variants.get(model)
            if model_settings is None:
                normalized = model.lower()
                model_settings = next(
                    (settings for key, settings in variants.items() if key.lower() in normalized),
                    {},
                )
            manifest["resolved_model"] = model
            manifest["resolved_model_params"] = {
                **manifest.get("default_params", {}),
                **model_settings,
            }
        return manifest

    def render(self, prompt_id: str, version: str, model_id: str, **kwargs: Any) -> str:
        manifest = self.get_prompt(prompt_id, version)
        template = str(manifest.get("system_prompt", "") + "\n\n" + manifest.get("user_template", ""))
        try:
            from string import Formatter
            required = {field_name for _, field_name, _, _ in Formatter().parse(template) if field_name}
            missing = required.difference(kwargs)
            if missing:
                raise KeyError(f"Missing StrictUndefined variables: {sorted(missing)}")
            rendered = template.format(**kwargs)
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Cannot strictly render {prompt_id}@{version}: {exc}") from exc

        model_lower = model_id.lower()
        if "qwen" in model_lower:
            manifest["model_format"] = MODEL_FORMATS["qwen"]
        elif "deepseek-r1" in model_lower:
            manifest["model_format"] = MODEL_FORMATS["deepseek-r1"]
        elif "gpt-oss" in model_lower:
            manifest["model_format"] = MODEL_FORMATS["gpt-oss"]
        return rendered

    def get_schema(self, prompt_id: str, version: str, kind: str) -> dict[str, Any]:
        manifest = self.get_prompt(prompt_id, version)
        kind = kind.lower()
        if kind not in ("input", "output"):
            raise ValueError("kind must be 'input' or 'output'")
        schema_name = manifest.get(f"{kind}_schema")
        if not schema_name:
            raise KeyError(f"No {kind} schema for {prompt_id}@{version}")
        return {"schema_name": schema_name}

    def get_diff(self, prompt_id: str, v_from: str, v_to: str) -> str:
        before = self._load_manifest(prompt_id, v_from)
        after = self._load_manifest(prompt_id, v_to)
        before_text = json.dumps(before, indent=2, sort_keys=True)
        after_text = json.dumps(after, indent=2, sort_keys=True)
        return "\n".join(difflib.unified_diff(
            before_text.splitlines(), after_text.splitlines(),
            fromfile=f"{prompt_id}@{v_from}", tofile=f"{prompt_id}@{v_to}", lineterm=""
        ))

    def list_prompts(self, tag: str | None = None) -> list[dict[str, str]]:
        inventory: list[dict[str, str]] = []
        for prompt_id, versions in self._versions.items():
            canonical = versions[0]
            manifest = self._load_manifest(prompt_id, canonical)
            tags = manifest.get("tags", [])
            if tag and tag not in tags:
                continue
            inventory.append({
                "prompt_id": prompt_id,
                "version": canonical,
                "role": manifest.get("role", ""),
                "tags": ",".join(tags),
            })
        return inventory

    def _load_manifest(self, prompt_id: str, version: str) -> dict[str, Any]:
        path = self.manifest_root / prompt_id / f"{version}.yaml"
        if not path.exists():
            raise KeyError(f"Prompt manifest not found: {prompt_id}@{version}")
        text = path.read_text(encoding="utf-8")
        try:
            import yaml
            data = yaml.safe_load(text)
        except ImportError:
            data = self._parse_simple_yaml(text)
        if not isinstance(data, dict):
            raise ValueError(f"Invalid prompt manifest: {path}")
        return data

    @staticmethod
    def _parse_simple_yaml(text: str) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for line in text.splitlines():
            if ":" in line and not line.lstrip().startswith("-"):
                key, value = line.split(":", 1)
                data[key.strip()] = value.strip().strip('"')
        return data


__all__ = ["PromptRegistry", "MODEL_FORMATS"]
