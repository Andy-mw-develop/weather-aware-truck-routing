from datetime import datetime, timezone
from unittest.mock import Mock, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase

from routing.services.routing_provider import Route
from routing.services.trip_planner import MAX_WEATHER_CELLS, _choose_grid
from routing.services.weather import WeatherError, get_forecasts, grid_key

START = datetime(2026, 12, 8, 0, tzinfo=timezone.utc)
END = datetime(2026, 12, 9, 0, tzinfo=timezone.utc)


class GridKeyTests(SimpleTestCase):
    def test_default_grid_is_one_tenth_of_a_degree(self):
        self.assertEqual(grid_key(32.7767, -96.7970), (32.8, -96.8))

    def test_coarser_grid(self):
        self.assertEqual(grid_key(32.7767, -96.7970, 0.5), (33.0, -97.0))
        self.assertEqual(grid_key(32.7767, -96.7970, 0.2), (32.8, -96.8))


class ChooseGridTests(SimpleTestCase):
    def straight_route(self, miles):
        # A west->east line along latitude 40, about 53 miles per degree there.
        lon_span = miles / 53
        points = [(40.0, -100 + lon_span * i / 100) for i in range(101)]
        return Route(points=points, cum_seconds=[i * 60.0 for i in range(101)],
                     distance_miles=miles, duration_seconds=6000)

    def test_short_trip_keeps_the_fine_grid(self):
        cell_deg, keys = _choose_grid([self.straight_route(200)], [[]])
        self.assertEqual(cell_deg, 0.1)
        self.assertLessEqual(len(keys), MAX_WEATHER_CELLS)

    def test_long_trip_uses_a_coarser_grid_to_respect_the_quota(self):
        cell_deg, keys = _choose_grid([self.straight_route(2500)], [[]])
        self.assertGreater(cell_deg, 0.1)
        self.assertLessEqual(len(keys), MAX_WEATHER_CELLS)


class WeatherErrorTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def failing_response(self, status):
        response = Mock(status_code=status)
        error = requests.HTTPError(f"{status} Error for url: https://api.open-meteo.com/v1/forecast?...")
        error.response = response
        response.raise_for_status.side_effect = error
        return response

    @patch("routing.services.weather.requests.get")
    def test_rate_limit_gives_a_short_message_without_the_url(self, get):
        get.return_value = self.failing_response(429)
        with self.assertRaises(WeatherError) as ctx:
            get_forecasts({(40.0, -100.0)}, START, END)
        self.assertIn("try again in a minute", str(ctx.exception))
        self.assertNotIn("http", str(ctx.exception))

    @patch("routing.services.weather.requests.get")
    def test_other_errors_also_hide_the_url(self, get):
        get.return_value = self.failing_response(500)
        with self.assertRaises(WeatherError) as ctx:
            get_forecasts({(40.0, -100.0)}, START, END)
        self.assertNotIn("http", str(ctx.exception))
