"""Tests for distance and route projection helpers."""

import pytest

from fuel.geo import RouteIndex, haversine_miles


def test_haversine_nyc_to_la_is_about_2445_miles():
    """Great-circle distance between New York and Los Angeles is about 2445 miles."""
    d = haversine_miles(40.7128, -74.0060, 34.0522, -118.2437)
    assert d == pytest.approx(2445, abs=20)


def test_route_total_miles_matches_segment_sum():
    """Route length equals the sum of its segment lengths."""
    coords = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]  # lng, lat along equator
    idx = RouteIndex(coords)
    expected = haversine_miles(0, 0, 0, 1) + haversine_miles(0, 1, 0, 2)
    assert idx.total_miles == pytest.approx(expected, rel=1e-6)


def test_project_returns_mile_marker_near_station():
    """A point on the route projects to its mile marker with near-zero offset."""
    coords = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]
    idx = RouteIndex(coords)
    result = idx.project(0.0, 1.0, radius_miles=10)  # sits exactly on the route at lat 1
    mile, offset = result
    assert mile == pytest.approx(haversine_miles(0, 0, 0, 1), abs=1.0)
    assert offset < 0.5


def test_project_returns_none_beyond_radius():
    """A point farther than the radius from the route does not project."""
    idx = RouteIndex([(0.0, 0.0), (1.0, 0.0)])
    assert idx.project(5.0, 5.0, radius_miles=10) is None
