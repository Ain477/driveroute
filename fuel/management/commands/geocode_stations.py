"""Geocode stored stations and export data/stations_geocoded.csv.

Pass 1: Census batch geocoder on the street address (exact, but few exits match).
Pass 2: for the rest, the Census place gazetteer centroid for the city (approximate).
"""

import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from fuel.models import Station
from fuel.services import census, gazetteer

EXPORT_FIELDS = ['opis_id', 'name', 'address', 'city', 'state', 'price', 'lat', 'lng', 'geocode_source']


class Command(BaseCommand):
    """``manage.py geocode_stations``: add coordinates to stations, then export them.

    Runs three steps in order: the Census street-address pass, the city
    centroid fallback, and the CSV export. Stations already geocoded are
    skipped by the first two steps. Needs network access.
    """

    help = 'Geocode stations and write data/stations_geocoded.csv.'

    def add_arguments(self, parser):
        """Register the ``--out`` and ``--gazetteer`` command-line options.

        Args:
            parser: The ``argparse`` parser Django builds for this command.
                ``--out`` is the export CSV path (default
                ``data/stations_geocoded.csv``). ``--gazetteer`` is the local
                gazetteer ``.txt`` path (default ``gazetteer.DEFAULT_CACHE``).
        """
        parser.add_argument('--out', default=str(settings.BASE_DIR / 'data' / 'stations_geocoded.csv'))
        parser.add_argument('--gazetteer', default=str(gazetteer.DEFAULT_CACHE))

    def handle(self, out, gazetteer, **options):
        """Run the three geocoding steps in order.

        Args:
            out: Path of the CSV to write.
            gazetteer: Path of the local gazetteer text file, downloaded if missing.
            **options: Other command options. Unused.
        """
        self._census_pass()
        self._city_pass(gazetteer)
        self._export(out)

    def _census_pass(self):
        """Geocode ungeocoded stations by street address using the Census batch API.

        Sends the stations in chunks of ``census.BATCH_LIMIT``. Each exact match
        gets its coordinates, ``geocoded=True`` and ``geocode_source='census_address'``.
        Writes a summary line of matched/total to stdout.
        """
        stations = list(Station.objects.filter(geocoded=False).order_by('opis_id'))
        matched = 0
        for start in range(0, len(stations), census.BATCH_LIMIT):
            chunk = stations[start : start + census.BATCH_LIMIT]
            rows = [{'id': str(s.opis_id), 'street': s.address, 'city': s.city, 'state': s.state} for s in chunk]
            by_id = {s.opis_id: s for s in chunk}
            for opis_id, coords in census.geocode_batch(rows).items():
                station = by_id.get(int(opis_id))
                if station and coords:
                    station.lat, station.lng = coords
                    station.geocoded = True
                    station.geocode_source = 'census_address'
                    station.save(update_fields=['lat', 'lng', 'geocoded', 'geocode_source'])
                    matched += 1
        self.stdout.write(f'Census street match: {matched}/{len(stations)}')

    def _city_pass(self, gazetteer_path):
        """Fill in the rest with the centroid of their city, marked as approximate.

        Used for stations the street pass could not match. Each one is placed
        at its city's Census place centroid, with ``geocode_source='census_city'``
        so the approximation stays visible in the data. Stations whose city is
        not in the gazetteer stay ungeocoded. Writes a filled/unresolved summary to stdout.

        Args:
            gazetteer_path: Local gazetteer text file. Downloaded first if missing.
        """
        path = gazetteer.ensure_downloaded(gazetteer_path)
        centroids = gazetteer.load_centroids(path)
        filled = missed = 0
        for station in Station.objects.filter(geocoded=False):
            point = centroids.get((station.state, gazetteer.normalise_city(station.city)))
            if point is None:
                missed += 1
                continue
            station.lat, station.lng = point
            station.geocoded = True
            station.geocode_source = 'census_city'
            station.save(update_fields=['lat', 'lng', 'geocoded', 'geocode_source'])
            filled += 1
        self.stdout.write(f'City centroid fallback: {filled} filled, {missed} unresolved')

    def _export(self, out):
        """Write every geocoded station to a CSV that ``load_stations --geocoded`` can read back.

        Columns are ``EXPORT_FIELDS``, sorted by ``opis_id``. The output
        directory is created if needed. Overwrites the file at ``out``.

        Args:
            out: Destination CSV path.
        """
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        with open(out, 'w', newline='', encoding='utf-8') as fh:
            writer = csv.DictWriter(fh, fieldnames=EXPORT_FIELDS)
            writer.writeheader()
            for s in Station.objects.filter(geocoded=True).order_by('opis_id'):
                writer.writerow({f: getattr(s, f) for f in EXPORT_FIELDS})
        self.stdout.write(f'Wrote {out}')
