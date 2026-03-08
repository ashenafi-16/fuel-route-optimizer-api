from django.test import TestCase
from route_optimizer.services.optimizer import optimize_fuel_stops, TANK_CAPACITY_MILES


class MockStation:
    # Mock FuelStation for testing without database.
    def __init__(self, name, city, state, price, lat, lng):
        self.name = name
        self.city = city
        self.state = state
        self.retail_price = price
        self.latitude = lat
        self.longitude = lng


class OptimizerTest(TestCase):
    def test_no_stations_returns_estimate(self):
        result = optimize_fuel_stops([], 1000)
        self.assertEqual(result['stops'], [])
        self.assertGreater(result['total_cost'], 0)

    def test_single_station(self):
        stations = [{
            'station': MockStation('TestStop', 'TestCity', 'TX', 3.0, 30.0, -90.0),
            'position_miles': 200,
        }]
        result = optimize_fuel_stops(stations, 600)
        # self.assertGreater(result['total_cost'], 0)
        self.assertEqual(len(result['stops']), 1)
        self.assertEqual(result['stops'][0]['price'], 3.0)
        self.assertAlmostEqual(result['total_cost'], 36.0)  

    def test_never_exceeds_range(self):
        # Verify optimizer never plans gaps larger than tank capacity.
        stations = [
            {'station': MockStation(f'Stop{i}', 'City', 'TX', 3.0 + i * 0.1, 30.0, -90.0 + i),
             'position_miles': i * 100}
            for i in range(1, 25)
        ]
        result = optimize_fuel_stops(stations, 2500)
        positions = [0] + [s['position_miles'] for s in result['stops']] + [2500]
        for i in range(1, len(positions)):
            gap = positions[i] - positions[i - 1]
            self.assertLessEqual(gap, TANK_CAPACITY_MILES,
                                 f"Gap of {gap} miles between positions {positions[i-1]} and {positions[i]}")

    def test_prefers_cheaper_station(self):
        # Optimizer should prefer cheaper stations when reachable.
        expensive = MockStation('Expensive', 'City', 'TX', 5.0, 30.0, -90.0)
        cheap = MockStation('Cheap', 'City', 'TX', 2.0, 31.0, -89.0)
        stations = [
            {'station': expensive, 'position_miles': 100},
            {'station': cheap, 'position_miles': 200},
        ]
        result = optimize_fuel_stops(stations, 600)
        cheap_used = any(stop['price'] == 2.0 for stop in result['stops'])
        self.assertTrue(cheap_used, "Cheap station should be used in optimal solution")
        
        # also verify the solution is actually cheaper
        expensive_only = {
            'stops': [{'price': 5.0, 'position_miles': 50}],
            'total_cost': 250.0  
        }
        self.assertLess(result['total_cost'], expensive_only['total_cost'])