"""
Geocoding: turn a place name ("Dallas, TX") into (lat, lon).

- With an ORS key we use the OpenRouteService geocoder (Pelias).
- Without a key we fall back to OpenStreetMap Nominatim (free, 1 req/s).
- A raw "lat,lon" string is accepted directly (handy for tests and map clicks).
"""

import re

import requests
from django.conf import settings

from .geo import Point

COORDS_PATTERN = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")
USER_AGENT = "weather-aware-truck-routing-demo/1.0"


class GeocodingError(Exception):
    """The place could not be found or the geocoding service failed."""


def geocode(query: str) -> dict:
    """Return {"name": str, "lat": float, "lon": float} for a place name."""
    match = COORDS_PATTERN.match(query)
    if match:
        lat, lon = float(match.group(1)), float(match.group(2))
        return {"name": query.strip(), "lat": lat, "lon": lon}

    try:
        if settings.ORS_API_KEY:
            result = _geocode_ors(query)
        else:
            result = _geocode_nominatim(query)
    except requests.RequestException as exc:
        raise GeocodingError(f"Geocoding service error: {exc}") from exc

    if result is None:
        raise GeocodingError(f"Location not found: '{query}'")
    return result


def as_point(place: dict) -> Point:
    return (place["lat"], place["lon"])


def _geocode_ors(query: str) -> dict | None:
    response = requests.get(
        "https://api.openrouteservice.org/geocode/search",
        params={"api_key": settings.ORS_API_KEY, "text": query, "size": 1},
        timeout=settings.HTTP_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    features = response.json().get("features", [])
    if not features:
        return None
    lon, lat = features[0]["geometry"]["coordinates"]  # GeoJSON order is [lon, lat]
    return {"name": features[0]["properties"].get("label", query), "lat": lat, "lon": lon}


def _geocode_nominatim(query: str) -> dict | None:
    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": query, "format": "json", "limit": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=settings.HTTP_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        return None
    first = results[0]
    return {"name": first["display_name"], "lat": float(first["lat"]), "lon": float(first["lon"])}
