from django.test import SimpleTestCase

from routing.services.geo import (
    build_cumulative_seconds,
    cumulative_miles,
    detour_via_point,
    haversine_miles,
    sample_checkpoints,
    simplify,
)

# Two points on the equator, 1 degree of longitude apart (~69.1 miles).
A = (0.0, 0.0)
B = (0.0, 1.0)


class HaversineTests(SimpleTestCase):
    def test_one_degree_on_equator(self):
        self.assertAlmostEqual(haversine_miles(A, B), 69.09, places=1)

    def test_same_point_is_zero(self):
        self.assertEqual(haversine_miles(A, A), 0)


class CumulativeSecondsTests(SimpleTestCase):
    def test_time_is_spread_by_distance_inside_a_span(self):
        points = [A, (0.0, 0.5), B]
        seconds = build_cumulative_seconds(points, [(0, 2, 3600)])
        self.assertAlmostEqual(seconds[1], 1800, delta=1)
        self.assertAlmostEqual(seconds[2], 3600)

    def test_slow_and_fast_steps(self):
        points = [A, (0.0, 0.5), B]
        # First half takes 1 h (slow), second half 30 min (fast).
        seconds = build_cumulative_seconds(points, [(0, 1, 3600), (1, 2, 1800)])
        self.assertEqual(seconds, [0.0, 3600.0, 5400.0])


class SampleCheckpointsTests(SimpleTestCase):
    def setUp(self):
        self.points = [A, B]  # ~69.1 miles
        self.seconds = [0.0, 3600.0]  # driven in 1 hour

    def test_includes_origin_every_interval_and_destination(self):
        cps = sample_checkpoints(self.points, self.seconds, 25)
        self.assertEqual([cp["mile"] for cp in cps], [0, 25, 50, 69.1])

    def test_eta_is_interpolated(self):
        cps = sample_checkpoints(self.points, self.seconds, 25)
        total = cumulative_miles(self.points)[-1]
        self.assertAlmostEqual(cps[1]["seconds_from_start"], 3600 * 25 / total, delta=1)
        self.assertAlmostEqual(cps[-1]["seconds_from_start"], 3600)

    def test_position_is_interpolated(self):
        cps = sample_checkpoints(self.points, self.seconds, 25)
        self.assertAlmostEqual(cps[1]["lon"], 25 / 69.09, places=2)

    def test_no_duplicate_point_at_destination(self):
        # Route of exactly ~69.1 miles sampled every 10: last regular mark is 60,
        # so the destination is added once.
        cps = sample_checkpoints(self.points, self.seconds, 10)
        miles = [cp["mile"] for cp in cps]
        self.assertEqual(miles[-1], 69.1)
        self.assertEqual(len(miles), len(set(miles)))


class SimplifyTests(SimpleTestCase):
    def test_straight_line_keeps_only_the_ends(self):
        line = [(0.0, i / 100) for i in range(101)]
        self.assertEqual(simplify(line, 0.01), [line[0], line[-1]])

    def test_keeps_a_real_corner(self):
        corner = [(0.0, 0.0), (0.0, 0.5), (0.0, 1.0), (0.5, 1.0), (1.0, 1.0)]
        self.assertEqual(simplify(corner, 0.1), [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0)])


class DetourTests(SimpleTestCase):
    def test_via_point_is_to_the_side_of_the_trip(self):
        # Trip going east along the equator: the via point must be north or south.
        via_left = detour_via_point(A, B, 0.2)
        via_right = detour_via_point(A, B, -0.2)
        self.assertAlmostEqual(via_left[1], 0.5)
        self.assertGreater(via_left[0], 0)
        self.assertLess(via_right[0], 0)
