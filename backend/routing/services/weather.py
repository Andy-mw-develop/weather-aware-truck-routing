"""
Hourly weather forecasts from Open-Meteo (free, no API key).

Key ideas:
- QUOTA: the free tier allows 600 calls/minute and 5,000/hour, and EVERY
  LOCATION counts as one call, even inside a batched request. So the number of
  locations per search is the thing to keep small (see trip_planner).
- GRID: every location is rounded to a grid cell (0.1 degree = ~7 miles, or
  larger for long trips). Checkpoints that are close together, or shared by
  several routes, reuse the same forecast.
- BATCHING: Open-Meteo accepts many coordinates in one request, so 150
  locations cost 2 HTTP requests instead of 150, sent in parallel.
- CACHE: forecasts are cached for 30 minutes (Django cache) so repeating a
  search is instant and does not spend quota.
- UNITS: we ask for mph and inches, the same units as the risk table, so no
  conversion is needed. Hourly rain/snowfall are the totals of the preceding
  hour, which is exactly "inches per hour".
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

API_URL = "https://api.open-meteo.com/v1/forecast"
BATCH_SIZE = 100  # locations per request (keeps the URL short)
CACHE_SECONDS = 30 * 60
HTTP_TOO_MANY_REQUESTS = 429

GridKey = tuple[float, float]


class WeatherError(Exception):
    """The weather service failed. The message is safe to show to users."""


@dataclass
class Forecast:
    """Hourly series for one grid cell. times[i] is a unix timestamp (UTC)."""

    times: list[int]
    wind_mph: list[float]
    rain_in: list[float]
    snow_in: list[float]

    def at(self, when: datetime) -> dict | None:
        """Weather for the hour closest to `when`, or None if out of range."""
        index = round((when.timestamp() - self.times[0]) / 3600)
        if not 0 <= index < len(self.times):
            return None
        return {
            "wind_mph": self.wind_mph[index] or 0.0,  # API may return null
            "rain_in": self.rain_in[index] or 0.0,
            "snow_in": self.snow_in[index] or 0.0,
        }


def grid_key(lat: float, lon: float, cell_deg: float = 0.1) -> GridKey:
    """Center of the grid cell containing (lat, lon), for a cell size in degrees."""
    return (round(round(lat / cell_deg) * cell_deg, 4), round(round(lon / cell_deg) * cell_deg, 4))


def get_forecasts(keys: set[GridKey], start: datetime, end: datetime) -> dict[GridKey, Forecast]:
    """
    Hourly forecasts between `start` and `end` (UTC, whole hours) for every grid
    cell in `keys`. Uses the cache first, then fetches the missing ones.
    """
    start_hour = start.strftime("%Y-%m-%dT%H:00")
    end_hour = end.strftime("%Y-%m-%dT%H:00")

    def cache_key(key: GridKey) -> str:
        return f"wx:{key[0]}:{key[1]}:{start_hour}:{end_hour}"

    forecasts: dict[GridKey, Forecast] = {}
    missing = []
    for key in keys:
        cached = cache.get(cache_key(key))
        if cached is not None:
            forecasts[key] = cached
        else:
            missing.append(key)

    # Download all batches at the same time (network waiting, so threads help).
    batches = [missing[i : i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
    with ThreadPoolExecutor(max_workers=max(1, len(batches))) as pool:
        downloaded = pool.map(lambda batch: _fetch_batch(batch, start_hour, end_hour), batches)
        for batch, batch_forecasts in zip(batches, downloaded):
            for key, forecast in zip(batch, batch_forecasts):
                forecasts[key] = forecast
                cache.set(cache_key(key), forecast, CACHE_SECONDS)
    return forecasts


def _fetch_batch(keys: list[GridKey], start_hour: str, end_hour: str) -> list[Forecast]:
    try:
        response = requests.get(
            API_URL,
            params={
                "latitude": ",".join(str(lat) for lat, _ in keys),
                "longitude": ",".join(str(lon) for _, lon in keys),
                "hourly": "wind_speed_10m,rain,snowfall",
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timeformat": "unixtime",
                "timezone": "GMT",
                "start_hour": start_hour,
                "end_hour": end_hour,
            },
            timeout=settings.HTTP_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        # Full details go to the server log; the user gets a short, clear message.
        logger.warning("Open-Meteo request failed: %s", exc)
        status = getattr(exc.response, "status_code", None)
        if status == HTTP_TOO_MANY_REQUESTS:
            raise WeatherError(
                "The weather service is busy (free-tier request limit). Please try again in a minute."
            ) from exc
        raise WeatherError("The weather service is not responding right now. Please try again.") from exc

    payload = response.json()
    results = payload if isinstance(payload, list) else [payload]  # 1 location -> object
    return [
        Forecast(
            times=r["hourly"]["time"],
            wind_mph=r["hourly"]["wind_speed_10m"],
            rain_in=r["hourly"]["rain"],
            snow_in=r["hourly"]["snowfall"],
        )
        for r in results
    ]
