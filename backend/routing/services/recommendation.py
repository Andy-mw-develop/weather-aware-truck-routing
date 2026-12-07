"""
Route summaries and the recommendation.

Miles per risk level:
  Each checkpoint "owns" the stretch of road closest to it: from the midpoint
  with the previous checkpoint to the midpoint with the next one. Its risk
  level is applied to those miles. Example with checkpoints at miles 0, 25, 50:
  mile 0 owns 0-12.5, mile 25 owns 12.5-37.5, mile 50 owns 37.5-50.

Ranking (spec order, compared one after another like a dictionary sort):
  0. Fewest No Travel miles (implicit: No Travel is worse than Severe)
  1. Fewest Severe miles
  2. Fewest High miles
  3. Lowest average risk (distance-weighted, Low=0 ... No Travel=4)
  4. Shortest travel time
"""

from .risk import Risk

# (summary field, human description, rounding used when comparing)
CRITERIA = [
    ("no_travel_miles", "fewest No Travel miles", 1),
    ("severe_miles", "fewest Severe miles", 1),
    ("high_miles", "fewest High miles", 1),
    ("average_risk", "lowest average risk", 2),
    ("duration_hours", "shortest travel time", 2),
]


def summarize(checkpoints: list[dict], duration_hours: float) -> dict:
    """
    `checkpoints` need "mile" and "risk" (a Risk, or None when no forecast).
    Returns the numbers the ranking uses.
    """
    miles_by_level = {level: 0.0 for level in Risk}
    unknown_miles = 0.0
    weighted_sum = 0.0
    marks = [cp["mile"] for cp in checkpoints]

    for i, cp in enumerate(checkpoints):
        start = (marks[i - 1] + marks[i]) / 2 if i > 0 else marks[0]
        end = (marks[i] + marks[i + 1]) / 2 if i < len(marks) - 1 else marks[-1]
        miles = end - start
        if cp["risk"] is None:
            unknown_miles += miles
            continue
        miles_by_level[cp["risk"]] += miles
        weighted_sum += cp["risk"] * miles

    known_miles = sum(miles_by_level.values())
    levels = [cp["risk"] for cp in checkpoints if cp["risk"] is not None]
    return {
        "miles_by_level": {level.label: round(m, 1) for level, m in miles_by_level.items()},
        "unknown_miles": round(unknown_miles, 1),
        "no_travel_miles": round(miles_by_level[Risk.NO_TRAVEL], 1),
        "severe_miles": round(miles_by_level[Risk.SEVERE], 1),
        "high_miles": round(miles_by_level[Risk.HIGH], 1),
        "average_risk": round(weighted_sum / known_miles, 2) if known_miles else 0.0,
        "max_level": max(levels).label if levels else None,
        "duration_hours": duration_hours,
    }


def ranking_key(summary: dict) -> tuple:
    return tuple(round(summary[field], digits) for field, _, digits in CRITERIA)


def recommend(summaries: list[dict]) -> dict:
    """
    Pick the best route. Returns {"route_id", "ranking", "reason"}.
    `summaries` are indexed by route id.
    """
    ranking = sorted(range(len(summaries)), key=lambda i: ranking_key(summaries[i]))
    best = ranking[0]
    return {
        "route_id": best,
        "ranking": ranking,
        "reason": _explain(best, ranking[1:], summaries),
        "safe_to_travel": summaries[best]["no_travel_miles"] == 0,
    }


def _explain(best: int, others: list[int], summaries: list[dict]) -> str:
    """One sentence saying which criterion decided the winner."""
    if not others:
        return "Only one route was found."
    runner_up = others[0]
    b, r = summaries[best], summaries[runner_up]
    for field, description, digits in CRITERIA:
        if round(b[field], digits) != round(r[field], digits):
            unit = " h" if field == "duration_hours" else "" if field == "average_risk" else " mi"
            text = (
                f"Route {best + 1} has the {description}: "
                f"{b[field]}{unit} vs {r[field]}{unit} on Route {runner_up + 1}."
            )
            if field == "duration_hours":
                text = "Weather risk is equal on the top routes. " + text
            return text
    return f"Routes {best + 1} and {runner_up + 1} are equivalent; Route {best + 1} was listed first."
