"""
Pure geometry helpers (no network, easy to unit-test).

Conventions used across the backend:
- A point is (lat, lon) in degrees.
- A route geometry is a list of points (a polyline).
- `cum_seconds[i]` is the driving time from the start of the route to point i.
"""

import math

EARTH_RADIUS_MILES = 3958.8
METERS_PER_MILE = 1609.344

Point = tuple[float, float]


def haversine_miles(a: Point, b: Point) -> float:
    """Great-circle distance between two (lat, lon) points, in miles."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


def cumulative_miles(points: list[Point]) -> list[float]:
    """cum[i] = miles driven from points[0] to points[i] along the polyline."""
    cum = [0.0]
    for prev, curr in zip(points, points[1:]):
        cum.append(cum[-1] + haversine_miles(prev, curr))
    return cum


def build_cumulative_seconds(
    points: list[Point], spans: list[tuple[int, int, float]]
) -> list[float]:
    """
    Turn routing-API timing into "seconds from start" for every polyline point.

    Routing APIs give durations for *spans* of the polyline (a step from index
    `start` to index `end` takes `duration` seconds). Inside a span we spread
    the time proportionally to distance (i.e. constant speed within one step).
    This keeps ETAs realistic: highway steps are fast, city steps are slow.
    """
    miles = cumulative_miles(points)
    seconds = [0.0] * len(points)
    for start, end, duration in spans:
        span_miles = miles[end] - miles[start]
        for i in range(start + 1, end + 1):
            if span_miles > 0:
                fraction = (miles[i] - miles[start]) / span_miles
            else:
                fraction = 1.0
            seconds[i] = seconds[start] + fraction * duration
    return seconds


def sample_checkpoints(
    points: list[Point], cum_seconds: list[float], interval_miles: float
) -> list[dict]:
    """
    Walk along the route and drop a checkpoint every `interval_miles`.

    The origin (mile 0) and destination (last mile) are always included.
    Each checkpoint is linearly interpolated between the two polyline points
    around it, both in position and in time.
    Returns: [{"mile", "lat", "lon", "seconds_from_start"}, ...]
    """
    miles = cumulative_miles(points)
    total = miles[-1]

    targets = [m * interval_miles for m in range(int(total // interval_miles) + 1)]
    if total - targets[-1] > 0.5:  # avoid a duplicate point right at the end
        targets.append(total)
    else:
        targets[-1] = total

    checkpoints = []
    i = 0  # index of the polyline segment we are currently on
    for target in targets:
        # Move forward until the segment [i, i+1] contains the target mile.
        while i < len(points) - 2 and miles[i + 1] < target:
            i += 1
        seg_len = miles[i + 1] - miles[i]
        t = (target - miles[i]) / seg_len if seg_len > 0 else 0.0
        t = min(max(t, 0.0), 1.0)
        checkpoints.append(
            {
                "mile": round(target, 1),
                "lat": points[i][0] + t * (points[i + 1][0] - points[i][0]),
                "lon": points[i][1] + t * (points[i + 1][1] - points[i][1]),
                "seconds_from_start": cum_seconds[i]
                + t * (cum_seconds[i + 1] - cum_seconds[i]),
            }
        )
    return checkpoints


def detour_via_point(origin: Point, destination: Point, offset_fraction: float) -> Point:
    """
    A point to the side of the straight line origin -> destination.

    Used to force the routing engine to produce a different route: we ask for
    origin -> via -> destination. `offset_fraction` is the sideways distance as
    a fraction of the trip length (positive = left side, negative = right side).
    Works on a local flat approximation, which is fine for this purpose.
    """
    mid_lat = (origin[0] + destination[0]) / 2
    mid_lon = (origin[1] + destination[1]) / 2
    cos_lat = math.cos(math.radians(mid_lat))  # 1 deg of lon is shorter near the poles

    # Direction vector in "flat" units (x = east, y = north).
    dx = (destination[1] - origin[1]) * cos_lat
    dy = destination[0] - origin[0]
    # Perpendicular vector (rotate 90 degrees), scaled by the offset.
    px, py = -dy * offset_fraction, dx * offset_fraction

    return (mid_lat + py, mid_lon + px / cos_lat)
