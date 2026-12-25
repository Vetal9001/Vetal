"""Adaptive render chunk planning tests."""
import unittest

from compute_mesh.render_planner import FrameWorker, plan_frame_chunks


def worker(worker_id, fps, **overrides):
    values = dict(
        worker_id=worker_id,
        frames_per_second=fps,
        owner_authorized=True,
        terms_approved=True,
        automation_approved=True,
        commercial_use_approved=True,
        zero_cost_confirmed=True,
        billing_verified=True,
        may_overage=False,
    )
    values.update(overrides)
    return FrameWorker(**values)


class RenderPlannerTests(unittest.TestCase):
    def test_plan_is_gap_free_and_non_overlapping(self):
        plan = plan_frame_chunks(1, 101, [worker("gpu-a", 5), worker("cpu-b", 2)])
        frames = [frame for chunk in plan for frame in range(chunk.frame_start, chunk.frame_end + 1)]
        self.assertEqual(frames, list(range(1, 102)))
        self.assertEqual(len(frames), len(set(frames)))

    def test_unverified_or_billable_workers_are_never_scheduled(self):
        plan = plan_frame_chunks(
            1, 20,
            [
                worker("unknown", 10, billing_verified=False),
                worker("overage", 10, may_overage=True),
                worker("unapproved", 10, owner_authorized=False),
            ],
        )
        self.assertEqual(plan, [])

    def test_chunk_sizes_respect_worker_target_and_maximum(self):
        plan = plan_frame_chunks(
            0, 100,
            [worker("limited", 10, max_chunk_frames=7)],
            target_chunk_seconds=2,
        )
        self.assertTrue(all(chunk.frame_end - chunk.frame_start + 1 <= 7 for chunk in plan))
        self.assertEqual(plan[0].frame_start, 0)
        self.assertEqual(plan[-1].frame_end, 100)

    def test_rejects_invalid_ranges_and_chunk_targets(self):
        with self.assertRaises(ValueError):
            plan_frame_chunks(5, 4, [worker("gpu", 10)])
        with self.assertRaises(ValueError):
            plan_frame_chunks(0, 10, [worker("gpu", 10)], target_chunk_seconds=0)


if __name__ == "__main__":
    unittest.main()
