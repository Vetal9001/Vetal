"""Adaptive contiguous frame chunk planning for distributed renders."""
from __future__ import annotations

from dataclasses import dataclass
from math import floor
from typing import Iterable


@dataclass(frozen=True)
class FrameWorker:
    worker_id: str
    frames_per_second: float
    startup_seconds: float = 0.0
    max_chunk_frames: int = 120
    online: bool = True
    owner_authorized: bool = False
    terms_approved: bool = False
    automation_approved: bool = False
    commercial_use_approved: bool = False
    zero_cost_confirmed: bool = False
    billing_verified: bool = False
    may_overage: bool = True


@dataclass(frozen=True)
class FrameChunk:
    worker_id: str
    frame_start: int
    frame_end: int
    estimated_seconds: float
    ordinal: int


def plan_frame_chunks(
    frame_start: int,
    frame_end: int,
    workers: Iterable[FrameWorker],
    target_chunk_seconds: float = 20.0,
) -> list[FrameChunk]:
    """Plan gap-free inclusive frame ranges across verified zero-cost workers.

    This is a plan only: it neither launches Blender nor uploads project assets.
    """
    if frame_start < 0 or frame_end < frame_start:
        raise ValueError("frame range must be non-negative and inclusive")
    if target_chunk_seconds <= 0:
        raise ValueError("target_chunk_seconds must be positive")

    eligible = [
        worker for worker in workers
        if worker.worker_id
        and worker.online
        and worker.owner_authorized
        and worker.terms_approved
        and worker.automation_approved
        and worker.commercial_use_approved
        and worker.zero_cost_confirmed
        and worker.billing_verified
        and not worker.may_overage
        and worker.frames_per_second > 0
        and worker.startup_seconds >= 0
        and worker.max_chunk_frames >= 1
    ]
    if not eligible:
        return []

    available_at = {worker.worker_id: worker.startup_seconds for worker in eligible}
    by_id = {worker.worker_id: worker for worker in eligible}
    next_frame = frame_start
    ordinal = 0
    plan: list[FrameChunk] = []

    while next_frame <= frame_end:
        worker = min(
            eligible,
            key=lambda item: (available_at[item.worker_id], item.worker_id),
        )
        target_frames = max(1, floor(worker.frames_per_second * target_chunk_seconds))
        count = min(target_frames, worker.max_chunk_frames, frame_end - next_frame + 1)
        last_frame = next_frame + count - 1
        duration = count / worker.frames_per_second
        plan.append(FrameChunk(
            worker_id=worker.worker_id,
            frame_start=next_frame,
            frame_end=last_frame,
            estimated_seconds=duration,
            ordinal=ordinal,
        ))
        available_at[worker.worker_id] += duration
        next_frame = last_frame + 1
        ordinal += 1

    return plan
