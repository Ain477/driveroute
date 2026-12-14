"""Tests for the OpenRouteService client with mocked HTTP."""

from unittest import mock

import pytest
import requests

from fuel.services import ors


def _resp(status=200, body=None):
    """Build a mock HTTP response with the given status and JSON body."""
    m = mock.Mock(status_code=status)
    m.json.return_value = body
    m.text = str(body)
    return m


OK_BODY = {
    'features': [
        {
            'geometry': {'type': 'LineString', 'coordinates': [[-96.8, 32.8], [-87.6, 41.9]]},
            'properties': {'summary': {'distance': 1450000.0, 'duration': 80000.0}},
        }
    ]
}


@pytest.fixture
def key(settings):
    """Set a test ORS API key for the test."""
    settings.ORS_API_KEY = 'test-key'


def test_happy_path_parses_geometry_and_summary(key):
    """A valid response yields coordinates, distance and duration, and sends the key."""
    with mock.patch('fuel.services.ors._session.post', return_value=_resp(200, OK_BODY)) as post:
        result = ors.get_route((32.8, -96.8), (41.9, -87.6))
    assert result.coords == [(-96.8, 32.8), (-87.6, 41.9)]
    assert result.distance_meters == 1450000.0
    assert result.duration_seconds == 80000.0
    _, kwargs = post.call_args
    assert kwargs['json'] == {'coordinates': [[-96.8, 32.8], [-87.6, 41.9]]}
    assert kwargs['headers']['Authorization'] == 'test-key'


def test_http_error_raises_routing_error(key):
    """A non-200 response raises RoutingError."""
    with mock.patch('fuel.services.ors._session.post', return_value=_resp(403, {})), pytest.raises(ors.RoutingError):
        ors.get_route((0, 0), (1, 1))


def test_connection_error_raises_routing_error(key):
    """A network failure raises RoutingError."""
    with (
        mock.patch('fuel.services.ors._session.post', side_effect=requests.ConnectionError('down')),
        pytest.raises(ors.RoutingError),
    ):
        ors.get_route((0, 0), (1, 1))


def test_missing_key_raises_without_calling_service(settings):
    """With no key configured, RoutingError is raised and no request is sent."""
    settings.ORS_API_KEY = ''
    with mock.patch('fuel.services.ors._session.post') as post, pytest.raises(ors.RoutingError):
        ors.get_route((0, 0), (1, 1))
    post.assert_not_called()


def test_no_road_near_a_point_raises_no_route_error_naming_the_start(key):
    """ORS 404 code 2010 for coordinate 0 means no road near the start: NoRouteError with point='start'."""
    body = {
        'error': {
            'code': 2010,
            'message': 'Could not find routable point within a radius of 350.0 meters of specified coordinate 0: -149.68 64.44.',
        }
    }
    with (
        mock.patch('fuel.services.ors._session.post', return_value=_resp(404, body)),
        pytest.raises(ors.NoRouteError) as exc,
    ):
        ors.get_route((64.44, -149.68), (31.33, -95.39))
    assert exc.value.point == 'start'


def test_no_road_near_finish_names_the_finish(key):
    """Coordinate 1 in the ORS message is the finish."""
    body = {
        'error': {
            'code': 2010,
            'message': 'Could not find routable point within a radius of 350.0 meters of specified coordinate 1: x y.',
        }
    }
    with (
        mock.patch('fuel.services.ors._session.post', return_value=_resp(404, body)),
        pytest.raises(ors.NoRouteError) as exc,
    ):
        ors.get_route((31.33, -95.39), (64.44, -149.68))
    assert exc.value.point == 'finish'


def test_other_404_is_still_a_plain_routing_error():
    """A 404 that is not a no-route code stays a generic RoutingError (service problem), not a NoRouteError."""
    with (
        mock.patch('fuel.services.ors._session.post', return_value=_resp(404, {'error': 'gone'})),
        pytest.raises(ors.RoutingError) as exc,
    ):
        ors.get_route((31.33, -95.39), (32.0, -96.0))
    assert not isinstance(exc.value, ors.NoRouteError)
