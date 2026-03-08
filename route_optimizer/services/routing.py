import hashlib
import requests
import polyline
from django.core.cache import cache
from django.conf import settings


# Conversion factor
METERS_TO_MILES = 0.000621371


class RoutingService:
    """Get driving route between two points. OSRM primary, ORS fallback.
    Results are cached in Redis for 24 hours.
    """
    @staticmethod
    def get_route(start_coords, end_coords):

        cache_key = RoutingService._cache_key(start_coords, end_coords)
        cached = cache.get(cache_key)
        if cached:
            return cached

        result = RoutingService._osrm_route(start_coords, end_coords)
        if not result:
            result = RoutingService._ors_route(start_coords, end_coords)
        if not result:
            raise Exception("Both OSRM and ORS routing failed.")

        cache.set(cache_key, result, timeout=86400)
        return result

    @staticmethod
    def _cache_key(start, end):
        raw = f"{start[0]:.5f},{start[1]:.5f}|{end[0]:.5f},{end[1]:.5f}"
        return f"route:{hashlib.md5(raw.encode()).hexdigest()}"

    @staticmethod
    def _osrm_route(start, end):
        url = (
            f"http://router.project-osrm.org/route/v1/driving/"
            f"{start[1]},{start[0]};{end[1]},{end[0]}"
            f"?overview=full&geometries=polyline&steps=false"
        )
        try:
            resp = requests.get(url, timeout=15)
            data = resp.json()
            if data.get('code') != 'Ok':
                return None
            route = data['routes'][0]
            geom_encoded = route['geometry']
            geom_decoded = polyline.decode(geom_encoded)
            return {
                'distance_miles': route['distance'] * METERS_TO_MILES,
                'geometry': geom_decoded,
                'geometry_encoded': geom_encoded,
                'bounds': RoutingService._calculate_bounds(geom_decoded),
            }
        except Exception:
            return None

    @staticmethod
    def _ors_route(start, end):
        # OpenRouteService fallback.
        api_key = getattr(settings, 'ORS_API_KEY', '')
        if not api_key or api_key == 'your-ors-api-key-here':
            return None
        url = 'https://api.openrouteservice.org/v2/directions/driving-car'
        try:
            resp = requests.post(
                url,
                json={'coordinates': [[start[1], start[0]], [end[1], end[0]]]},
                headers={'Authorization': api_key, 'Content-Type': 'application/json'},
                timeout=15,
            )
            data = resp.json()
            seg = data['routes'][0]['summary']
            geom_encoded = data['routes'][0]['geometry']
            geom_decoded = polyline.decode(geom_encoded)
            return {
                'distance_miles': seg['distance'] * METERS_TO_MILES,
                'geometry': geom_decoded,
                'geometry_encoded': geom_encoded,
                'bounds': RoutingService._calculate_bounds(geom_decoded),
            }
        except Exception:
            return None

    @staticmethod
    def _calculate_bounds(geometry):
        if not geometry:
            return None
        lats = [p[0] for p in geometry]
        lngs = [p[1] for p in geometry]
        return {
            'northeast': {'lat': max(lats), 'lng': max(lngs)},
            'southwest': {'lat': min(lats), 'lng': min(lngs)},
        }


class GeocodingService:
    # Geocode a place name to (lat, lng) via Nominatim.

    @staticmethod
    def geocode(place_name):
        cache_key = f"geo:{hashlib.md5(place_name.lower().encode()).hexdigest()}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        try:
            resp = requests.get(
                'https://nominatim.openstreetmap.org/search',
                params={'q': place_name, 'format': 'json', 'limit': 1, 'countrycodes': 'us'},
                headers={'User-Agent': 'FuelRouteOptimizer/1.0'},
                timeout=10,
            )
            results = resp.json()
            if results:
                coords = (float(results[0]['lat']), float(results[0]['lon']))
                cache.set(cache_key, coords, timeout=86400 * 7)
                return coords
        except Exception:
            pass
        return None
