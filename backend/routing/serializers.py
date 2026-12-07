from rest_framework import serializers

MAX_LEGAL_LOAD_LB = 80_000


class RouteRequestSerializer(serializers.Serializer):
    """Validates the JSON body of POST /api/routes/."""

    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    departure_time = serializers.DateTimeField()  # ISO 8601, e.g. 2026-12-08T06:00:00-05:00
    load_weight_lb = serializers.IntegerField(min_value=0, max_value=MAX_LEGAL_LOAD_LB)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate(self, data):
        if data["origin"].strip().lower() == data["destination"].strip().lower():
            raise serializers.ValidationError("Origin and destination must be different.")
        return data
