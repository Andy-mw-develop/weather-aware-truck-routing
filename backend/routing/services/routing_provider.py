"""
Get 3 different truck routes between two points.

Why this is not a single API call:
the public OpenRouteService API only returns alternative routes for trips
shorter than 100 km. Truck trips are usually much longer, so we build the
alternatives ourselves:

  1. Ask for the best route (and native alternatives when the engine gives them)
     AND, at the same time, for several origin -> VIA -> destination routes,
     where VIA is a point pushed to the left/right of the straight line. This
     forces the engine onto a different corridor. All 7 requests run in
     parallel: waiting for the first answer before sending the detours would
     add ~2 s, and long truck trips almost always need the detours anyway.
  2. Greedy pick: sort all candidates by duration and keep each one that
     does not overlap too much with the routes already kept, and is not
     unreasonably slow compared with the fastest one.

The result is cached for 1 hour (same origin, destination and load).

Providers:
  - OpenRouteService `driving-hgv` (heavy goods vehicle) when ORS_API_KEY is set.
  - Public OSRM demo server (car profile, no key) as a development fallback.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.cache import cache

from .geo import METERS_PER_MILE, Point, build_cumulative_seconds, detour_via_point, haversine_miles

logger = logging.getLogger(__name__)

ROUTES_WANTED = 3
DETOUR_OFFSETS = [0.15, -0.15, 0.30, -0.30, 0.50, -0.50]  # sideways, fraction of trip length
MAX_SLOWDOWN = 2.0  # an alternative may take at most twice as long as the fastest
OVERLAP_RADIUS_MILES = 0.5
MAX_OVERLAP = 0.85  # >85% of a route close to another route = "the same route"
ORS_NATIVE_ALTERNATIVES_MAX_MILES = 55  # straight-line; road distance must stay <100 km
EMPTY_TRUCK_WEIGHT_LB = 35_000  # typical tractor + trailer tare weight
LB_PER_TONNE = 2204.62
ROUTE_CACHE_SECONDS = 60 * 60  # roads don't change; weather has its own, shorter cache
NO_ROAD_MESSAGE = (
    "No road route connects these locations (for example, across an ocean or the "
    "Darién Gap between Panama and Colombia). Try two places reachable by road."
)
ORS_ROUTE_NOT_FOUND = 2009  # ORS error code: "route could not be found"


class RoutingError(Exception):
    """No route could be computed."""


@dataclass
class Route:
    points: list[Point]  # polyline, (lat, lon)
    cum_seconds: list[float]  # driving time from start to each point
    distance_miles: float
    duration_seconds: float


def get_routes(origin: Point, destination: Point, load_weight_lb: float) -> list[Route]:
    """Return up to 3 distinct routes, fastest first (cached for 1 hour)."""
    provider = _OrsProvider(load_weight_lb) if settings.ORS_API_KEY else _OsrmProvider()
    key = "routes:{}:{:.4f},{:.4f}:{:.4f},{:.4f}:{}".format(
        type(provider).__name__, *origin, *destination, round(load_weight_lb, -3)
    )
    cached = cache.get(key)
    if cached is not None:
        return cached

    # Request 0 is the direct route; the rest are detours. All run in parallel
    # (network waiting, not CPU work, so threads are the right tool).
    requests_to_send = [([origin, destination], True)] + [
        ([origin, detour_via_point(origin, destination, offset), destination], False)
        for offset in DETOUR_OFFSETS
    ]

    def fetch(args):
        waypoints, alternatives = args
        try:
            return provider.fetch(waypoints, alternatives), None
        except requests.RequestException as exc:
            return [], exc

    with ThreadPoolExecutor(max_workers=len(requests_to_send)) as pool:
        results = list(pool.map(fetch, requests_to_send))

    direct_routes, direct_error = results[0]
    if direct_error is not None:  # a failed detour is fine, a failed direct route is not
        logger.warning("Routing request failed: %s", direct_error)
        if getattr(direct_error.response, "status_code", None) == 429:
            raise RoutingError("The routing service is busy. Please try again in a minute.") from direct_error
        raise RoutingError("The routing service is not responding right now. Please try again.") from direct_error
    if not direct_routes:  # the service answered fine, but no road connects the places
        raise RoutingError(NO_ROAD_MESSAGE)

    routes = _pick_distinct([route for found, _ in results for route in found])
    cache.set(key, routes, ROUTE_CACHE_SECONDS)
    return routes


def _pick_distinct(candidates: list[Route]) -> list[Route]:
    """Greedy: fastest first, skip routes too slow or too similar to a kept one."""
    ordered = sorted(candidates, key=lambda r: r.duration_seconds)
    fastest = ordered[0].duration_seconds
    kept: list[Route] = []
    for candidate in ordered:
        if len(kept) == ROUTES_WANTED:
            break
        if candidate.duration_seconds > fastest * MAX_SLOWDOWN:
            break  # sorted, so every remaining one is slower too
        if all(_overlap(candidate, other) < MAX_OVERLAP for other in kept):
            kept.append(candidate)
    return kept


def _overlap(a: Route, b: Route) -> float:
    """Fraction of route `a` (sampled) that lies within 0.5 mi of route `b`."""
    sample_a = a.points[:: max(1, len(a.points) // 40)]
    sample_b = b.points[:: max(1, len(b.points) // 600)]
    close = sum(
        1
        for p in sample_a
        if any(haversine_miles(p, q) < OVERLAP_RADIUS_MILES for q in sample_b)
    )
    return close / len(sample_a)


def _error_body(response) -> dict:
    """JSON body of a failed response ({} if it succeeded or isn't JSON)."""
    if response.ok:
        return {}
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


class _OrsProvider:
    URL = "https://api.openrouteservice.org/v2/directions/driving-hgv/geojson"

    def __init__(self, load_weight_lb: float):
        gross_tonnes = (load_weight_lb + EMPTY_TRUCK_WEIGHT_LB) / LB_PER_TONNE
        self.options = {
            "vehicle_type": "hgv",
            # Avoid roads/bridges whose weight limit is below our gross weight.
            "profile_params": {"restrictions": {"weight": round(gross_tonnes, 1)}},
        }

    def fetch(self, waypoints: list[Point], alternatives: bool) -> list[Route]:
        body = {
            "coordinates": [[lon, lat] for lat, lon in waypoints],  # ORS wants [lon, lat]
            "radiuses": [-1] * len(waypoints),  # snap to the nearest road, any distance
            "instructions": True,  # needed to get per-step durations
            "units": "m",
            "options": self.options,
        }
        straight = haversine_miles(waypoints[0], waypoints[-1])
        if alternatives and straight < ORS_NATIVE_ALTERNATIVES_MAX_MILES:
            body["alternative_routes"] = {"target_count": 3, "share_factor": 0.6, "weight_factor": 1.6}

        response = requests.post(
            self.URL,
            json=body,
            headers={"Authorization": settings.ORS_API_KEY},
            timeout=settings.HTTP_TIMEOUT_SECONDS,
        )
        error = _error_body(response).get("error")  # a dict, or a plain string for auth errors
        if isinstance(error, dict) and error.get("code") == ORS_ROUTE_NOT_FOUND:
            return []  # a valid answer: no road route exists
        response.raise_for_status()
        return [self._parse(feature) for feature in response.json()["features"]]

    @staticmethod
    def _parse(feature: dict) -> Route:
        points = [(lat, lon) for lon, lat in feature["geometry"]["coordinates"]]
        spans = [
            (step["way_points"][0], step["way_points"][1], step["duration"])
            for segment in feature["properties"]["segments"]
            for step in segment["steps"]
        ]
        summary = feature["properties"]["summary"]
        return Route(
            points=points,
            cum_seconds=build_cumulative_seconds(points, spans),
            distance_miles=summary["distance"] / METERS_PER_MILE,
            duration_seconds=summary["duration"],
        )


class _OsrmProvider:
    URL = "https://router.project-osrm.org/route/v1/driving/"

    def fetch(self, waypoints: list[Point], alternatives: bool) -> list[Route]:
        coords = ";".join(f"{lon},{lat}" for lat, lon in waypoints)
        response = requests.get(
            self.URL + coords,
            params={
                "overview": "full",
                "geometries": "geojson",
                "annotations": "duration",
                "alternatives": "3" if alternatives else "false",
            },
            headers={"User-Agent": "weather-aware-truck-routing-demo/1.0"},
            timeout=settings.HTTP_TIMEOUT_SECONDS,
        )
        if _error_body(response).get("code") == "NoRoute":
            return []  # a valid answer: no road route exists (HTTP 400 in OSRM)
        response.raise_for_status()
        return [self._parse(route) for route in response.json().get("routes", [])]

    @staticmethod
    def _parse(route: dict) -> Route:
        points = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
        # OSRM gives one duration per pair of consecutive points.
        per_segment = [d for leg in route["legs"] for d in leg["annotation"]["duration"]]
        if len(per_segment) == len(points) - 1 and sum(per_segment) > 0:
            # Segment times don't always add up exactly to the route total
            # (turn penalties), so rescale them: last ETA == arrival time.
            scale = route["duration"] / sum(per_segment)
            spans = [(i, i + 1, d * scale) for i, d in enumerate(per_segment)]
        else:  # unexpected shape: assume constant speed over the whole route
            spans = [(0, len(points) - 1, route["duration"])]
        return Route(
            points=points,
            cum_seconds=build_cumulative_seconds(points, spans),
            distance_miles=route["distance"] / METERS_PER_MILE,
            duration_seconds=route["duration"],
        )
