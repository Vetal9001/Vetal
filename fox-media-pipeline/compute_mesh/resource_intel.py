"""Fail-closed resource ranking and free-quota forecasting primitives."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable


@dataclass(frozen=True)
class ResourceSnapshot:
    provider_id: str
    observed_at: float
    online: bool
    owner_authorized: bool
    terms_approved: bool
    automation_approved: bool
    commercial_use_approved: bool
    billing_verified: bool
    zero_cost_confirmed: bool
    may_overage: bool
    capabilities: frozenset[str]
    free_cpu_cores: float = 0.0
    free_ram_gb: float = 0.0
    free_gpu_memory_gb: float = 0.0
    quota_remaining_seconds: float = 0.0
    startup_seconds: float = 0.0
    queue_seconds: float = 0.0


@dataclass(frozen=True)
class ResourceRequest:
    required_capabilities: frozenset[str]
    estimated_runtime_seconds: float
    minimum_cpu_cores: float = 0.0
    minimum_ram_gb: float = 0.0
    minimum_gpu_memory_gb: float = 0.0
    quota_safety_seconds: float = 60.0


@dataclass(frozen=True)
class ResourceChoice:
    provider_id: str
    estimated_finish_seconds: float
    quota_headroom_seconds: float
    score: float


def rank_resources(
    snapshots: Iterable[ResourceSnapshot],
    request: ResourceRequest,
    now: float,
    max_snapshot_age_seconds: float = 30.0,
) -> list[ResourceChoice]:
    """Rank only fresh, authorized, verified zero-cost resources that fit the task."""
    if request.estimated_runtime_seconds <= 0:
        raise ValueError("estimated_runtime_seconds must be positive")
    if max_snapshot_age_seconds <= 0:
        raise ValueError("max_snapshot_age_seconds must be positive")
    choices: list[ResourceChoice] = []
    for item in snapshots:
        age = now - item.observed_at
        if age < 0 or age > max_snapshot_age_seconds:
            continue
        if not (
            item.online
            and item.owner_authorized
            and item.terms_approved
            and item.automation_approved
            and item.commercial_use_approved
            and item.billing_verified
            and item.zero_cost_confirmed
            and not item.may_overage
        ):
            continue
        if not request.required_capabilities.issubset(item.capabilities):
            continue
        if item.free_cpu_cores < request.minimum_cpu_cores:
            continue
        if item.free_ram_gb < request.minimum_ram_gb:
            continue
        if item.free_gpu_memory_gb < request.minimum_gpu_memory_gb:
            continue
        required_quota = request.estimated_runtime_seconds + request.quota_safety_seconds
        if item.quota_remaining_seconds < required_quota:
            continue
        finish = item.startup_seconds + item.queue_seconds + request.estimated_runtime_seconds
        headroom = item.quota_remaining_seconds - request.estimated_runtime_seconds
        # Lower is better; stale telemetry and tight quota are rejected before scoring.
        quota_penalty = request.estimated_runtime_seconds / max(headroom, 1.0)
        score = finish + (quota_penalty * 10.0)
        choices.append(ResourceChoice(item.provider_id, finish, headroom, score))
    return sorted(choices, key=lambda choice: (choice.score, choice.provider_id))


def forecast_quota_exhaustion(
    remaining_units: float,
    observed_at: float,
    average_units_per_day: float,
) -> float | None:
    """Return forecast Unix timestamp; None means no positive observed burn rate."""
    if remaining_units < 0 or average_units_per_day < 0:
        raise ValueError("quota values cannot be negative")
    if average_units_per_day == 0:
        return None
    return observed_at + (remaining_units / average_units_per_day) * 86400.0


def utc_timestamp(value: float) -> str:
    return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
