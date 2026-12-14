"""Tests for reading the OPIS CSV: US filtering and duplicate handling."""

from decimal import Decimal
from pathlib import Path

from fuel.csv_loader import read_stations

SAMPLE = Path(__file__).parent / 'fixtures' / 'stations_sample.csv'


def _by_id(rows):
    """Index a list of station dicts by OPIS ID."""
    return {r['opis_id']: r for r in rows}


def test_canadian_rows_are_dropped():
    """Stations outside the US (Canadian provinces) are excluded."""
    assert 30 not in _by_id(read_stations(SAMPLE))


def test_duplicate_station_keeps_lowest_price():
    """A station listed more than once keeps only its lowest price."""
    rows = _by_id(read_stations(SAMPLE))
    assert len([r for r in read_stations(SAMPLE) if r['opis_id'] == 20]) == 1
    assert rows[20]['price'] == Decimal('3.5')


def test_us_station_is_kept_with_normalised_fields():
    """A US station keeps its fields, with state normalised and price as Decimal."""
    rows = _by_id(read_stations(SAMPLE))
    assert rows[40] == {
        'opis_id': 40,
        'name': 'TA TEXAS',
        'address': 'I-35, EXIT 300',
        'city': 'Hillsboro',
        'state': 'TX',
        'price': Decimal('2.95'),
    }
