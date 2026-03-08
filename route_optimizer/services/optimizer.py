TANK_CAPACITY_MILES = 500
MPG = 10
SAFETY_BUFFER = 20  # Never plan to have less than 20 miles left


def optimize_fuel_stops(stations_on_route, total_distance_miles, initial_fuel_miles=TANK_CAPACITY_MILES):
    # Handle no stations
    if not stations_on_route:
        return _estimate_without_stations(total_distance_miles)

    # Sort stations by position
    stations = sorted(stations_on_route, key=lambda x: x['position_miles'])
    
    stops = []
    current_pos = 0.0
    fuel_remaining = initial_fuel_miles
    i = 0

    while i < len(stations):
        s_info = stations[i]
        dist_to_s = s_info['position_miles'] - current_pos

        # Calculate next target (either next station or destination)
        next_target_pos = total_distance_miles
        if i + 1 < len(stations):
            next_target_pos = stations[i+1]['position_miles']
        
        dist_to_next_target = next_target_pos - current_pos

        # MUST stop here if we can't reach next target safely
        if dist_to_next_target > (fuel_remaining - SAFETY_BUFFER):
            # Travel to this station
            fuel_remaining -= dist_to_s
            current_pos = s_info['position_miles']
            current_price = s_info['station'].retail_price

            # Find reachable stations on a full tank
            reachable = [
                stations[j] for j in range(i + 1, len(stations))
                if stations[j]['position_miles'] - current_pos <= TANK_CAPACITY_MILES
            ]
            
            cheaper_ahead = [r for r in reachable if r['station'].retail_price < current_price]

            if cheaper_ahead:
                # Buy just enough to reach first cheaper station
                next_cheaper = cheaper_ahead[0]
                dist_needed = (next_cheaper['position_miles'] - current_pos) + SAFETY_BUFFER
                amount_to_add = max(0, dist_needed - fuel_remaining)
                amount_to_add = min(amount_to_add, TANK_CAPACITY_MILES - fuel_remaining)
            else:
                # No cheaper ahead - fill up (but not more than needed for trip)
                dist_to_dest = total_distance_miles - current_pos
                needed_for_trip = (dist_to_dest + SAFETY_BUFFER) - fuel_remaining
                amount_to_add = max(0, min(needed_for_trip, TANK_CAPACITY_MILES - fuel_remaining))

            if amount_to_add > 0:
                gallons = amount_to_add / MPG
                stops.append(_make_stop(s_info, gallons, gallons * current_price))
                fuel_remaining += amount_to_add

        i += 1

    # Final check - ensure we can reach destination
    if current_pos + fuel_remaining < total_distance_miles + SAFETY_BUFFER and stations:
        # Emergency fill at last station
        last = stations[-1]
        shortfall = (total_distance_miles + SAFETY_BUFFER) - (current_pos + fuel_remaining)
        if shortfall > 0:
            gallons = shortfall / MPG
            stops.append(_make_stop(last, gallons, gallons * last['station'].retail_price))

    return {
        'stops': stops,
        'total_cost': round(sum(s['cost'] for s in stops), 2)
    }


def _estimate_without_stations(total_distance_miles):
    from django.db.models import Avg
    from route_optimizer.models import FuelStation
    
    gallons_needed = total_distance_miles / MPG
    avg_price = FuelStation.objects.aggregate(Avg('retail_price'))['retail_price__avg']
    
    if avg_price:
        total_cost = gallons_needed * avg_price
    else:
        from django.conf import settings
        total_cost = gallons_needed * getattr(settings, 'DEFAULT_FUEL_PRICE', 3.50)
    
    return {
        'stops': [],
        'total_cost': round(total_cost, 2),
        'message': 'No stations within 10 miles of route. Cost estimated using average fuel price.'
    }


def _make_stop(station_info, gallons, cost):
    # Format a stop for API response
    s = station_info['station']
    return {
        'name': s.name,
        'city': s.city,
        'state': s.state,
        'price': s.retail_price,
        'gallons': round(gallons, 2),
        'cost': round(cost, 2),
        'position_miles': round(station_info['position_miles'], 1),
        'location': {'lat': s.latitude, 'lng': s.longitude},
    }