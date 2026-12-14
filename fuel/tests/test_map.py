"""Tests for the map page, which serves the React app built by Vite."""

from pathlib import Path

from django.conf import settings
from django.test import Client

from fuel import views


def test_map_page_serves_built_app(tmp_path, monkeypatch):
    """When the UI is built, /map/ returns its index.html unchanged."""
    built = tmp_path / 'index.html'
    built.write_text('<div id="root"></div><script src="/static/fuel/app/assets/index.js"></script>', encoding='utf-8')
    monkeypatch.setattr(views, 'UI_INDEX', built)

    resp = Client().get('/map/')

    assert resp.status_code == 200
    assert resp['Content-Type'].startswith('text/html')
    assert b'<div id="root"></div>' in resp.content
    assert b'/static/fuel/app/assets/index.js' in resp.content


def test_map_page_explains_when_ui_is_not_built(tmp_path, monkeypatch):
    """Without a build, /map/ returns 503 with the command that builds it."""
    monkeypatch.setattr(views, 'UI_INDEX', tmp_path / 'missing.html')

    resp = Client().get('/map/')

    assert resp.status_code == 503
    assert b'npm run ui:build' in resp.content


def test_map_app_calls_the_route_api():
    """The React client sends trip requests to the route endpoint."""
    api_source = (Path(settings.BASE_DIR) / 'frontend' / 'src' / 'api.ts').read_text(encoding='utf-8')
    assert '/api/route/' in api_source
