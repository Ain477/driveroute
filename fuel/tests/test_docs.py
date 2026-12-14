"""Tests for the index, API docs, OpenAPI spec and place search endpoints."""

from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client

pytestmark = pytest.mark.django_db


def test_openapi_describes_route_endpoint():
    """The OpenAPI spec describes the route endpoint and its start/finish parameters."""
    resp = Client().get('/api/openapi.json')
    assert resp.status_code == 200
    spec = resp.json()
    assert spec['openapi'].startswith('3.')
    assert '/api/route/' in spec['paths']
    params = {p['name'] for p in spec['paths']['/api/route/']['get']['parameters']}
    assert {'start', 'finish', 'tank_gallons', 'mpg'} <= params


def test_docs_page_loads_swagger_against_spec():
    """The docs page points Swagger UI at the spec."""
    resp = Client().get('/api/docs/')
    assert resp.status_code == 200
    assert b'/static/fuel/docs.js' in resp.content
    script = (Path(settings.BASE_DIR) / 'fuel' / 'static' / 'fuel' / 'docs.js').read_text(encoding='utf-8')
    assert '/api/openapi.json' in script


def test_places_endpoint_returns_suggestions(monkeypatch):
    """Place search returns suggestions in the expected shape."""
    from django.core.cache import cache

    from fuel.services import geocode

    cache.clear()
    body = [{'display_name': 'Hillsboro, Hill County, Texas, United States', 'lat': '32.0', 'lon': '-97.1'}]

    class R:
        """Minimal stand-in for a successful HTTP response."""

        def raise_for_status(self):
            """Do nothing, as if the response was successful."""

        def json(self):
            """Return the canned JSON body."""
            return body

    monkeypatch.setattr(geocode._session, 'get', lambda *a, **k: R())
    resp = Client().get('/api/places/', {'q': 'Hillsboro'})
    assert resp.status_code == 200
    assert resp.json()['results'] == [{'label': 'Hillsboro, Hill County, Texas', 'lat': 32.0, 'lng': -97.1}]


def test_places_endpoint_skips_short_queries(monkeypatch):
    """Queries shorter than the minimum length do not call Nominatim."""
    from fuel.services import geocode

    monkeypatch.setattr(geocode._session, 'get', lambda *a, **k: (_ for _ in ()).throw(AssertionError('called')))
    assert Client().get('/api/places/', {'q': 'Hi'}).json()['results'] == []


def test_index_links_to_map_and_docs():
    """The index page links to the map and the API docs."""
    resp = Client().get('/')
    assert resp.status_code == 200
    assert b'href="/map/"' in resp.content
    assert b'href="/api/docs/"' in resp.content
