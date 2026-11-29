"""Latency and validation metrics for the Prompt Registry benchmark."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median
from typing import Iterable


@dataclass(frozen=True)
class CaseResult:
    prompt_name: str
    first_pass_valid: bool
    repair_attempted: bool
    repair_errors: list[str]
    repaired_valid: bool
    final_valid: bool
    first_pass_latency_ms: float
    repair_latency_ms: float


@dataclass(frozen=True)
class ModelSummary:
    model: str
    first_pass_validity_pct: float
    repair_recovery_pct: float
    final_success_pct: float
    p50_latency_ms: float
    p95_latency_ms: float


class EvaluationTracker:
    """Accumulates case outcomes and computes benchmark summary metrics."""

    def __init__(self) -> None:
        self.results: list[CaseResult] = []

    def add(self, result: CaseResult) -> None:
        self.results.append(result)

    @staticmethod
    def _percent(numerator: int, denominator: int) -> float:
        return 100.0 * numerator / denominator if denominator else 0.0

    @staticmethod
    def _percentile(values: Iterable[float], percentile: float) -> float:
        ordered = sorted(values)
        if not ordered:
            return 0.0
        position = (len(ordered) - 1) * percentile / 100.0
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        fraction = position - lower
        return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction

    def summarize(self, model: str) -> ModelSummary:
        total = len(self.results)
        first_valid = sum(result.first_pass_valid for result in self.results)
        repair_needed = [result for result in self.results if not result.first_pass_valid]
        recovered = sum(result.repaired_valid for result in repair_needed)
        final_valid = sum(result.final_valid for result in self.results)
        latencies = [
            result.first_pass_latency_ms
            + (result.repair_latency_ms if not result.first_pass_valid else 0.0)
            for result in self.results
        ]
        return ModelSummary(
            model=model,
            first_pass_validity_pct=self._percent(first_valid, total),
            repair_recovery_pct=self._percent(recovered, len(repair_needed)),
            final_success_pct=self._percent(final_valid, total),
            p50_latency_ms=self._percentile(latencies, 50.0),
            p95_latency_ms=self._percentile(latencies, 95.0),
        )
