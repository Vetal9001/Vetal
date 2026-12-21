"""Fail-closed provider and cost eligibility policy."""
from __future__ import annotations

from dataclasses import dataclass

from .models import Provider, Task


@dataclass(frozen=True)
class Eligibility:
    allowed: bool
    reason: str


def evaluate_provider(provider: Provider, task: Task) -> Eligibility:
    checks = (
        (provider.provider_status == "approved", "provider has not passed provider-status review"),
        (provider.enabled, "provider adapter is disabled"),
        (provider.owner_authorized, "provider has not been owner-authorized"),
        (provider.terms_reviewed, "provider terms have not been reviewed"),
        (provider.automation_permitted, "automation is not confirmed as permitted"),
        (provider.commercial_use_permitted, "commercial use is not confirmed as permitted"),
        (provider.free_capacity_confirmed, "free capacity is not confirmed"),
        (provider.billing_behavior_verified, "billing behavior is not verified"),
        (not provider.third_party_worker_processing or provider.owner_approved_data_transfer, "third-party asset processing lacks owner approval"),
        (not provider.requires_non_monetary_contribution or provider.non_monetary_contribution_available, "required non-monetary contribution is unavailable"),
        (not provider.requires_payment_method, "provider requires a payment method"),
        (not provider.uses_trial_or_promotional_credit, "trial/promotional credit is not zero-cost capacity"),
        (not provider.may_generate_overage, "provider may generate billable overage"),
        (task.workload.value in provider.supports_workloads, "workload is not supported"),
        (set(task.required_capabilities).issubset(set(provider.capabilities)), "required compute capabilities are unavailable"),
        (task.data_classification in provider.allowed_data_classifications, "task data classification is not allowed"),
        (provider.supports_checkpointing, "checkpointing is unavailable"),
        (provider.supports_artifact_export, "artifact export is unavailable"),
    )
    for passed, reason in checks:
        if not passed:
            return Eligibility(False, reason)
    return Eligibility(True, "eligible under the configured zero-cost policy")
