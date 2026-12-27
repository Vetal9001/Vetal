import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1] / "fox-media-pipeline" / "pipeline"
sys.path.insert(0, str(PIPELINE))

from fox_voice import _tokens  # noqa: E402


def group_segments(tts, segs):
    result, index = [], 0
    for word in tts.split():
        count = len(_tokens(word))
        if count == 0 or index + count > len(segs):
            return None
        result.append((segs[index][1], segs[index + count - 1][2]))
        index += count
    return result if index == len(segs) else None


class AlignmentFallbackTests(unittest.TestCase):
    def test_hyphenated_word_groups_multiple_tokens(self):
        segs = [("fifty", 0.1, 0.5), ("nine", 0.5, 0.8), ("dollars", 0.9, 1.4)]
        self.assertEqual(group_segments("fifty-nine dollars", segs), [(0.1, 0.8), (0.9, 1.4)])

    def test_missing_segment_returns_none_for_model_timing_fallback(self):
        segs = [("one", 0.1, 0.4)]
        self.assertIsNone(group_segments("one two", segs))

    def test_extra_segments_return_none_for_model_timing_fallback(self):
        segs = [("one", 0.1, 0.4), ("two", 0.5, 0.8), ("extra", 0.9, 1.0)]
        self.assertIsNone(group_segments("one two", segs))

    def test_punctuation_only_token_returns_none(self):
        segs = [("one", 0.1, 0.4)]
        self.assertIsNone(group_segments("one —", segs))


if __name__ == "__main__":
    unittest.main()
