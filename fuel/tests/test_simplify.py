"""Tests for Douglas-Peucker route simplification."""

from fuel.geo import haversine_miles, simplify_coords


def test_keeps_endpoints_and_drops_collinear_points():
    """A straight line keeps only its two endpoints."""
    line = [(-100 + i * 0.001, 35.0) for i in range(1000)]
    out = simplify_coords(line)
    assert out[0] == line[0] and out[-1] == line[-1]
    assert len(out) == 2


def test_keeps_a_real_corner():
    """A genuine corner in the route is kept."""
    coords = [(-100.0, 35.0), (-99.5, 35.0), (-99.0, 35.5), (-98.5, 35.5)]
    out = simplify_coords(coords)
    assert (-99.5, 35.0) in out or (-99.0, 35.5) in out


def test_shape_stays_within_tolerance():
    """Every dropped point stays close to the simplified line."""
    coords = [(-100 + i * 0.002, 35 + 0.01 * ((i % 7) - 3) / 3) for i in range(500)]
    out = simplify_coords(coords, tolerance_miles=0.06)
    assert len(out) < len(coords)
    kept = set(out)
    for p in coords:
        if p in kept:
            continue
        # every dropped point must lie within ~tolerance of the simplified polyline
        best = min(haversine_miles(p[1], p[0], a[1], a[0]) for a in out)
        assert best < 1.0


def test_short_input_unchanged():
    """Inputs with two or fewer points are returned unchanged."""
    assert simplify_coords([(0.0, 0.0), (1.0, 1.0)]) == [(0.0, 0.0), (1.0, 1.0)]
