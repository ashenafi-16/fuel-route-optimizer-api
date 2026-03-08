from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(
        max_length=200,
        help_text="Start location (e.g. 'New York, NY')"
    )
    finish = serializers.CharField(
        max_length=200,
        help_text="Finish location (e.g. 'Los Angeles, CA')"
    )


class FuelStopSerializer(serializers.Serializer):
    name = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    price = serializers.FloatField()
    gallons = serializers.FloatField()
    cost = serializers.FloatField()
    position_miles = serializers.FloatField()
    location = serializers.DictField()


class BoundsSerializer(serializers.Serializer):
    northeast = serializers.DictField()
    southwest = serializers.DictField()


class RouteInfoSerializer(serializers.Serializer):
    distance_miles = serializers.FloatField()
    geometry = serializers.CharField()  # Encoded polyline
    encoding = serializers.CharField(default="google")
    bounds = BoundsSerializer()


class RouteResponseSerializer(serializers.Serializer):
    route = RouteInfoSerializer()
    fuel_stops = FuelStopSerializer(many=True)
    total_cost = serializers.FloatField()
