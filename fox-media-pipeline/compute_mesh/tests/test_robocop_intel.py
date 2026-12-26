"""ROBOCOP intelligence module tests."""
import unittest

from compute_mesh.auto_bench import BenchmarkObservation, rank_benchmarks
from compute_mesh.quota_predictor import QuotaSample, forecast_from_samples
from compute_mesh.resource_hunter import CandidateStatus, ResourceCandidate, assess_candidate
from compute_mesh.self_healing import FailureEvent, propose_repairs


class AutoBenchTests(unittest.TestCase):
    def sample(self, provider, sample_id, rate, at=1000):
        return BenchmarkObservation(provider, "ffmpeg", rate * 10, 10, at, sample_id)

    def test_ranks_median_throughput_only_for_authorized_fresh_providers(self):
        rows = [self.sample("a", "a1", 10), self.sample("a", "a2", 12),
                self.sample("b", "b1", 20), self.sample("b", "b2", 18),
                self.sample("c", "c1", 100), self.sample("c", "c2", 100, at=1)]
        ranked = rank_benchmarks(rows, "ffmpeg", 1001, authorized_provider_ids=frozenset({"a", "b", "c"}), max_age_seconds=500)
        self.assertEqual([x.provider_id for x in ranked], ["b", "a"])
        self.assertEqual(ranked[0].normalized_score, 100)

    def test_requires_minimum_samples_and_rejects_duplicate_sample_ids(self):
        rows = [self.sample("a", "same", 10), self.sample("a", "same", 100)]
        self.assertEqual(rank_benchmarks(rows, "ffmpeg", 1001, authorized_provider_ids=frozenset({"a"})), [])

    def test_invalid_observation_rejected(self):
        with self.assertRaises(ValueError):
            self.sample("a", "x", 0)


class QuotaPredictorTests(unittest.TestCase):
    def test_median_burn_rate_forecast(self):
        result = forecast_from_samples([
            QuotaSample(1000, 1000), QuotaSample(4600, 950), QuotaSample(8200, 880)
        ], now=8200)
        self.assertEqual(result.average_units_per_day, 1440)
        self.assertIsNotNone(result.exhaustion_at)

    def test_ignores_quota_resets_and_stale_samples(self):
        result = forecast_from_samples([
            QuotaSample(100, 50), QuotaSample(200, 80),
            QuotaSample(300, 70), QuotaSample(400, 60),
            QuotaSample(1, 0)
        ], now=400, max_sample_age_seconds=300)
        self.assertEqual(result.samples_used, 4)
        self.assertGreater(result.average_units_per_day, 0)

    def test_no_burn_has_no_exhaustion_estimate(self):
        result = forecast_from_samples([QuotaSample(100, 10), QuotaSample(200, 10)], now=200)
        self.assertIsNone(result.exhaustion_at)


class SelfHealingTests(unittest.TestCase):
    def test_repeated_known_failure_creates_proposal_not_action(self):
        events = [FailureEvent("scheduler", "LEASE_EXPIRED", t) for t in (10, 20, 30)]
        result = propose_repairs(events, now=31)
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0].requires_owner_approval)
        self.assertFalse(result[0].auto_applied)

    def test_unknown_error_is_diagnosis_only(self):
        result = propose_repairs([FailureEvent("x", "UNKNOWN", 10)] * 3, now=11)
        self.assertIn("do not retry blindly", result[0].suggested_action)

    def test_old_failures_do_not_trigger(self):
        result = propose_repairs([FailureEvent("x", "LEASE_EXPIRED", 1)] * 3, now=1000, window_seconds=10)
        self.assertEqual(result, [])


class ResourceHunterTests(unittest.TestCase):
    def candidate(self, **changes):
        values = dict(provider_id="p", provider_name="Provider",
                      source_url="https://example.com", terms_url="https://example.com/terms",
                      discovered_at=100, payment_method_required=False, trial_credit_only=False,
                      overage_possible=False, automation_permitted=True, commercial_use_permitted=True)
        values.update(changes)
        return ResourceCandidate(**values)

    def test_candidate_never_auto_activates(self):
        result = assess_candidate(self.candidate())
        self.assertEqual(result.status, CandidateStatus.NEEDS_REVIEW)
        self.assertIn("owner authorization", result.next_step)

    def test_unknown_billing_and_terms_fail_closed(self):
        result = assess_candidate(self.candidate(overage_possible=None, automation_permitted=None))
        self.assertEqual(result.status, CandidateStatus.BLOCKED)
        self.assertIn("overage_not_proven_impossible", result.blockers)
        self.assertIn("automation_permission_not_verified", result.blockers)

    def test_http_source_blocked(self):
        result = assess_candidate(self.candidate(source_url="http://example.com"))
        self.assertIn("source_url_not_https", result.blockers)


if __name__ == "__main__":
    unittest.main()
