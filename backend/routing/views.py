from datetime import timedelta

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import RouteRequestSerializer
from .services.geo import sample_checkpoints
from .services.geocoding import GeocodingError, as_point, geocode
from .services.routing_provider import RoutingError, get_routes


class HealthView(APIView):
    """GET /api/health/ -> used by Render to know the service is alive."""

    def get(self, request):
        return Response({"status": "ok"})


class RoutesView(APIView):
    """
    POST /api/routes/

    Input:  origin, destination, departure_time, load_weight_lb, interval_miles
    Output: up to 3 routes, each with its geometry and checkpoints with ETAs.
    """

    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # -> 400 with details if invalid
        data = serializer.validated_data

        try:
            origin = geocode(data["origin"])
            destination = geocode(data["destination"])
            routes = get_routes(as_point(origin), as_point(destination), data["load_weight_lb"])
        except GeocodingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RoutingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        departure = data["departure_time"]
        return Response(
            {
                "origin": origin,
                "destination": destination,
                "departure_time": departure,
                "load_weight_lb": data["load_weight_lb"],
                "interval_miles": data["interval_miles"],
                "routes": [
                    _serialize_route(index, route, departure, data["interval_miles"])
                    for index, route in enumerate(routes)
                ],
            }
        )


def _serialize_route(index, route, departure, interval_miles) -> dict:
    checkpoints = sample_checkpoints(route.points, route.cum_seconds, interval_miles)
    return {
        "id": index,
        "distance_miles": round(route.distance_miles, 1),
        "duration_hours": round(route.duration_seconds / 3600, 2),
        "arrival_time": departure + timedelta(seconds=route.duration_seconds),
        # 5 decimals ~= 1 m precision; keeps the JSON small.
        "geometry": [[round(lat, 5), round(lon, 5)] for lat, lon in route.points],
        "checkpoints": [
            {
                "mile": cp["mile"],
                "lat": round(cp["lat"], 5),
                "lon": round(cp["lon"], 5),
                "eta": departure + timedelta(seconds=cp["seconds_from_start"]),
            }
            for cp in checkpoints
        ],
    }
