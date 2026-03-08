import csv
import time
from django.core.management.base import BaseCommand
import requests
from route_optimizer.models import FuelStation

US_STATES = {
    'AL','AK','AZ','AR','CA','CO','CT','DE','FL','GA','HI','ID','IL',
    'IN','IA','KS','KY','LA','ME','MD','MA','MI','MN','MS','MO','MT',
    'NE','NV','NH','NJ','NM','NY','NC','ND','OH','OK','OR','PA','RI',
    'SC','SD','TN','TX','UT','VT','VA','WA','WV','WI','WY','DC',
}


class Command(BaseCommand):
    help = 'Import fuel stations from CSV, deduplicate, geocode via Nominatim, and bulk insert.'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', type=str, help='Path to the fuel prices CSV file')
        parser.add_argument('--dry-run', action='store_true', help='Preview without inserting')
        parser.add_argument('--limit', type=int, default=0, help='Limit rows to process (0=all)')

    def handle(self, *args, **options):
        csv_path = options['csv_path']
        dry_run = options['dry_run']
        limit = options['limit']

        self.stdout.write('Reading CSV...')
        best = {}
        skipped_non_us = 0

        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                state = row['State'].strip()

                # Filter out Canadian provinces — assignment requires USA only
                if state not in US_STATES:
                    skipped_non_us += 1
                    continue

                opis_id = int(row['OPIS Truckstop ID'].strip())
                price = float(row['Retail Price'].strip())

                # Keep lowest price per station (dedup by OPIS ID)
                if opis_id not in best or price < best[opis_id]['price']:
                    best[opis_id] = {
                        'opis_id': opis_id,
                        'name': row['Truckstop Name'].strip(),
                        'address': row['Address'].strip(),
                        'city': row['City'].strip(),
                        'state': state,
                        'rack_id': int(row['Rack ID'].strip()) if row.get('Rack ID', '').strip() else None,
                        'price': price,
                    }

        stations = list(best.values())
        self.stdout.write(f'Found {len(stations)} unique US stations after deduplication.')
        if skipped_non_us:
            self.stdout.write(f'Skipped {skipped_non_us} non-US rows (Canadian provinces).')

        if limit > 0:
            stations = stations[:limit]
            self.stdout.write(f'Limited to {limit} stations.')

        if dry_run:
            self.stdout.write(self.style.SUCCESS(f'[DRY RUN] Would insert {len(stations)} stations.'))
            for s in stations[:10]:
                self.stdout.write(f"  {s['opis_id']}: {s['name']} ({s['city']}, {s['state']}) ${s['price']:.3f}")
            return

        self.stdout.write('Geocoding stations via Nominatim (1 req/sec)...')
        to_create = []
        failed = 0
        for i, s in enumerate(stations):
            coords = self._geocode(s['address'], s['city'], s['state'])
            if coords:
                to_create.append(FuelStation(
                    opis_id=s['opis_id'],
                    name=s['name'],
                    address=s['address'],
                    city=s['city'],
                    state=s['state'],
                    rack_id=s['rack_id'],
                    retail_price=s['price'],
                    latitude=coords[0],
                    longitude=coords[1],
                ))
            else:
                failed += 1

            if (i + 1) % 50 == 0:
                self.stdout.write(f'  Geocoded {i + 1}/{len(stations)} ({failed} failed)')

            time.sleep(1)  # Nominatim rate limit

        FuelStation.objects.all().delete()
        FuelStation.objects.bulk_create(to_create, batch_size=500)
        self.stdout.write(self.style.SUCCESS(
            f'Imported {len(to_create)} stations ({failed} failed geocoding).'
        ))

    def _geocode(self, address, city, state):
        query = f"{address}, {city}, {state}, USA"
        try:
            resp = requests.get(
                'https://nominatim.openstreetmap.org/search',
                params={'q': query, 'format': 'json', 'limit': 1, 'countrycodes': 'us'},
                headers={'User-Agent': 'FuelRouteOptimizer/1.0'},
                timeout=10,
            )
            results = resp.json()
            if results:
                return float(results[0]['lat']), float(results[0]['lon'])
        except Exception:
            pass
        # Fallback: city + state only
        try:
            resp = requests.get(
                'https://nominatim.openstreetmap.org/search',
                params={'q': f"{city}, {state}, USA", 'format': 'json', 'limit': 1, 'countrycodes': 'us'},
                headers={'User-Agent': 'FuelRouteOptimizer/1.0'},
                timeout=10,
            )
            results = resp.json()
            if results:
                return float(results[0]['lat']), float(results[0]['lon'])
        except Exception:
            pass
        return None
