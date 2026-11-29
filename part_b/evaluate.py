"""Evaluation entry points and explicit per-case repair telemetry."""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Iterable

from .evaluation.metrics import CaseResult, EvaluationTracker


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


def resolve_model(model: str) -> str:
    """Resolve common Ollama model aliases to canonical tags."""
    return MODEL_MAP.get(model.strip(), model.strip())


def clean_model_name(model: str) -> str:
    """Return a filesystem-safe model name for result filenames."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", model.strip())
    return cleaned.strip("-") or "model"


def run_evaluation(model: str, golden_cases: list[dict], benchmark) -> EvaluationTracker:
    """Run a benchmark callable and return the tracker containing case telemetry."""
    resolved_model = resolve_model(model)
    print(
        f"Loaded {len(golden_cases)} cases. Target model: {resolved_model}",
        flush=True,
    )
    return benchmark(resolved_model, golden_cases)


def load_golden_set(path: Path | str) -> list[dict]:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("Golden set must contain a JSON list")
    return data


def telemetry_rows(results: Iterable[CaseResult]) -> list[dict]:
    """Return explicit validation and repair telemetry for reporting or tests."""
    return [
        {
            "prompt_name": result.prompt_name,
            "repair_attempted": result.repair_attempted,
            "repair_errors": list(result.repair_errors),
            "first_pass_valid": result.first_pass_valid,
            "repaired_valid": result.repaired_valid,
            "latency_ms": result.first_pass_latency_ms + result.repair_latency_ms,
        }
        for result in results
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate TechDocs prompts against Ollama")
    parser.add_argument("--model", default="qwen2.5:7b-instruct")
    parser.add_argument(
        "--golden-set",
        type=Path,
        default=Path(__file__).parent / "evaluation" / "golden_set.json",
    )
    parser.add_argument(
        "--prompt-version",
        default="canonical",
        help="Prompt version or alias to evaluate",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("eval/results"),
        help="Directory where evaluation JSON/CSV results are saved",
    )
    args = parser.parse_args()
    resolved_model = resolve_model(args.model)

    try:
        cases = load_golden_set(args.golden_set)
        print(f"Loaded {len(cases)} cases. Target model: {resolved_model}", flush=True)

        from .run_part_b import benchmark_model, print_table

        tracker = benchmark_model(resolved_model, cases)
        summary = tracker.summarize(resolved_model)
        print_table([summary])

        output_dir = args.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        model_clean = clean_model_name(resolved_model)

        version_tag = getattr(args, "prompt_version", "canonical").replace(".", "_")
        csv_filename = f"results_{model_clean}_{version_tag}.csv"
        csv_path = output_dir / csv_filename
        rows = telemetry_rows(tracker.results)
        fieldnames = [
            "prompt_name",
            "repair_attempted",
            "repair_errors",
            "first_pass_valid",
            "repaired_valid",
            "latency_ms",
        ]
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                csv_row = dict(row)
                csv_row["repair_errors"] = json.dumps(csv_row["repair_errors"])
                writer.writerow(csv_row)

        summary_payload = asdict(summary)
        summary_payload["prompt_version"] = args.prompt_version
        summary_payload["model_clean"] = model_clean
        json_filename = f"summary_{model_clean}_{version_tag}.json"
        json_path = output_dir / json_filename
        with json_path.open("w", encoding="utf-8") as handle:
            json.dump(summary_payload, handle, indent=2)

        print(f"Wrote {csv_path}", flush=True)
        print(f"Wrote {json_path}", flush=True)
        return 0
    except Exception as exc:
        print(
            f"\n[ERROR] Failed calling Ollama ({resolved_model}): {exc}",
            flush=True,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "MODEL_MAP",
    "resolve_model",
    "clean_model_name",
    "run_evaluation",
    "load_golden_set",
    "telemetry_rows",
]
