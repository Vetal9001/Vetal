"""Fail-closed intake screening for discovered resource candidates."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from urllib.parse import urlparse


class CandidateStatus(str, Enum):
    NEEDS_REVIEW = "NEEDS_REVIEW"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class ResourceCandidate:
    provider_id: str
    provider_name: str
    source_url: str
    terms_url: str
    discovered_at: float
    payment_method_required: bool | None = None
    trial_credit_only: bool | None = None
    overage_possible: bool | None = None
    automation_permitted: bool | None = None
    commercial_use_permitted: bool | None = None


@dataclass(frozen=True)
class CandidateAssessment:
    provider_id: str
    status: CandidateStatus
    blockers: tuple[str, ...]
    next_step: str


def _https_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


def assess_candidate(candidate: ResourceCandidate) -> CandidateAssessment:
    """Screen metadata only. Missing evidence blocks eligibility; no provider is activated."""
    blockers: list[str] = []
    if not candidate.provider_id.strip() or not candidate.provider_name.strip():
        blockers.append("missing_provider_identity")
    if not _https_url(candidate.source_url):
        blockers.append("source_url_not_https")
    if not _https_url(candidate.terms_url):
        blockers.append("terms_url_not_https")
    if candidate.discovered_at < 0:
        blockers.append("invalid_discovery_timestamp")
    if candidate.payment_method_required is not False:
        blockers.append("payment_method_not_proven_absent")
    if candidate.trial_credit_only is not False:
        blockers.append("permanent_free_capacity_not_proven")
    if candidate.overage_possible is not False:
        blockers.append("overage_not_proven_impossible")
    if candidate.automation_permitted is not True:
        blockers.append("automation_permission_not_verified")
    if candidate.commercial_use_permitted is not True:
        blockers.append("commercial_permission_not_verified")
    if blockers:
        return CandidateAssessment(
            candidate.provider_id, CandidateStatus.BLOCKED, tuple(blockers),
            "Keep disabled; obtain current primary-source evidence and independent review.",
        )
    return CandidateAssessment(
        candidate.provider_id, CandidateStatus.NEEDS_REVIEW, (),
        "Independent terms, billing and operational review plus explicit owner authorization are still required.",
    )
