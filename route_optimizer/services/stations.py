import math
import time
import numpy as np
from scipy.spatial import cKDTree
from route_optimizer.models import FuelStation

# Constants
SEARCH_RADIUS_MILES = 10
QUERY_INTERVAL_MILES = 25
EARTH_RADIUS_MILES = 3958.8
CACHE_DURATION = 3600  # 1 hour

class StationSearchService:
    _tree = None
    _stations_cache = []
    _last_build_time = None

    @classmethod
    def _get_index(cls):
        # Lazy-loads and caches the KD-Tree with expiration.
        now = time.time()
        if (cls._tree is None or 
            cls._last_build_time is None or 
            now - cls._last_build_time > CACHE_DURATION):
            
            stations = list(FuelStation.objects.all().only(
                'id', 'opis_id', 'name', 'city', 'state',
                'retail_price', 'latitude', 'longitude'
            ))
            
            if stations:
                # Vectorized conversion to 3D Cartesian
                lats = np.radians([s.latitude for s in stations])
                lngs = np.radians([s.longitude for s in stations])
                
                x = EARTH_RADIUS_MILES * np.cos(lats) * np.cos(lngs)
                y = EARTH_RADIUS_MILES * np.cos(lats) * np.sin(lngs)
                z = EARTH_RADIUS_MILES * np.sin(lats)
                
                cls._tree = cKDTree(np.column_stack((x, y, z)))
                cls._stations_cache = stations
                cls._last_build_time = now
            
        return cls._tree, cls._stations_cache

    @classmethod
    def _batch_haversine_distances(cls, points):
        # Calculate distances between consecutive points in batch using NumPy.
        if len(points) < 2:
            return np.array([])
        
        # Convert all points to radians at once
        points_rad = np.radians(points)
        lats = points_rad[:, 0]
        lngs = points_rad[:, 1]

        dlat = lats[1:] - lats[:-1]
        dlon = lngs[1:] - lngs[:-1]
        
        # Vectorized Haversine formula
        lat1 = lats[:-1]
        lat2 = lats[1:]
        
        a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
        distances = 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(a))
        
        return distances

    @classmethod
    def find_stations_along_route(cls, geometry):
        if not geometry or len(geometry) < 2:
            return []

        tree, stations = cls._get_index()
        if not tree or not stations:
            return []

        # Pre-calculate all segment distances in one batch operation
        segment_distances = cls._batch_haversine_distances(geometry)
        
        station_map = {}
        cumulative_dist = 0.0
        last_query_dist = -float('inf')  # Force query at start
        
        # Process each point, but only query at intervals
        for i in range(len(geometry)):
            # Add segment distance (except for first point)
            if i > 0:
                cumulative_dist += segment_distances[i-1]
            
            if (cumulative_dist - last_query_dist >= QUERY_INTERVAL_MILES) or (i == len(geometry) - 1):
                lat, lng = geometry[i]
                lat_r, lng_r = math.radians(lat), math.radians(lng)
                
                qx = EARTH_RADIUS_MILES * math.cos(lat_r) * math.cos(lng_r)
                qy = EARTH_RADIUS_MILES * math.cos(lat_r) * math.sin(lng_r)
                qz = EARTH_RADIUS_MILES * math.sin(lat_r)
                
                # Find stations within search radius
                indices = tree.query_ball_point([qx, qy, qz], r=SEARCH_RADIUS_MILES)
                
                # Add new stations to map
                for idx in indices:
                    station = stations[idx]
                    if station.id not in station_map:
                        station_map[station.id] = {
                            'station': station,
                            'position_miles': round(cumulative_dist, 2)
                        }
                
                last_query_dist = cumulative_dist
        
        return sorted(station_map.values(), key=lambda x: x['position_miles'])