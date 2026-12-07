"""
Weather risk rules (straight from the assessment spec).

| Condition | Low        | Moderate  | High      | Severe    | No Travel |
| Wind      | <25 mph    | 25-34     | 35-44     | 45-54     | >=55 mph  |
| Rain      | <0.10 in/h | 0.10-0.25 | 0.25-0.50 | 0.50-1.00 | >1.00     |
| Snow      | <0.5 in/h  | 0.5-1.0   | 1.0-2.0   | 2.0-3.0   | >3.0      |

Load rules:
  - wind >= 55 mph                    -> No Travel (any load)
  - wind 45-54 mph and load > 30,000 lb -> No Travel
  - wind 35-44 mph and load > 40,000 lb -> Severe

A checkpoint's level is the WORST of all conditions.

Boundary decisions (the table shares edge values, e.g. 0.25 is in two columns):
  - Wind uses whole-mph bands, so 34.6 mph is still Moderate (< 35).
  - Rain/snow: a shared edge goes to the higher level (0.25 in/h -> High),
    except the No Travel edge, which the spec writes as strictly ">"
    (1.00 in/h rain -> Severe, 1.01 -> No Travel).
"""

from enum import IntEnum


class Risk(IntEnum):
    """IntEnum so levels can be compared (max) and averaged as numbers 0..4."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return self.name.replace("_", " ").title()  # NO_TRAVEL -> "No Travel"


# (lower bound, level): the value must be >= bound to reach that level.
WIND_BANDS = [(55, Risk.NO_TRAVEL), (45, Risk.SEVERE), (35, Risk.HIGH), (25, Risk.MODERATE)]
RAIN_BANDS = [(0.50, Risk.SEVERE), (0.25, Risk.HIGH), (0.10, Risk.MODERATE)]
SNOW_BANDS = [(2.0, Risk.SEVERE), (1.0, Risk.HIGH), (0.5, Risk.MODERATE)]
RAIN_NO_TRAVEL_ABOVE = 1.00
SNOW_NO_TRAVEL_ABOVE = 3.0

HEAVY_LOAD_NO_TRAVEL_LB = 30_000  # with wind 45-54 mph
HEAVY_LOAD_SEVERE_LB = 40_000  # with wind 35-44 mph


def _level_from_bands(value: float, bands: list[tuple[float, Risk]]) -> Risk:
    for lower_bound, level in bands:
        if value >= lower_bound:
            return level
    return Risk.LOW


def wind_risk(mph: float) -> Risk:
    return _level_from_bands(mph, WIND_BANDS)


def rain_risk(inches_per_hour: float) -> Risk:
    if inches_per_hour > RAIN_NO_TRAVEL_ABOVE:
        return Risk.NO_TRAVEL
    return _level_from_bands(inches_per_hour, RAIN_BANDS)


def snow_risk(inches_per_hour: float) -> Risk:
    if inches_per_hour > SNOW_NO_TRAVEL_ABOVE:
        return Risk.NO_TRAVEL
    return _level_from_bands(inches_per_hour, SNOW_BANDS)


def load_risk(wind_mph: float, load_lb: float) -> Risk:
    """Extra risk for heavy loads in strong wind (rollover / loss of control)."""
    if wind_mph >= 55:
        return Risk.NO_TRAVEL
    if wind_mph >= 45 and load_lb > HEAVY_LOAD_NO_TRAVEL_LB:
        return Risk.NO_TRAVEL
    if wind_mph >= 35 and load_lb > HEAVY_LOAD_SEVERE_LB:
        return Risk.SEVERE
    return Risk.LOW


def assess(wind_mph: float, rain_in: float, snow_in: float, load_lb: float) -> dict:
    """
    Classify one checkpoint. Returns the worst level and the factors that
    caused it (so the UI can explain "Severe because of wind + heavy load").
    """
    factors = {
        "wind": wind_risk(wind_mph),
        "rain": rain_risk(rain_in),
        "snow": snow_risk(snow_in),
        "load": load_risk(wind_mph, load_lb),
    }
    level = max(factors.values())
    causes = [name for name, value in factors.items() if value == level and level > Risk.LOW]
    return {"level": level, "causes": causes}
