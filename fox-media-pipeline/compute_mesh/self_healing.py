"""Safe recurring-failure analysis; proposes fixes but never edits or executes them."""
from __future__ import annotations

from dataclasses import dataclass
from collections import Counter
from typing import Iterable


@dataclass(frozen=True)
class FailureEvent:
    component: str
    error_code: str
    occurred_at: float
    detail: str = ""

    def __post_init__(self) -> None:
        if not self.component.strip() or not self.error_code.strip():
            raise ValueError("component and error_code are required")
        if self.occurred_at < 0:
            raise ValueError("occurred_at cannot be negative")


@dataclass(frozen=True)
class RepairProposal:
    component: str
    error_code: str
    occurrences: int
    suggested_action: str
    requires_owner_approval: bool = True
    auto_applied: bool = False


# Deliberately narrow: unknown failures receive diagnosis-only proposals.
SAFE_REMEDIATIONS = {
    "STALE_TELEMETRY": "Refresh the telemetry snapshot and re-run eligibility checks.",
    "LEASE_EXPIRED": "Reconcile the expired lease; retry only unfinished idempotent chunks.",
    "ARTIFACT_HASH_MISMATCH": "Quarantine the artifact and recompute its checksum from staged bytes.",
    "PROVIDER_UNAVAILABLE": "Mark the provider unavailable and evaluate an already-approved fallback.",
    "QUOTA_LOW": "Stop dispatch to this provider and recalculate quota headroom.",
}


def propose_repairs(
    events: Iterable[FailureEvent],
    *,
    minimum_occurrences: int = 3,
    window_seconds: float = 86400,
    now: float,
) -> list[RepairProposal]:
    """Aggregate recurring failures in a time window; output human-review proposals only."""
    if minimum_occurrences < 2 or window_seconds <= 0 or now < 0:
        raise ValueError("invalid self-healing thresholds")
    counts: Counter[tuple[str, str]] = Counter()
    for event in events:
        age = now - event.occurred_at
        if 0 <= age <= window_seconds:
            counts[(event.component, event.error_code)] += 1
    proposals = []
    for (component, code), count in sorted(counts.items()):
        if count < minimum_occurrences:
            continue
        action = SAFE_REMEDIATIONS.get(
            code, "Collect a bounded diagnostic bundle and request maintainer review; do not retry blindly."
        )
        proposals.append(RepairProposal(component, code, count, action))
    return proposals
