"""Management command: load fuel stations into the database.

Default input is the raw OPIS CSV (no coordinates). With --geocoded it reads the
committed data/stations_geocoded.csv, which already has coordinates, so no
network geocoding is needed."""

import csv

from django.core.management.base import BaseCommand, CommandError

from fuel.csv_loader import read_stations
from fuel.models import Station


class Command(BaseCommand):
    """``manage.py load_stations CSV_PATH [--geocoded]``: import stations into the database.

    Two modes. The default reads the raw OPIS price CSV, which has no
    coordinates. ``--geocoded`` reads the export written by
    ``geocode_stations``, which does. Re-running is safe: rows are matched on
    ``opis_id`` and updated instead of duplicated.
    """

    help = (
        'Load US fuel stations. Default: read the raw OPIS CSV (no coordinates). '
        'With --geocoded: read data/stations_geocoded.csv, which already has coordinates.'
    )

    def add_arguments(self, parser):
        """Register the positional ``csv_path`` and the ``--geocoded`` flag.

        Args:
            parser: The ``argparse`` parser Django builds for this command.
        """
        parser.add_argument('csv_path')
        parser.add_argument('--geocoded', action='store_true', help='csv_path is the geocoded export')

    def handle(self, csv_path, geocoded, **options):
        """Load stations from ``csv_path`` and report how many were loaded.

        Raw OPIS mode runs ``read_stations`` (which dedupes by ID and keeps the
        lowest price) and upserts each row with ``update_or_create``. Geocoded
        mode delegates to ``_load_geocoded``.

        Args:
            csv_path: Path to the CSV to import.
            geocoded: True to read the geocoded export format instead of raw OPIS.
            **options: Other command options. Unused.
        """
        if geocoded:
            count = self._load_geocoded(csv_path)
        else:
            rows = read_stations(csv_path)
            for row in rows:
                Station.objects.update_or_create(opis_id=row['opis_id'], defaults=row)
            count = len(rows)
        self.stdout.write(f'Loaded {count} stations.')

    def _load_geocoded(self, path):
        """Upsert stations from the geocoded export, which already has coordinates.

        Every row must have a ``lat`` value. Rows are upserted by ``opis_id``
        and marked ``geocoded=True`` with their stored ``geocode_source``.

        Args:
            path: Path to ``data/stations_geocoded.csv`` or a file in the same format.

        Returns:
            int: Number of rows loaded.

        Raises:
            CommandError: If a row has no latitude, so the file is incomplete.
        """
        count = 0
        with open(path, newline='', encoding='utf-8') as fh:
            for row in csv.DictReader(fh):
                if not row.get('lat'):
                    raise CommandError(f'missing coordinates for opis_id {row["opis_id"]}')
                defaults = {
                    'name': row['name'],
                    'address': row['address'],
                    'city': row['city'],
                    'state': row['state'],
                    'price': row['price'],
                    'lat': float(row['lat']),
                    'lng': float(row['lng']),
                    'geocoded': True,
                    'geocode_source': row['geocode_source'],
                }
                Station.objects.update_or_create(opis_id=int(row['opis_id']), defaults=defaults)
                count += 1
        return count
