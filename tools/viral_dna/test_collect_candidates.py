import unittest

from collect_candidates import normalize, validate_record


BASE = {
    "video_id": "abcdefghijk",
    "url": "https://www.youtube.com/watch?v=abcdefghijk",
    "source": "manual_public_export",
    "captured_at": "2026-12-27T10:00:00Z",
    "published_at": "2026-12-26T10:00:00Z",
    "views": 1200000,
    "snapshots": [{"captured_at": "2026-12-26T10:00:00Z", "views": 900000}],
}


class CollectorTests(unittest.TestCase):
    def test_timezone_is_required(self):
        row = dict(BASE, captured_at="2026-12-27T10:00:00")
        with self.assertRaises(ValueError):
            validate_record(row, 0)

    def test_invalid_video_id_rejected(self):
        row = dict(BASE, video_id="short")
        with self.assertRaises(ValueError):
            validate_record(row, 0)

    def test_deduplicates_and_preserves_sources_and_snapshots(self):
        second = dict(BASE, source="second_public_source",
                      captured_at="2026-12-27T11:00:00Z", views=1300000,
                      snapshots=[{"captured_at": "2026-12-27T11:00:00Z", "views": 1300000}])
        result = normalize([BASE, second])
        self.assertEqual(result["candidate_count"], 1)
        self.assertEqual(result["deduplicated_count"], 1)
        candidate = result["candidates"][0]
        self.assertEqual(candidate["views"], 1300000)
        self.assertEqual(candidate["observed_sources"], ["manual_public_export", "second_public_source"])
        self.assertEqual(len(candidate["snapshots"]), 2)

    def test_null_latest_views_do_not_erase_known_count(self):
        second = dict(BASE, source="second", captured_at="2026-12-27T11:00:00Z", views=None, snapshots=[])
        result = normalize([BASE, second])
        self.assertEqual(result["candidates"][0]["views"], 1200000)


if __name__ == "__main__":
    unittest.main()
