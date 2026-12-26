"""Unified ROBOCOP intelligence facade for WATCHDOG and DISPATCHER.

All intelligence is advisory or ranking-only. Provider eligibility remains enforced
by ComputeMesh policy; no provider discovery, network calls, mutation or activation occurs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .auto_bench import BenchmarkObservation, BenchmarkScore, rank_benchmarks
from .models import Task
from .quota_predictor import QuotaForecast, QuotaSample, forecast_from_samples
from .resource_hunter import CandidateAssessment, ResourceCandidate, assess_candidate
from .resource_intel import ResourceRequest, ResourceSnapshot, rank_resources
from .scheduler import ComputeMesh
from .self_healing import FailureEvent, RepairProposal, propose_repairs


@dataclass
class RobocopIntelligence:
    mesh: ComputeMesh
    failure_events: list[FailureEvent] = field(default_factory=list)

    def dispatch(
        self,
        task_id: str,
        request: ResourceRequest,
        snapshots: Iterable[ResourceSnapshot],
        *,
        now: float,
        benchmarks: Iterable[BenchmarkObservation] = (),
    ) -> dict[str, list[str]]:
        """Dispatch only to policy-eligible providers present in fresh resource ranking."""
        resource_choices = rank_resources(snapshots, request, now)
        if not resource_choices:
            task = self.mesh.tasks[task_id]
            task.blocked_reason = "ROBOCOP: no fresh, verified zero-cost resource fits this workload"
            self.mesh._audit("robocop_dispatch_blocked", task_id, task.blocked_reason)
            self.mesh._persist_task(task)
            return {}
        authorized = frozenset(choice.provider_id for choice in resource_choices)
        task = self.mesh.tasks[task_id]
        bench_scores = rank_benchmarks(
            benchmarks, task.workload.value, now, authorized_provider_ids=authorized
        )
        bench_order = {item.provider_id: index for index, item in enumerate(bench_scores)}
        resource_score = {item.provider_id: item.score for item in resource_choices}
        preferred = tuple(sorted(
            authorized,
            key=lambda provider_id: (
                resource_score[provider_id],
                bench_order.get(provider_id, len(bench_order)),
                provider_id,
            ),
        ))
        return self.mesh.dispatch_plan(task_id, preferred_provider_ids=preferred)

    def quota_forecast(self, samples: Iterable[QuotaSample], *, now: float) -> QuotaForecast:
        return forecast_from_samples(samples, now=now)

    def screen_candidate(self, candidate: ResourceCandidate) -> CandidateAssessment:
        return assess_candidate(candidate)

    def record_watchdog_failures(self, failed_task_ids: list[str], *, now: float) -> None:
        for task_id in failed_task_ids:
            self.failure_events.append(
                FailureEvent("watchdog", "LEASE_EXPIRED", now, detail=f"task={task_id}")
            )

    def repair_proposals(self, *, now: float) -> list[RepairProposal]:
        return propose_repairs(self.failure_events, now=now)

    def benchmark_report(
        self,
        observations: Iterable[BenchmarkObservation],
        workload: str,
        *,
        now: float,
        authorized_provider_ids: frozenset[str],
    ) -> list[BenchmarkScore]:
        return rank_benchmarks(
            observations, workload, now, authorized_provider_ids=authorized_provider_ids
        )
