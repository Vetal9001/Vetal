"""FOX COMPUTE MESH: zero-cost, provider-agnostic task scheduling core."""
from .models import Provider, Task, TaskState, Workload
from .resource_intel import ResourceRequest, ResourceSnapshot, rank_resources
from .render_planner import FrameChunk, FrameWorker, plan_frame_chunks
from .scheduler import ComputeMesh
from .executor import execute_local_dispatch
from .state_store import StateStore
from .watchdog import WatchdogRunner
from .auto_bench import BenchmarkObservation, BenchmarkScore, rank_benchmarks
from .quota_predictor import QuotaForecast, QuotaSample, forecast_from_samples
from .resource_hunter import CandidateAssessment, CandidateStatus, ResourceCandidate, assess_candidate
from .self_healing import FailureEvent, RepairProposal, propose_repairs
from .intelligence import RobocopIntelligence
from .provider_adapters import (AdapterBlocked, LiveApproval, ProviderResponse, CloudflareWorkersAIAdapter, HuggingFaceZeroGPUAdapter)

__all__ = [
    "Provider", "Task", "TaskState", "Workload", "ComputeMesh", "StateStore", "execute_local_dispatch",
    "WatchdogRunner", "ResourceRequest", "ResourceSnapshot", "rank_resources",
    "FrameChunk", "FrameWorker", "plan_frame_chunks",
    "BenchmarkObservation", "BenchmarkScore", "rank_benchmarks",
    "QuotaForecast", "QuotaSample", "forecast_from_samples",
    "CandidateAssessment", "CandidateStatus", "ResourceCandidate", "assess_candidate",
    "FailureEvent", "RepairProposal", "propose_repairs", "RobocopIntelligence",
    "AdapterBlocked", "LiveApproval", "ProviderResponse", "CloudflareWorkersAIAdapter", "HuggingFaceZeroGPUAdapter",
]
