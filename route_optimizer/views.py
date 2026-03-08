from concurrent.futures import ThreadPoolExecutor
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import RouteRequestSerializer
from .services.routing import RoutingService, GeocodingService
from .services.stations import StationSearchService
from .services.optimizer import optimize_fuel_stops


class RouteOptimizeView(APIView):

    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        start_name = serializer.validated_data['start']
        finish_name = serializer.validated_data['finish']

        # 1. Geocode start and finish in parallel
        with ThreadPoolExecutor(max_workers=2) as pool:
            start_future = pool.submit(GeocodingService.geocode, start_name)
            end_future = pool.submit(GeocodingService.geocode, finish_name)
            start_coords = start_future.result()
            end_coords = end_future.result()

        if not start_coords:
            return Response(
                {'error': f"Could not geocode start location: '{start_name}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not end_coords:
            return Response(
                {'error': f"Could not geocode finish location: '{finish_name}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 2. Get route (1 API call, cached for 24h)
        try:
            route = RoutingService.get_route(start_coords, end_coords)
        except Exception as e:
            return Response(
                {'error': f'Routing failed: {str(e)}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # 3. Find stations along route
        stations = StationSearchService.find_stations_along_route(
            route['geometry']
        )

        # 4. Optimize fuel stops
        result = optimize_fuel_stops(stations, route['distance_miles'])

        return Response({
            'route': {
                'distance_miles': round(route['distance_miles'], 1),
                'geometry': route['geometry_encoded'],
                'encoding': 'google',
                'bounds': route['bounds'],
            },
            'fuel_stops': result['stops'],
            'total_cost': result['total_cost'],
        })
