import unittest

from score_candidates import (
    absolute_scale_points,
    momentum_points,
    outlier_points,
    rank_candidates,
    replication_points,
    score_candidate,
)


class ViralDnaScoringTests(unittest.TestCase):
    def test_absolute_scale_bands_are_monotonic(self):
        values = [absolute_scale_points(v) for v in (10_000, 100_000, 1_000_000, 10_000_000, 50_000_000)]
        self.assertEqual(values, sorted(values))
        self.assertEqual(values[-1], 25.0)

    def test_outlier_score_is_monotonic(self):
        values = [outlier_points(v) for v in (1, 3, 5, 10, 25, 50)]
        self.assertEqual(values, sorted(values))
        self.assertEqual(values[-1], 25.0)

    def test_no_velocity_without_dated_snapshot(self):
        points, available = momentum_points(2_000_000, None, None)
        self.assertEqual(points, 0.0)
        self.assertFalse(available)

    def test_velocity_uses_dated_snapshot(self):
        points, available = momentum_points(150_000, 50_000, None)
        self.assertGreater(points, 0.0)
        self.assertTrue(available)

    def test_replication_rewards_multiple_channels_and_languages(self):
        self.assertGreater(replication_points(5, 3), replication_points(1, 1))

    def test_missing_inspection_is_explicit_and_low_confidence(self):
        result = score_candidate({
            "video_id": "abc",
            "views": 12_000_000,
            "source_verified": True,
            "video_inspected": False,
        })
        self.assertEqual(result["evidence"]["inspection_status"], "VIDEO_NOT_INSPECTED")
        self.assertEqual(result["confidence"], "LOW")

    def test_ranking_prefers_stronger_evidence(self):
        ranked = rank_candidates([
            {"video_id": "weak", "views": 80_000, "source_verified": False},
            {
                "video_id": "strong",
                "views": 12_000_000,
                "outlier_ratio": 12,
                "views_24h_ago": 11_000_000,
                "independent_channels": 4,
                "languages": 2,
                "baseline_sample_size": 12,
                "video_inspected": True,
                "source_verified": True,
                "transferability_0_10": 8,
            },
        ])
        self.assertEqual(ranked[0]["video_id"], "strong")


if __name__ == "__main__":
    unittest.main()
