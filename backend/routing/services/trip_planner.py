"""
The full pipeline behind POST /api/routes/:

  1. Geocode origin and destination.
  2. Get 3 routes (routing_provider).
  3. Sample checkpoints every N miles, each with its ETA (geo).
  4. Choose a weather grid (finer for short trips, coarser for long ones) and
     fetch the hourly forecast for every checkpoint and corridor cell (weather).
  5. Read the weather AT EACH CHECKPOINT'S ETA and classify it (risk).
  6. Summarize each route and pick the best one (recommendation).
  7. Build the 0-48 h heatmap data for the whole trip corridor.
"""

import math
from datetime import datetime, timedelta

from django.utils import timezone

from .geo import sample_checkpoints, simplify
from .geocoding import as_point, geocode
from .recommendation import recommend, summarize
from .risk import assess
from .routing_provider import Route, get_routes
from .weather import Forecast, get_forecasts, grid_key

HEATMAP_HOURS = 48
DRAW_TOLERANCE_MILES = 0.02  # ~30 m: invisible at the zoom levels a truck trip uses

# Weather grid. Open-Meteo counts every location as one API call (free tier:
# 600/minute, 5,000/hour), so we cap the locations per search. Short trips get
# a fine grid (0.1° = ~7 mi); long trips a coarser one, up to 0.5° (~35 mi).
MAX_WEATHER_CELLS = 150
GRID_SIZES_DEG = [0.1, 0.15, 0.2, 0.3, 0.4, 0.5]
MILES_PER_DEGREE_LAT = 69.0


def plan_trip(
    origin_query: str,
    destination_query: str,
    departure: datetime,
    load_lb: int,
    interval_miles: int,
) -> dict:
    origin = geocode(origin_query)
    destination = geocode(destination_query)
    routes = get_routes(as_point(origin), as_point(destination), load_lb)

    # --- 3. checkpoints (positions + ETA) ---------------------------------------
    route_checkpoints = [
        sample_checkpoints(r.points, r.cum_seconds, interval_miles) for r in routes
    ]
    for checkpoints in route_checkpoints:
        for cp in checkpoints:
            cp["eta"] = departure + timedelta(seconds=cp["seconds_from_start"])

    # --- 4. weather grid + one batched download for everything --------------------
    cell_deg, corridor_keys = _choose_grid(routes, route_checkpoints)
    for checkpoints in route_checkpoints:
        for cp in checkpoints:
            cp["grid"] = grid_key(cp["lat"], cp["lon"], cell_deg)

    now_hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    latest_arrival = departure + timedelta(seconds=max(r.duration_seconds for r in routes))
    start = min(now_hour, departure.replace(minute=0, second=0, microsecond=0))
    needed_hours = (max(now_hour + timedelta(hours=HEATMAP_HOURS), latest_arrival) - start) / timedelta(hours=1)
    # Round the window up to whole days, so similar searches share cached forecasts.
    end = start + timedelta(days=math.ceil((needed_hours + 1) / 24))
    all_keys = corridor_keys | {cp["grid"] for cps in route_checkpoints for cp in cps}
    forecasts = get_forecasts(all_keys, start, end)

    # --- 5 + 6. risk per checkpoint, route summaries, recommendation -------------
    route_payloads, summaries = [], []
    for index, (route, checkpoints) in enumerate(zip(routes, route_checkpoints)):
        for cp in checkpoints:
            _attach_weather(cp, forecasts[cp["grid"]], load_lb)
        summary = summarize(checkpoints, round(route.duration_seconds / 3600, 2))
        summaries.append(summary)
        route_payloads.append(_route_payload(index, route, checkpoints, departure, summary))

    return {
        "origin": origin,
        "destination": destination,
        "departure_time": departure,
        "load_weight_lb": load_lb,
        "interval_miles": interval_miles,
        "routes": route_payloads,
        "recommendation": recommend(summaries),
        "heatmap": _heatmap(corridor_keys, forecasts, now_hour, load_lb, cell_deg),
    }


def _choose_grid(routes: list[Route], route_checkpoints: list[list[dict]]) -> tuple[float, set]:
    """
    The finest grid whose cells (corridor + checkpoints) fit in MAX_WEATHER_CELLS.
    Returns (cell size in degrees, corridor cell keys).
    """
    for cell_deg in GRID_SIZES_DEG:
        corridor = _corridor_grid_keys(routes, cell_deg)
        checkpoints = {grid_key(cp["lat"], cp["lon"], cell_deg) for cps in route_checkpoints for cp in cps}
        if len(corridor | checkpoints) <= MAX_WEATHER_CELLS:
            break
    return cell_deg, corridor


def _corridor_grid_keys(routes: list[Route], cell_deg: float) -> set:
    """Grid cells along all routes, one sample per cell length (deduplicated)."""
    spacing_miles = cell_deg * MILES_PER_DEGREE_LAT
    keys = set()
    for route in routes:
        for cp in sample_checkpoints(route.points, route.cum_seconds, spacing_miles):
            keys.add(grid_key(cp["lat"], cp["lon"], cell_deg))
    return keys


def _attach_weather(cp: dict, forecast: Forecast, load_lb: int) -> None:
    """Weather at the hour the truck ARRIVES at this checkpoint, and its risk."""
    weather = forecast.at(cp["eta"])
    cp["weather"] = weather
    if weather is None:
        cp["risk"], cp["causes"] = None, []
        return
    result = assess(weather["wind_mph"], weather["rain_in"], weather["snow_in"], load_lb)
    cp["risk"], cp["causes"] = result["level"], result["causes"]


def _route_payload(index, route, checkpoints, departure, summary) -> dict:
    return {
        "id": index,
        "distance_miles": round(route.distance_miles, 1),
        "duration_hours": summary["duration_hours"],
        "arrival_time": departure + timedelta(seconds=route.duration_seconds),
        "summary": summary,
        # Simplified for drawing (checkpoints/ETAs were computed on the full
        # geometry). 5 decimals ~= 1 m precision; keeps the JSON small.
        "geometry": [
            [round(lat, 5), round(lon, 5)]
            for lat, lon in simplify(route.points, DRAW_TOLERANCE_MILES)
        ],
        "checkpoints": [
            {
                "mile": cp["mile"],
                "lat": round(cp["lat"], 5),
                "lon": round(cp["lon"], 5),
                "eta": cp["eta"],
                "weather": _round_weather(cp["weather"]),
                "risk_level": cp["risk"].label if cp["risk"] is not None else None,
                "risk_score": int(cp["risk"]) if cp["risk"] is not None else None,
                "risk_causes": cp["causes"],
            }
            for cp in checkpoints
        ],
    }


def _round_weather(weather: dict | None) -> dict | None:
    if weather is None:
        return None
    return {
        "wind_mph": round(weather["wind_mph"], 1),
        "rain_in": round(weather["rain_in"], 2),
        "snow_in": round(weather["snow_in"], 2),
    }


def _heatmap(keys: set, forecasts: dict, now_hour: datetime, load_lb: int, cell_deg: float) -> dict:
    """
    Compact, frontend-friendly heatmap data. For each corridor cell, one value
    per forecast hour (0..48 from now). Arrays instead of objects keep the
    JSON small, and the slider only has to pick index `h` from each array.
    `cell_deg` tells the frontend how big to draw each cell.
    """
    hours = [now_hour + timedelta(hours=h) for h in range(HEATMAP_HOURS + 1)]
    points = []
    for key in sorted(keys):
        forecast = forecasts[key]
        risk, wind, rain, snow = [], [], [], []
        for when in hours:
            w = forecast.at(when) or {"wind_mph": 0.0, "rain_in": 0.0, "snow_in": 0.0}
            risk.append(int(assess(w["wind_mph"], w["rain_in"], w["snow_in"], load_lb)["level"]))
            wind.append(round(w["wind_mph"], 1))
            rain.append(round(w["rain_in"], 2))
            snow.append(round(w["snow_in"], 2))
        points.append({"lat": key[0], "lon": key[1], "risk": risk, "wind": wind, "rain": rain, "snow": snow})
    return {"start_time": now_hour, "hours": HEATMAP_HOURS, "cell_deg": cell_deg, "points": points}
