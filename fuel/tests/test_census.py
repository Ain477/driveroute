"""Tests for the Census batch geocoder client with mocked HTTP."""

from unittest import mock

import pytest

from fuel.services import census


def _resp(json_body=None, text=None):
    """Build a mock HTTP response with the given JSON body or text."""
    m = mock.Mock()
    m.raise_for_status = mock.Mock()
    m.json.return_value = json_body
    m.text = text
    return m


def test_batch_parses_matches_and_misses():
    """Batch rows parse matched coordinates as (lat, lng) and mark misses as None."""
    text = (
        '"1","I-44, EXIT 283, Big Cabin, OK, ","Match","Exact","I-44, BIG CABIN, OK","-95.2,36.6","1","L"\n'
        '"2","bad, bad, ZZ, ","No_Match"\n'
    )
    rows = [
        {'id': '1', 'street': 'x', 'city': 'y', 'state': 'OK'},
        {'id': '2', 'street': 'bad', 'city': 'bad', 'state': 'ZZ'},
    ]
    with mock.patch('fuel.services.census.requests.post', return_value=_resp(text=text)):
        out = census.geocode_batch(rows)
    assert out == {'1': (36.6, -95.2), '2': None}


def test_batch_rejects_oversize():
    """A batch above the Census limit raises ValueError before any request."""
    rows = [{'id': str(i), 'street': 's', 'city': 'c', 'state': 'TX'} for i in range(census.BATCH_LIMIT + 1)]
    with pytest.raises(ValueError):
        census.geocode_batch(rows)
