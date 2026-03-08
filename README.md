# Fuel Route Optimizer API

A high-performance Django REST API that calculates the optimal driving route and fuel stops for long-distance trips across the USA.

## 🚀 Features

-   **Intelligent Fuel Optimization**: Uses a look-ahead greedy algorithm to find the cheapest fuel stops without exceeding the vehicle's range (500 miles/tank).
-   **Spatial Search**: High-performance station lookups using a **KD-Tree** (SciPy) to filter stations within a 10-mile corridor of the route.
-   **Dual Routing Support**: Primary integration with **OSRM** (Open Source Routing Machine) and fallback to **OpenRouteService**.
-   **Performance Focused**: 
    -   Parallel geocoding of start/end locations.
    -   Aggressive **Redis caching** for routes, geocoding, and spatial indices.
    -   Vectorized distance calculations using NumPy.

## 🛠️ Tech Stack

| Component | Technology |
| :--- | :--- |
| **Framework** | Django 6.0.3, DRF |
| **Database** | PostgreSQL (PostGIS optional) |
| **Caching** | Redis |
| **Algorithms** | SciPy (KD-Tree), NumPy |
| **Data Source** | OPIS Fuel Prices (CSV) |
| **Geocoding** | Nominatim (OpenStreetMap) |

## 📋 Prerequisites

-   Python 3.12+
-   PostgreSQL
-   Redis
-   (Optional) OpenRouteService API Key

## ⚙️ Setup & Installation

1.  **Clone the Repository**
    ```bash
    https://github.com/ashenafi-16/fuel-route-optimizer-api.git
    cd fuel-route-optimizer-api
    ```

2.  **Create Virtual Environment**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    ```

3.  **Configuration**
    Copy the example environment file and fill in your credentials:
    ```bash
    cp .env.example .env
    ```

4.  **Database Setup**
    Create a PostgreSQL database named `fuel_route_db`:
    ```bash
    createdb fuel_route_db
    ```
    Run migrations:
    ```bash
    python manage.py migrate
    ```

5.  **Import Data**
    Import the fuel station data from the provided CSV (geocoding ~1 per sec):
    ```bash
    python manage.py import_stations fuel-prices-for-be-assessment.csv
    ```

6.  **Run Server**
    ```bash
    python manage.py runserver
    ```

## 📡 API Documentation

### Optimize Route
`POST /api/route/optimize/`

**Request Body:**
```json
{
  "start": "New York, NY",
  "finish": "Los Angeles, CA"
}
```

**Response Example:**
```json
{
  "route": {
    "distance_miles": 2790.5,
    "geometry": "encoded_polyline_string...",
    "bounds": { "northeast": {...}, "southwest": {...} }
  },
  "fuel_stops": [
    {
      "name": "Love's Travel Stop",
      "city": "Oklahoma City",
      "state": "OK",
      "price": 3.15,
      "gallons": 45.0,
      "cost": 141.75,
      "position_miles": 450.2,
      "location": { "lat": 35.467, "lng": -97.513 }
    }
  ],
  "total_cost": 879.45
}
```

## 🧪 Testing

Run the test suite using Django's test runner:
```bash
python manage.py test route_optimizer
```

## 📂 Project Structure

-   `fuel_route_project/`: Project configuration and settings.
-   `route_optimizer/`: Core application logic.
    -   `services/`: Business logic for routing, station search, and optimization.
    -   `management/`: Custom CLI commands for data import.
    -   `models.py`: Database schema for fuel stations.
