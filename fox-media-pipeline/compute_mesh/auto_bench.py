"""Deterministic benchmark aggregation; never starts provider workloads."""
from __future__ import annotations

from dataclasses import dataclass
from statistics import median
from typing import Iterable


@dataclass(frozen=True)
class BenchmarkObservation:
    provider_id: str
    workload: str
    completed_units: float
    duration_seconds: float
    observed_at: float
    sample_id: str

    def __post_init__(self) -> None:
        if not self.provider_id.strip() or not self.workload.strip() or not self.sample_id.strip():
            raise ValueError("provider_id, workload and sample_id are required")
        if self.completed_units <= 0 or self.duration_seconds <= 0:
            raise ValueError("benchmark units and duration must be positive")
        if self.observed_at < 0:
            raise ValueError("observed_at cannot be negative")

    @property
    def throughput(self) -> float:
        return self.completed_units / self.duration_seconds


@dataclass(frozen=True)
class BenchmarkScore:
    provider_id: str
    workload: str
    median_units_per_second: float
    normalized_score: float
    sample_count: int


def rank_benchmarks(
    observations: Iterable[BenchmarkObservation],
    workload: str,
    now: float,
    *,
    authorized_provider_ids: frozenset[str],
    max_age_seconds: float = 7 * 86400,
    minimum_samples: int = 2,
) -> list[BenchmarkScore]:
    """Rank fresh samples only for explicitly authorized providers.

    Scores are relative (best eligible median throughput = 100), not hardware claims.
    """
    if not workload.strip() or now < 0 or max_age_seconds <= 0 or minimum_samples < 1:
        raise ValueError("invalid benchmark ranking parameters")
    grouped: dict[str, list[float]] = {}
    seen: set[str] = set()
    for item in observations:
        if item.sample_id in seen:
            continue
        seen.add(item.sample_id)
        age = now - item.observed_at
        if item.provider_id not in authorized_provider_ids or item.workload != workload:
            continue
        if age < 0 or age > max_age_seconds:
            continue
        grouped.setdefault(item.provider_id, []).append(item.throughput)
    medians = {
        provider: median(values)
        for provider, values in grouped.items()
        if len(values) >= minimum_samples
    }
    if not medians:
        return []
    best = max(medians.values())
    return [
        BenchmarkScore(provider, workload, rate, (rate / best) * 100.0, len(grouped[provider]))
        for provider, rate in sorted(medians.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
