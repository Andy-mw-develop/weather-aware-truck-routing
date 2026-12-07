from unittest.mock import Mock, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from routing.services.routing_provider import NO_ROAD_MESSAGE, RoutingError, get_routes

DALLAS = (32.78, -96.80)
BOGOTA = (4.71, -74.07)


def fake_response(status, body):
    response = Mock(status_code=status, ok=status < 400)
    response.json.return_value = body
    if status >= 400:
        error = requests.HTTPError(f"{status} Error for url: https://router.example/...")
        error.response = response
        response.raise_for_status.side_effect = error
    return response


@override_settings(ORS_API_KEY="")  # use the OSRM provider
class NoRoadTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @patch("routing.services.routing_provider.requests.get")
    def test_impossible_route_gets_a_clear_message(self, get):
        # What OSRM really answers for Dallas -> Bogota (Darién Gap).
        get.return_value = fake_response(400, {"code": "NoRoute", "message": "Impossible route between points"})
        with self.assertRaises(RoutingError) as ctx:
            get_routes(DALLAS, BOGOTA, 40000)
        self.assertEqual(str(ctx.exception), NO_ROAD_MESSAGE)

    @patch("routing.services.routing_provider.requests.get")
    def test_real_outage_is_still_reported_as_an_outage(self, get):
        get.return_value = fake_response(503, {})
        with self.assertRaises(RoutingError) as ctx:
            get_routes(DALLAS, BOGOTA, 40000)
        self.assertIn("not responding", str(ctx.exception))
