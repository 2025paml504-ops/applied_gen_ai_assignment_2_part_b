#!/usr/bin/env python3
"""Benchmark the TechDocs prompt suite against local Ollama models."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Type

from pydantic import BaseModel, ValidationError

try:
    from .registry import PROMPT_REGISTRY, PromptSpec
    from .evaluation.metrics import CaseResult, EvaluationTracker
except ImportError:
    from registry import PROMPT_REGISTRY, PromptSpec
    from evaluation.metrics import CaseResult, EvaluationTracker


DEFAULT_MODELS = (
    "qwen2.5:7b-instruct",
    "deepseek-r1:7b",
    "gpt-oss-20b",
)
OLLAMA_URL = "http://localhost:11434/api/generate"

MODEL_MAP = {
    "qwen2.5-7b": "qwen2.5:7b-instruct",
    "qwen2.5:7b": "qwen2.5:7b-instruct",
    "qwen2.5:7b-instruct": "qwen2.5:7b-instruct",
    "deepseek-r1-7b": "deepseek-r1:7b",
    "deepseek-r1:7b": "deepseek-r1:7b",
    "gpt-oss-20b": "gpt-oss:20b",
    "gpt-oss": "gpt-oss:20b",
    "gpt-oss:20b": "gpt-oss:20b",
}


def _render_template(template: str, input_schema, user_input) -> str:
  schema_str = json.dumps(input_schema.model_json_schema(), indent=2)
  user_input_str = json.dumps(user_input, indent=2)

  # Use .replace() so literal JSON curly braces in prompts don't trigger KeyError
  rendered = template.replace("{input_schema}", schema_str)
  rendered = rendered.replace("{user_input}", user_input_str)

  # If your templates also use {output_schema} or individual input fields:
  if isinstance(user_input, dict):
    for k, v in user_input.items():
      rendered = rendered.replace(f"{{{k}}}", str(v))

  return rendered

def _extract_json(raw: str) -> dict[str, Any]:
    """Extract a JSON object from a model reply, tolerating Markdown fences."""
    text = raw.strip()
    while "<think>" in text:
        start_think = text.find("<think>")
        end_think = text.find("</think>", start_think)
        if end_think < 0:
            break
        text = (text[:start_think] + text[end_think + len("</think>"):]).strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Response contains no JSON object")
    return json.loads(text[start : end + 1])


def ollama_generate(model: str, prompt: str, timeout: int = 180) -> tuple[str, float]:
    """Call Ollama's generate API and return response text and elapsed milliseconds."""
    payload_data: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "temperature": 0.0,
    }
    if "qwen" in model.lower() or "gpt-oss" in model.lower():
        payload_data["format"] = "json"
    payload = json.dumps(payload_data, default=str).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        print(f"\n[ERROR] Failed calling Ollama ({model}): {exc.reason}", flush=True)
        raise RuntimeError(f"Cannot reach Ollama at {OLLAMA_URL}: {exc.reason}") from exc
    except Exception as exc:
        print(f"\n[ERROR] Failed calling Ollama ({model}): {exc}", flush=True)
        raise
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    response_text = body.get("response")
    if not isinstance(response_text, str):
        raise RuntimeError("Ollama returned a response without a string 'response' field")
    return response_text, elapsed_ms


def validate_response(raw: str, output_schema: Type[BaseModel]) -> tuple[bool, BaseModel | None, list[dict[str, Any]]]:
    """Parse and strictly validate a raw model response."""
    try:
        payload = _extract_json(raw)
        result = output_schema.model_validate(payload)
        return True, result, []
    except (json.JSONDecodeError, ValueError, ValidationError) as exc:
        if isinstance(exc, ValidationError):
            clean_errors = []
            for err in exc.errors(include_url=False):
                clean_err = dict(err)
                if "ctx" in clean_err and isinstance(clean_err["ctx"], dict):
                    clean_err["ctx"] = {
                        key: str(value) for key, value in clean_err["ctx"].items()
                    }
                clean_errors.append(clean_err)
            return False, None, clean_errors
        return False, None, [{"type": "json_invalid", "msg": str(exc), "loc": []}]


def build_repair_prompt(spec: PromptSpec, original_prompt: str, raw: str, errors: list[dict[str, Any]]) -> str:
    """Build a deterministic second-pass correction request."""
    return (
        original_prompt
        + "\n\nSELF-HEALING REPAIR PASS\n"
        + "The previous response failed strict Pydantic validation. Return only a corrected JSON object.\n"
        + "PREVIOUS RESPONSE:\n" + raw + "\n"
        + "VALIDATION ERRORS:\n" + json.dumps(errors, indent=2, ensure_ascii=False, default=str) + "\n"
        + "Correct every error exactly. Do not add explanatory text or Markdown fences."
    )


def benchmark_model(model: str, golden_cases: list[dict[str, Any]]) -> EvaluationTracker:
    resolved_model = MODEL_MAP.get(model.strip(), model.strip())
    tracker = EvaluationTracker()
    for idx, case in enumerate(golden_cases):
        prompt_id = str(case.get("prompt_id", case.get("prompt_name", "unknown")))
        print(
            f"[{idx + 1}/{len(golden_cases)}] Evaluating {case['id']} ({prompt_id})...",
            end=" ",
            flush=True,
        )
        spec = PROMPT_REGISTRY.get(str(case["prompt_name"]))
        try:
            input_model = spec.input_schema.model_validate(case["input"])
        except ValidationError as exc:
            raise RuntimeError(f"Golden case {case['id']} has invalid input: {exc.errors(include_url=False)}") from exc

        original_prompt = spec.system_prompt + "\n\n" + _render_template(
            spec.user_template, spec.input_schema, input_model.model_dump(mode="json")
        )
        raw, first_ms = ollama_generate(resolved_model, original_prompt)
        first_valid, _, first_errors = validate_response(raw, spec.output_schema)

        repaired_valid = False
        repair_attempted = not first_valid
        repair_ms = 0.0
        repair_errors = [
            f"{error.get('loc', [])}: {error.get('msg', str(error))}"
            for error in first_errors
        ]
        if repair_attempted:
            repair_prompt = build_repair_prompt(spec, original_prompt, raw, first_errors)
            repaired_raw, repair_ms = ollama_generate(resolved_model, repair_prompt)
            repaired_valid, _, repair_validation_errors = validate_response(repaired_raw, spec.output_schema)
            if not repaired_valid:
                repair_errors.extend(
                    f"repair: {error.get('loc', [])}: {error.get('msg', str(error))}"
                    for error in repair_validation_errors
                )

        print(
            f"Valid: {first_valid}, Repaired: {repaired_valid}, "
            f"Latency: {first_ms + repair_ms:.1f}ms",
            flush=True,
        )

        tracker.add(CaseResult(
            prompt_name=spec.name,
            first_pass_valid=first_valid,
            repair_attempted=repair_attempted,
            repair_errors=repair_errors,
            repaired_valid=repaired_valid,
            final_valid=first_valid or repaired_valid,
            first_pass_latency_ms=first_ms,
            repair_latency_ms=repair_ms,
        ))
    return tracker


def print_table(summaries: list) -> None:
    header = f"{'Model':34} {'First-Pass':>12} {'Repair':>10} {'Final':>10} {'P50 ms':>12} {'P95 ms':>12}"
    print(header)
    print("-" * len(header))
    for summary in summaries:
        print(
            f"{summary.model:34} "
            f"{summary.first_pass_validity_pct:11.1f}% "
            f"{summary.repair_recovery_pct:9.1f}% "
            f"{summary.final_success_pct:9.1f}% "
            f"{summary.p50_latency_ms:11.0f} "
            f"{summary.p95_latency_ms:11.0f}"
        )


def main() -> int:
    global OLLAMA_URL
    parser = argparse.ArgumentParser(description="Run Part B Ollama benchmark")
    parser.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS), help="Ollama model tags")
    parser.add_argument("--golden-set", type=Path, default=Path(__file__).parent / "evaluation" / "golden_set.json")
    parser.add_argument("--ollama-url", default=OLLAMA_URL)
    args = parser.parse_args()

    OLLAMA_URL = args.ollama_url
    try:
        with args.golden_set.open("r", encoding="utf-8") as handle:
            golden_cases = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Failed to load golden set: {exc}", file=sys.stderr)
        return 2

    summaries = []
    print(f"Loaded {len(golden_cases)} cases.", flush=True)
    for model in args.models:
        resolved_model = MODEL_MAP.get(model.strip(), model.strip())
        print(f"Benchmarking {resolved_model} ({len(golden_cases)} cases)...", flush=True)
        try:
            tracker = benchmark_model(resolved_model, golden_cases)
            summaries.append(tracker.summarize(resolved_model))
        except RuntimeError as exc:
            print(f"\n[ERROR] Failed calling Ollama ({resolved_model}): {exc}", flush=True)
            print(f"Model {resolved_model} failed: {exc}", file=sys.stderr, flush=True)

    if not summaries:
        return 1
    print_table(summaries)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
