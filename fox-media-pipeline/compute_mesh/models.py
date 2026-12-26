"""Typed domain models for FOX COMPUTE MESH."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Workload(str, Enum):
    BLENDER_EEVEE = "blender_eevee"
    BLENDER_CYCLES = "blender_cycles"
    CPU_PYTHON = "cpu_python"
    FFMPEG = "ffmpeg"
    AI_INFERENCE = "ai_inference"


class TaskState(str, Enum):
    QUEUED = "QUEUED"
    ELIGIBILITY_CHECK = "ELIGIBILITY_CHECK"
    READY = "READY"
    RUNNING = "RUNNING"
    CHECKPOINTED = "CHECKPOINTED"
    RETRYABLE_FAILURE = "RETRYABLE_FAILURE"
    VERIFYING = "VERIFYING"
    SUCCEEDED = "SUCCEEDED"
    BLOCKED_POLICY = "BLOCKED_POLICY"
    BLOCKED_COST = "BLOCKED_COST"
    FAILED_FINAL = "FAILED_FINAL"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class Provider:
    provider_id: str
    display_name: str
    enabled: bool = False
    owner_authorized: bool = False
    terms_reviewed: bool = False
    automation_permitted: bool = False
    commercial_use_permitted: bool = False
    free_capacity_confirmed: bool = False
    billing_behavior_verified: bool = False
    provider_status: str = "candidate"
    third_party_worker_processing: bool = False
    owner_approved_data_transfer: bool = False
    requires_non_monetary_contribution: bool = False
    non_monetary_contribution_available: bool = False
    requires_payment_method: bool = False
    uses_trial_or_promotional_credit: bool = False
    may_generate_overage: bool = True
    supports_workloads: tuple[str, ...] = ()
    capabilities: tuple[str, ...] = ()
    allowed_data_classifications: tuple[str, ...] = ("public",)
    supports_checkpointing: bool = False
    supports_artifact_export: bool = False
    priority: int = 100
    max_concurrent_tasks: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Task:
    task_id: str
    idempotency_key: str
    workload: Workload
    chunks: tuple[str, ...]
    required_capabilities: tuple[str, ...] = ()
    data_classification: str = "public"
    max_attempts_per_chunk: int = 2
    state: TaskState = TaskState.QUEUED
    completed_chunks: dict[str, str] = field(default_factory=dict)
    attempts: dict[str, int] = field(default_factory=dict)
    active_provider: str | None = None
    active_lease_id: str | None = None
    failed_providers: set[str] = field(default_factory=set)
    blocked_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.task_id.strip() or not self.idempotency_key.strip():
            raise ValueError("task_id and idempotency_key are required")
        if not self.chunks or len(set(self.chunks)) != len(self.chunks):
            raise ValueError("chunks must be non-empty and unique")
        if self.max_attempts_per_chunk < 1:
            raise ValueError("max_attempts_per_chunk must be >= 1")
