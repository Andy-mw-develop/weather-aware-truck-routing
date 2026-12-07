"""
Get 3 different truck routes between two points.

Why this is not a single API call:
the public OpenRouteService API only returns alternative routes for trips
shorter than 100 km. Truck trips are usually much longer, so we build the
alternatives ourselves:

  1. Ask for the best route (and native alternatives when the trip is short).
  2. While we have fewer than 3 routes, ask for origin -> VIA -> destination,
     where VIA is a point pushed to the left/right of the straight line.
     This forces the engine onto a different corridor.
  3. Drop routes that overlap too much with one we already have, or that are
     unreasonably slow compared with the fastest one.

Providers:
  - OpenRouteService `driving-hgv` (heavy goods vehicle) when ORS_API_KEY is set.
  - Public OSRM demo server (car profile, no key) as a development fallback.
"""

from dataclasses import dataclass

import requests
from django.conf import settings

from .geo import METERS_PER_MILE, Point, build_cumulative_seconds, detour_via_point, haversine_miles

ROUTES_WANTED = 3
DETOUR_OFFSETS = [0.15, -0.15, 0.30, -0.30]  # sideways offset, fraction of trip length
MAX_SLOWDOWN = 1.6  # an alternative may take at most 60% longer than the fastest
OVERLAP_RADIUS_MILES = 0.5
MAX_OVERLAP = 0.85  # >85% of a route close to another route = "the same route"
ORS_NATIVE_ALTERNATIVES_MAX_MILES = 55  # straight-line; road distance must stay <100 km
EMPTY_TRUCK_WEIGHT_LB = 35_000  # typical tractor + trailer tare weight
LB_PER_TONNE = 2204.62


class RoutingError(Exception):
    """No route could be computed."""


@dataclass
class Route:
    points: list[Point]  # polyline, (lat, lon)
    cum_seconds: list[float]  # driving time from start to each point
    distance_miles: float
    duration_seconds: float


def get_routes(origin: Point, destination: Point, load_weight_lb: float) -> list[Route]:
    """Return up to 3 distinct routes, fastest first."""
    provider = _OrsProvider(load_weight_lb) if settings.ORS_API_KEY else _OsrmProvider()

    try:
        routes = provider.fetch([origin, destination], alternatives=True)
    except requests.RequestException as exc:
        raise RoutingError(f"Routing service error: {exc}") from exc
    if not routes:
        raise RoutingError("No route found between these locations.")

    for offset in DETOUR_OFFSETS:
        if len(routes) >= ROUTES_WANTED:
            break
        via = detour_via_point(origin, destination, offset)
        try:
            candidates = provider.fetch([origin, via, destination], alternatives=False)
        except requests.RequestException:
            continue  # a failed detour is not fatal; try the next offset
        for candidate in candidates:
            if _is_acceptable(candidate, routes):
                routes.append(candidate)

    routes.sort(key=lambda r: r.duration_seconds)
    return routes[:ROUTES_WANTED]


def _is_acceptable(candidate: Route, existing: list[Route]) -> bool:
    fastest = min(r.duration_seconds for r in existing)
    if candidate.duration_seconds > fastest * MAX_SLOWDOWN:
        return False
    return all(_overlap(candidate, other) < MAX_OVERLAP for other in existing)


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
