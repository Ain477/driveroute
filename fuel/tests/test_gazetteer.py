"""Tests for the Census place gazetteer helpers: name normalisation, centroid lookup and the cached download."""

import io
import zipfile
from unittest import mock

import pytest

from fuel.services import gazetteer


@pytest.mark.parametrize(
    ('raw', 'key'),
    [
        ('Indianapolis city (balance)', 'indianapolis'),
        ('Nashville-Davidson metropolitan government (balance)', 'nashville'),
        ('Hartford town', 'hartford'),
        ('Saint Louis', 'stlouis'),
        ('St. Paul', 'stpaul'),
        ('  Fort Wayne  ', 'fortwayne'),
    ],
)
def test_normalise_city_matches_names_written_differently(raw, key):
    """Gazetteer and station spellings reduce to the same comparison key."""
    assert gazetteer.normalise_city(raw) == key


def _write_gazetteer(path, rows):
    """Write a tab-separated gazetteer file with the columns the loader reads."""
    header = 'USPS\tNAME\tALAND\tINTPTLAT\tINTPTLONG\n'
    body = ''.join(f'{usps}\t{name}\t{aland}\t{lat}\t{lng}\n' for usps, name, aland, lat, lng in rows)
    path.write_text(header + body, encoding='utf-8')
    return path


def test_load_centroids_keeps_the_larger_place_for_a_repeated_name(tmp_path):
    """When two places in a state share a normalised name, the one with the larger land area is kept."""
    path = _write_gazetteer(
        tmp_path / 'gaz.txt',
        [
            ('TX', 'Springfield city', 100, 30.0, -97.0),
            ('TX', 'Springfield town', 900, 31.0, -98.0),
            ('IL', 'Springfield city', 500, 39.8, -89.6),
        ],
    )
    centroids = gazetteer.load_centroids(path)
    assert centroids[('TX', 'springfield')] == (31.0, -98.0)
    assert centroids[('IL', 'springfield')] == (39.8, -89.6)


def test_ensure_downloaded_uses_the_cache_without_network(tmp_path):
    """An existing cached file is returned as-is, with no request made."""
    cached = tmp_path / 'gaz.txt'
    cached.write_text('x', encoding='utf-8')
    with mock.patch('fuel.services.gazetteer.requests.get') as get:
        assert gazetteer.ensure_downloaded(cached) == cached
    get.assert_not_called()


def test_ensure_downloaded_extracts_the_text_file_from_the_zip(tmp_path):
    """A missing cache is filled by downloading the zip and extracting the .txt inside it."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as zf:
        zf.writestr('2024_Gaz_place_national.txt', 'USPS\tNAME\n')
    response = mock.Mock(content=buffer.getvalue())
    target = tmp_path / 'nested' / 'gaz.txt'
    with mock.patch('fuel.services.gazetteer.requests.get', return_value=response):
        assert gazetteer.ensure_downloaded(target) == target
    assert target.read_text(encoding='utf-8') == 'USPS\tNAME\n'
