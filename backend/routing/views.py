from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import RouteRequestSerializer
from .services.geocoding import GeocodingError
from .services.routing_provider import RoutingError
from .services.trip_planner import plan_trip
from .services.weather import WeatherError


class HealthView(APIView):
    """GET /api/health/ -> used by Render to know the service is alive."""

    def get(self, request):
        return Response({"status": "ok"})


class RoutesView(APIView):
    """
    POST /api/routes/

    Input:  origin, destination, departure_time, load_weight_lb, interval_miles
    Output: 3 routes with checkpoints (ETA, weather, risk), route summaries,
            the recommended route and the 0-48 h corridor heatmap.
    """

    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # -> 400 with details if invalid
        data = serializer.validated_data

        try:
            result = plan_trip(
                origin_query=data["origin"],
                destination_query=data["destination"],
                departure=data["departure_time"],
                load_lb=data["load_weight_lb"],
                interval_miles=data["interval_miles"],
            )
        except GeocodingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except (RoutingError, WeatherError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(result)
