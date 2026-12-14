"""API tests for /api/route/ with ORS and stations mocked."""

from decimal import Decimal
from unittest import mock

import pytest
from django.test import Client

from fuel.geo import haversine_miles
from fuel.models import Station
from fuel.services import ors
from fuel.services.stations import load_index

pytestmark = pytest.mark.django_db

# Synthetic east-west route along latitude 35 (inside the US bounds).
LAT = 35.0
WEST_LNG = -100.0


def _route_result(east_lng):
    """Build a synthetic east-west route result along latitude 35."""
    coords = [(WEST_LNG, LAT), ((WEST_LNG + east_lng) / 2, LAT), (east_lng, LAT)]
    total = haversine_miles(LAT, WEST_LNG, LAT, east_lng)
    return ors.RouteResult(coords=coords, distance_meters=total * 1609.344, duration_seconds=total * 60)


def _station(opis_id, lng, price, name):
    """Create a geocoded station on the synthetic route and refresh the planner index."""
    station = Station.objects.create(
        opis_id=opis_id,
        name=name,
        address='I-1',
        city='X',
        state='TX',
        price=Decimal(str(price)),
        lat=LAT,
        lng=lng,
        geocoded=True,
        geocode_source='census_city',
    )
    load_index(refresh=True)  # the planner reads a per-process cache
    return station


@pytest.fixture(autouse=True)
def _reset_index(settings):
    """Set a test ORS key and reset the station index around each test."""
    settings.ORS_API_KEY = 'test-key'
    load_index(refresh=True)
    yield
    load_index(refresh=True)


@pytest.fixture
def client():
    """Django test client."""
    return Client()


def _get(client, start, finish):
    """GET /api/route/ with the given start and finish."""
    return client.get('/api/route/', {'start': start, 'finish': finish})


def test_start_equals_finish_returns_zero_trip(client):
    """Identical start and finish return a zero-distance, zero-cost trip."""
    resp = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG}')
    assert resp.status_code == 200
    body = resp.json()
    assert body['fuel_stops'] == []
    assert body['total_fuel_cost'] == 0
    assert body['total_distance_miles'] == 0


def test_location_outside_usa_is_400(client):
    """A location outside the US returns 400."""
    resp = _get(client, '51.5,-0.12', f'{LAT},{WEST_LNG}')
    assert resp.status_code == 400
    assert 'outside the USA' in resp.json()['error']


def test_missing_finish_is_400(client):
    """A missing finish returns 400."""
    resp = _get(client, f'{LAT},{WEST_LNG}', '')
    assert resp.status_code == 400


def test_gap_longer_than_range_is_422_with_uncovered_miles(client):
    """A stretch longer than the range returns 422 with the uncovered miles."""
    _station(1, WEST_LNG + 2, 3.0, 'ONLY EARLY STOP')
    with mock.patch('fuel.services.route_planner.ors.get_route', return_value=_route_result(WEST_LNG + 30)):
        resp = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 30}')
    assert resp.status_code == 422
    body = resp.json()
    assert body['uncovered_miles'] > 500


def test_place_lookup_network_failure_is_502_not_500(client):
    """A network failure while geocoding a place name returns 502 with JSON, not a bare 500."""
    import requests

    with mock.patch('fuel.services.geocode.resolve_location', side_effect=requests.ConnectionError('no dns')):
        resp = client.get('/api/route/', {'start': 'Dallas, TX', 'finish': 'Chicago, IL'})
    assert resp.status_code == 502
    assert resp.json()['error'] == 'routing service unavailable'
    assert "couldn't look up" in resp.json()['message']


def test_routing_failure_is_502_with_json_body(client):
    """A routing failure returns 502 with a JSON error."""
    with mock.patch('fuel.services.route_planner.ors.get_route', side_effect=ors.RoutingError('HTTP 403')):
        resp = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 12}')
    assert resp.status_code == 502
    assert resp.json()['error'] == 'routing service unavailable'


def test_happy_path_totals_are_consistent(client):
    """Totals match the stops, and gallons match the distance beyond the starting tank."""
    _station(10, WEST_LNG + 3, 4.0, 'EXPENSIVE FIRST')
    _station(11, WEST_LNG + 10, 3.0, 'CHEAP LATER')
    with mock.patch('fuel.services.route_planner.ors.get_route', return_value=_route_result(WEST_LNG + 12)):
        resp = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 12}')
    assert resp.status_code == 200
    body = resp.json()
    stops = body['fuel_stops']
    assert stops, 'expected at least one fuel stop'
    assert body['total_fuel_cost'] == pytest.approx(round(sum(s['cost'] for s in stops), 2), abs=0.01)
    assert body['total_gallons'] == pytest.approx(sum(s['gallons'] for s in stops), abs=0.01)
    # Start full (500 mi). Everything beyond the starting tank must be bought, including detour miles.
    detours = sum(s['detour_miles'] for s in stops)
    assert body['total_gallons'] == pytest.approx((body['total_distance_miles'] + detours - 500) / 10, abs=0.1)
    assert body['mpg'] == 10 and body['range_miles'] == 500
    assert body['route']['type'] == 'LineString'
    assert len(body['route']['coordinates']) >= 2


def test_legs_cover_start_to_finish_and_match_stops(client):
    """Legs run from start to finish and their miles add up to the route."""
    _station(20, WEST_LNG + 3, 4.0, 'FIRST FUEL')
    _station(21, WEST_LNG + 10, 3.0, 'SECOND FUEL')
    with mock.patch('fuel.services.route_planner.ors.get_route', return_value=_route_result(WEST_LNG + 12)):
        body = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 12}').json()
    legs = body['legs']
    stops = body['fuel_stops']
    assert legs[0]['from'] == 'start' and legs[0]['to'] == stops[0]['name']
    assert legs[-1]['to'] == 'finish'
    assert len(legs) == len(stops) + 1
    assert sum(leg['route_miles'] for leg in legs) == pytest.approx(body['total_distance_miles'], abs=0.2)
    assert legs[0]['route_miles'] == pytest.approx(stops[0]['mile_marker'], abs=0.2)
    assert body['tank_gallons'] == 50 and body['range_miles'] == 500


def test_all_stations_flagged_and_cheaper_ahead_reported(client):
    """Every station is listed, chosen stops are flagged, and cheaper-ahead data is valid."""
    _station(30, WEST_LNG + 3, 4.0, 'PRICEY STOP')
    _station(31, WEST_LNG + 8, 2.5, 'CHEAP AHEAD')
    _station(32, WEST_LNG + 5, 3.5, 'MIDDLE')
    with mock.patch('fuel.services.route_planner.ors.get_route', return_value=_route_result(WEST_LNG + 12)):
        body = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 12}').json()
    names = {s['name'] for s in body['all_stations']}
    assert {'PRICEY STOP', 'CHEAP AHEAD', 'MIDDLE'} <= names
    chosen = {s['name'] for s in body['all_stations'] if s['chosen']}
    assert chosen == {s['name'] for s in body['fuel_stops']}
    for stop in body['fuel_stops']:
        if stop['cheaper_ahead']:
            assert stop['cheaper_ahead']['price_per_gallon'] < stop['price_per_gallon']
            assert stop['cheaper_ahead']['miles_ahead'] > 0


def test_short_trip_without_stops_reports_estimated_fuel_cost(client):
    """A trip the full tank covers has no stops, and fuel_estimate prices the fuel burned at the cheapest nearby station."""
    _station(9001, WEST_LNG + 2, 3.00, 'Cheap Stop')
    _station(9002, WEST_LNG + 3, 3.50, 'Dear Stop')
    with mock.patch('fuel.services.route_planner.ors.get_route', return_value=_route_result(WEST_LNG + 5)):
        resp = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 5}')
    body = resp.json()
    assert body['fuel_stops'] == []
    assert body['total_fuel_cost'] == 0
    est = body['fuel_estimate']
    assert est['assumes_full_tank_at_start'] is True
    assert est['tank_gallons'] == 50
    assert est['gallons_used'] == round(body['total_distance_miles'] / 10, 2)
    assert est['cheapest_price_per_gallon'] == 3.0
    assert est['estimated_cost'] == round(est['gallons_used'] * 3.0, 2)


def test_short_trip_without_nearby_stations_has_no_estimated_cost(client):
    """With no station near the route, the estimate still gives gallons but no price."""
    with mock.patch('fuel.services.route_planner.ors.get_route', return_value=_route_result(WEST_LNG + 5)):
        resp = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 5}')
    est = resp.json()['fuel_estimate']
    assert est['gallons_used'] > 0
    assert est['cheapest_price_per_gallon'] is None
    assert est['estimated_cost'] is None


def test_same_place_trip_has_zero_fuel_estimate(client):
    """A trip from a place to itself burns no fuel, so the estimate is zero with no price."""
    body = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG}').json()
    assert body['fuel_estimate']['gallons_used'] == 0
    assert body['fuel_estimate']['estimated_cost'] is None


def test_custom_tank_and_mpg_change_the_plan_and_are_reported(client):
    """tank_gallons and mpg override the defaults: the response reports them and the range is tank times MPG."""
    with mock.patch('fuel.services.route_planner.ors.get_route', return_value=_route_result(WEST_LNG + 1)):
        resp = client.get(
            '/api/route/',
            {'start': f'{LAT},{WEST_LNG}', 'finish': f'{LAT},{WEST_LNG + 1}', 'tank_gallons': '30', 'mpg': '8'},
        )
    body = resp.json()
    assert resp.status_code == 200
    assert body['tank_gallons'] == 30
    assert body['mpg'] == 8
    assert body['range_miles'] == 240
    assert body['fuel_estimate']['gallons_used'] == pytest.approx(body['total_distance_miles'] / 8, abs=0.01)


@pytest.mark.parametrize(
    'params',
    [
        {'tank_gallons': '0'},
        {'tank_gallons': '501'},
        {'mpg': '0'},
        {'mpg': '101'},
        {'mpg': 'abc'},
    ],
)
def test_truck_values_out_of_range_are_400(client, params):
    """Tank size and MPG outside their limits, or not numbers, return 400 with a readable message."""
    resp = client.get('/api/route/', {'start': f'{LAT},{WEST_LNG}', 'finish': f'{LAT},{WEST_LNG + 5}', **params})
    assert resp.status_code == 400
    assert resp.json()['message']


def test_no_road_between_locations_is_422_with_readable_message(client):
    """When ORS finds no road, the API returns 422 with a message that names the start, not a generic outage."""
    from fuel.services.ors import NoRouteError

    with mock.patch('fuel.services.route_planner.ors.get_route', side_effect=NoRouteError('no road', point='start')):
        resp = _get(client, f'{LAT},{WEST_LNG}', f'{LAT},{WEST_LNG + 5}')
    assert resp.status_code == 422
    body = resp.json()
    assert body['error'] == 'no driving route'
    assert 'the start' in body['message'] and 'Alaska' in body['message']
