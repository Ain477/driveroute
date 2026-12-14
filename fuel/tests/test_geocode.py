"""Tests for free-text place lookup (Nominatim) with mocked HTTP."""

from unittest import mock

from fuel.services import geocode


def _resp(body):
    """Build a mock HTTP response with the given JSON body."""
    m = mock.Mock()
    m.raise_for_status = mock.Mock()
    m.json.return_value = body
    return m


def test_resolve_location_returns_lat_lng():
    """A place name resolves to its first hit as (lat, lng)."""
    body = [{'lat': '32.0108506', 'lon': '-97.1303744'}]
    with mock.patch('fuel.services.geocode._session.get', return_value=_resp(body)):
        assert geocode.resolve_location('Hillsboro, TX') == (32.0108506, -97.1303744)


def test_resolve_location_no_hit_returns_none():
    """An unknown place returns None."""
    with mock.patch('fuel.services.geocode._session.get', return_value=_resp([])):
        assert geocode.resolve_location('Nowhere, ZZ') is None


def test_search_candidates_drop_zip_and_country_and_add_short_form():
    """A long autocomplete label is tried without ZIP/country first, then as first part plus last part."""
    text = 'New Orleans Lakefront Airport, Mill Street, Seabrook, New Orleans, Orleans Parish, Louisiana, 70126, United States'
    assert geocode._search_candidates(text) == [
        'New Orleans Lakefront Airport, Mill Street, Seabrook, New Orleans, Orleans Parish, Louisiana',
        'New Orleans Lakefront Airport, Louisiana',
    ]


def test_search_candidates_short_input_is_tried_once():
    """A simple 'City, ST' input has no shorter form to fall back to."""
    assert geocode._search_candidates('Dallas, TX') == ['Dallas, TX']


def test_resolve_falls_back_to_shorter_form_when_full_label_has_no_match(monkeypatch):
    """If the full label finds nothing, the shorter form is tried and its match is returned and cached."""
    from django.core.cache import cache

    cache.clear()
    calls = []

    def fake_lookup(text):
        calls.append(text)
        return (30.04, -90.03) if text == 'New Orleans Lakefront Airport, Louisiana' else None

    monkeypatch.setattr(geocode, '_lookup_place', fake_lookup)
    label = 'New Orleans Lakefront Airport, Mill Street, Seabrook, New Orleans, Orleans Parish, Louisiana, 70126, United States'
    assert geocode.resolve_location(label) == (30.04, -90.03)
    assert len(calls) == 2
    assert geocode.resolve_location(label) == (30.04, -90.03)  # second call is served from the cache
    assert len(calls) == 2


def test_without_country_removes_trailing_united_states_only():
    """Suggestions drop ', United States' (or ', USA') but keep everything else, including place names with 'States'."""
    assert geocode._without_country('Chicago, Cook County, Illinois, United States') == 'Chicago, Cook County, Illinois'
    assert geocode._without_country('Dallas, Texas, USA') == 'Dallas, Texas'
    assert geocode._without_country('United States Steel Plaza, Gary') == 'United States Steel Plaza, Gary'
