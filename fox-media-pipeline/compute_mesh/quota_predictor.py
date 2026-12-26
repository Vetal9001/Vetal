"""Quota trend forecasting from explicitly supplied usage snapshots."""
from __future__ import annotations

from dataclasses import dataclass
from statistics import median
from typing import Iterable


@dataclass(frozen=True)
class QuotaSample:
    observed_at: float
    remaining_units: float

    def __post_init__(self) -> None:
        if self.observed_at < 0 or self.remaining_units < 0:
            raise ValueError("quota sample values cannot be negative")


@dataclass(frozen=True)
class QuotaForecast:
    average_units_per_day: float
    exhaustion_at: float | None
    samples_used: int


def forecast_from_samples(
    samples: Iterable[QuotaSample],
    *,
    now: float,
    max_sample_age_seconds: float = 7 * 86400,
) -> QuotaForecast:
    """Use median positive burn rates; ignore quota resets and out-of-order samples."""
    if now < 0 or max_sample_age_seconds <= 0:
        raise ValueError("invalid forecast parameters")
    ordered = sorted(
        (s for s in samples if 0 <= now - s.observed_at <= max_sample_age_seconds),
        key=lambda s: s.observed_at,
    )
    rates = []
    for previous, current in zip(ordered, ordered[1:]):
        elapsed = current.observed_at - previous.observed_at
        consumed = previous.remaining_units - current.remaining_units
        if elapsed > 0 and consumed > 0:
            rates.append(consumed / elapsed * 86400.0)
    if not rates:
        return QuotaForecast(0.0, None, len(ordered))
    burn = median(rates)
    remaining = ordered[-1].remaining_units
    return QuotaForecast(burn, now + (remaining / burn) * 86400.0, len(ordered))
