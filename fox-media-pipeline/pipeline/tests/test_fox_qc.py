import unittest
from unittest.mock import patch

from fox_qc import (
    QCError,
    count_irregular_intervals,
    evaluate_checks,
    parse_loudness,
    parse_rate,
    parse_timestamps,
    main,
)


class FrameRateTests(unittest.TestCase):
    def test_fractional_rate_is_parsed(self):
        self.assertEqual(parse_rate("60000/1001"), 60000 / 1001)

    def test_unavailable_rate_is_not_guessed(self):
        self.assertIsNone(parse_rate("N/A"))
        self.assertIsNone(parse_rate("0/0"))

    def test_exact_60fps_intervals_pass(self):
        timestamps = [i / 60 for i in range(120)]
        self.assertEqual(count_irregular_intervals(timestamps), 0)

    def test_30fps_is_not_mistaken_for_60fps(self):
        timestamps = [i / 30 for i in range(30)]
        self.assertEqual(count_irregular_intervals(timestamps), 29)

    def test_duplicate_or_reversed_timestamps_are_flagged(self):
        self.assertEqual(count_irregular_intervals([0.0, 1 / 60, 1 / 60, 0.0]), 2)

    def test_invalid_target_rate_is_rejected(self):
        with self.assertRaises(ValueError):
            count_irregular_intervals([0.0, 1.0], target_fps=0)


class ProcessFailureTests(unittest.TestCase):
    @patch("fox_qc.subprocess.run", side_effect=FileNotFoundError("ffprobe missing"))
    def test_missing_ffprobe_becomes_unknown_error(self, _mock_run):
        with self.assertRaises(QCError):
            main("missing.mp4")


class ParserTests(unittest.TestCase):
    def test_timestamp_csv_is_parsed(self):
        self.assertEqual(parse_timestamps("0.000000\n0.016667\n0.033333\n"), [0.0, 0.016667, 0.033333])

    def test_unavailable_timestamp_is_unknown(self):
        with self.assertRaises(QCError):
            parse_timestamps("0.000000\nN/A\n")

    def test_too_few_timestamps_is_unknown(self):
        with self.assertRaises(QCError):
            parse_timestamps("0.000000\n")

    def test_loudness_and_peak_are_parsed(self):
        text = "Integrated loudness:\nI: -14.2 LUFS\nTrue peak:\nPeak: -1.8 dBFS"
        self.assertEqual(parse_loudness(text), (-14.2, -1.8))

    def test_missing_loudness_is_unknown(self):
        with self.assertRaises(QCError):
            parse_loudness("no audio statistics")


class GateTests(unittest.TestCase):
    def passing_metrics(self):
        return {
            "is_mp4": True, "video_codec": "h264",
            "width": 1080, "height": 1920, "aspect_9_16": True,
            "fps_average": 60.0, "irregular_frame_intervals": 0,
            "unique_frames_ratio": 0.99, "video_bitrate_mbps": 16.0,
            "audio_codec": "aac", "audio_sample_rate": "48000",
            "av_duration_diff_s": 0.01, "freezes_over_1s": 0,
            "duration_s": 45.0, "loudness_lufs": -14.0,
            "true_peak_dbfs": -1.5,
        }

    def test_complete_valid_export_passes(self):
        checks = evaluate_checks(self.passing_metrics())
        self.assertEqual(len(checks), 10)
        self.assertTrue(all(checks.values()))

    def test_missing_measurement_fails_closed(self):
        metrics = self.passing_metrics()
        metrics["loudness_lufs"] = None
        checks = evaluate_checks(metrics)
        self.assertFalse(checks["loudness -16..-12 LUFS"])

    def test_30fps_export_fails_60fps_gate(self):
        metrics = self.passing_metrics()
        metrics["fps_average"] = 30.0
        self.assertFalse(evaluate_checks(metrics)["60 fps real"])

    def test_wrong_resolution_fails(self):
        metrics = self.passing_metrics()
        metrics["width"] = 720
        self.assertFalse(evaluate_checks(metrics)[">=1080x1920 9:16"])


if __name__ == "__main__":
    unittest.main()
