from django.test import SimpleTestCase

from routing.services.recommendation import recommend, summarize
from routing.services.risk import Risk


def cps(levels, spacing=10):
    """Checkpoints every `spacing` miles with the given risk levels."""
    return [{"mile": i * spacing, "risk": level} for i, level in enumerate(levels)]


class SummarizeTests(SimpleTestCase):
    def test_each_checkpoint_owns_half_of_each_neighbouring_gap(self):
        # Miles 0, 10, 20: owns 0-5, 5-15, 15-20.
        s = summarize(cps([Risk.LOW, Risk.SEVERE, Risk.LOW]), duration_hours=1)
        self.assertEqual(s["severe_miles"], 10)
        self.assertEqual(s["miles_by_level"]["Low"], 10)
        self.assertEqual(s["max_level"], "Severe")

    def test_average_risk_is_distance_weighted(self):
        s = summarize(cps([Risk.HIGH, Risk.HIGH]), duration_hours=1)
        self.assertEqual(s["average_risk"], 2.0)

    def test_missing_forecast_is_reported_separately(self):
        s = summarize(cps([Risk.LOW, None]), duration_hours=1)
        self.assertEqual(s["unknown_miles"], 5)
        self.assertEqual(s["average_risk"], 0.0)


class RecommendTests(SimpleTestCase):
    def summary(self, levels, hours):
        return summarize(cps(levels), duration_hours=hours)

    def test_fewer_severe_miles_beats_faster_route(self):
        fast_but_severe = self.summary([Risk.LOW, Risk.SEVERE, Risk.LOW], hours=5)
        slow_but_safe = self.summary([Risk.HIGH, Risk.HIGH, Risk.HIGH], hours=8)
        result = recommend([fast_but_severe, slow_but_safe])
        self.assertEqual(result["route_id"], 1)
        self.assertIn("fewest Severe miles", result["reason"])

    def test_no_travel_is_worst_of_all(self):
        no_travel = self.summary([Risk.LOW, Risk.NO_TRAVEL, Risk.LOW], hours=5)
        severe = self.summary([Risk.SEVERE, Risk.SEVERE, Risk.SEVERE], hours=5)
        self.assertEqual(recommend([no_travel, severe])["route_id"], 1)

    def test_fewer_high_miles_when_severe_ties(self):
        a = self.summary([Risk.HIGH, Risk.HIGH, Risk.LOW], hours=5)
        b = self.summary([Risk.LOW, Risk.HIGH, Risk.LOW], hours=6)
        self.assertEqual(recommend([a, b])["route_id"], 1)

    def test_lower_average_risk_when_high_ties(self):
        a = self.summary([Risk.MODERATE, Risk.MODERATE, Risk.MODERATE], hours=5)
        b = self.summary([Risk.LOW, Risk.MODERATE, Risk.LOW], hours=6)
        self.assertEqual(recommend([a, b])["route_id"], 1)

    def test_time_breaks_the_tie(self):
        a = self.summary([Risk.LOW, Risk.LOW], hours=6)
        b = self.summary([Risk.LOW, Risk.LOW], hours=5)
        result = recommend([a, b])
        self.assertEqual(result["route_id"], 1)
        self.assertIn("shortest travel time", result["reason"])
        self.assertTrue(result["safe_to_travel"])

    def test_flags_when_even_the_best_route_is_no_travel(self):
        a = self.summary([Risk.NO_TRAVEL, Risk.LOW], hours=5)
        self.assertFalse(recommend([a])["safe_to_travel"])
