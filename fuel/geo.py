"""Distance helpers and route projection for station candidates."""

import itertools
import math
from collections import defaultdict

EARTH_RADIUS_MILES = 3958.8
MILES_PER_DEGREE_LAT = 69.0
DENSIFY_MILES = 1.0
GRID_CELL_DEG = 0.25


def haversine_miles(lat1, lng1, lat2, lng2):
    """Great-circle distance between two points on Earth, in miles.

    Args:
        lat1: Latitude of the first point, in decimal degrees.
        lng1: Longitude of the first point, in decimal degrees.
        lat2: Latitude of the second point, in decimal degrees.
        lng2: Longitude of the second point, in decimal degrees.

    Returns:
        float: Distance along the surface of a sphere with radius
        EARTH_RADIUS_MILES. Accurate to a fraction of a percent, which is
        plenty for station-to-route offsets.
    """
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def _cell(lat, lng):
    """Map a coordinate to its integer grid cell, used as a bucket key.

    Each cell is GRID_CELL_DEG degrees on a side. Points that share a cell
    are close together, so a lookup only needs to scan nearby cells.

    Args:
        lat: Latitude in decimal degrees.
        lng: Longitude in decimal degrees.

    Returns:
        tuple[int, int]: (row, column) indices of the cell containing the point.
    """
    return math.floor(lat / GRID_CELL_DEG), math.floor(lng / GRID_CELL_DEG)


class RouteIndex:
    """Route polyline with cumulative mileage and a grid index for station lookup.

    On construction the route is densified to roughly DENSIFY_MILES spacing
    and every point is recorded with its cumulative mile marker. A spatial
    grid over those points then makes "which part of the route is closest to
    this station?" a quick lookup instead of a full scan.

    Attributes:
        points (list[tuple[float, float]]): Densified route as (lat, lng) pairs.
        miles (list[float]): Cumulative distance from the start to each entry
            in ``points``. Same length as ``points``.
        total_miles (float): Total route length in miles (the last mile marker).
        grid (defaultdict[tuple[int, int], list[int]]): Maps a grid cell to the
            indices of the ``points`` that fall inside it.
    """

    def __init__(self, coords):
        """Build the densified, mile-indexed route and its grid.

        Args:
            coords: Route vertices as ``[(lng, lat), ...]``, the order GeoJSON
                uses. Consecutive vertices are treated as straight segments.

        Side effects:
            Sets ``points``, ``miles``, ``total_miles`` and ``grid``.
        """
        points, miles = [], [0.0]
        raw = [(lat, lng) for lng, lat in coords]  # flip to (lat, lng) for internal use
        for (lat1, lng1), (lat2, lng2) in itertools.pairwise(raw):
            seg = haversine_miles(lat1, lng1, lat2, lng2)
            steps = max(1, math.ceil(seg / DENSIFY_MILES))
            for s in range(1, steps + 1):
                t = s / steps
                points.append((lat1 + (lat2 - lat1) * t, lng1 + (lng2 - lng1) * t))
                miles.append(miles[-1] + seg / steps)
        if not points:
            # Fewer than two vertices: keep just the first point (if any).
            points, miles = raw[:1], [0.0]
        self.points = points
        self.miles = miles
        self.total_miles = miles[-1]
        self.grid = defaultdict(list)
        for idx, (lat, lng) in enumerate(points):
            self.grid[_cell(lat, lng)].append(idx)

    def project(self, lat, lng, radius_miles):
        """Find where a station sits along the route.

        Looks for the densified route point closest to the given location,
        but only among points within ``radius_miles``. Stations further than
        that are too far off-route to be worth a detour, so they are ignored.

        Args:
            lat: Station latitude in decimal degrees.
            lng: Station longitude in decimal degrees.
            radius_miles: Maximum straight-line distance from the station to
                the route for it to count as a candidate.

        Returns:
            tuple[float, float] | None: ``(mile_marker, offset_miles)`` where
            ``mile_marker`` is the route mile closest to the station and
            ``offset_miles`` is how far the station is from that point.
            Returns None if no route point lies within the radius.
        """
        # Pad the search box by one cell so points near the edge of the box are not missed.
        dlat = radius_miles / MILES_PER_DEGREE_LAT + GRID_CELL_DEG
        # Longitude degrees shrink with latitude, so widen the lng span.
        # Clamp cos(lat) to >= 0.2 to cap the span near the poles.
        coslat = max(math.cos(math.radians(lat)), 0.2)
        dlng = radius_miles / (MILES_PER_DEGREE_LAT * coslat) + GRID_CELL_DEG
        r0, c0 = _cell(lat - dlat, lng - dlng)
        r1, c1 = _cell(lat + dlat, lng + dlng)
        best_idx, best_d = None, None
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                for idx in self.grid.get((r, c), ()):
                    plat, plng = self.points[idx]
                    d = haversine_miles(lat, lng, plat, plng)
                    if d <= radius_miles and (best_d is None or d < best_d):
                        best_idx, best_d = idx, d
        if best_idx is None:
            return None
        return self.miles[best_idx], best_d


def simplify_coords(coords, tolerance_miles=0.06):
    """Thin a route polyline for display using the Douglas-Peucker algorithm.

    Repeatedly keeps the vertex furthest from the current straight line
    until every dropped vertex is within ``tolerance_miles`` of the kept
    line. This cuts the response size without visibly changing the route.

    Args:
        coords: Route vertices as ``[(lng, lat), ...]``.
        tolerance_miles: Largest allowed perpendicular deviation, in miles,
            between a dropped vertex and the simplified line. Default 0.06
            (about 300 feet).

    Returns:
        list[tuple[float, float]]: The kept subset of ``coords``, in the same
        order and in the same ``(lng, lat)`` form. The first and last points
        are always kept. Inputs with two or fewer points are returned as-is.
    """
    if len(coords) <= 2:
        return list(coords)
    # Project to a flat x/y plane in miles. Accurate enough for a route-sized area.
    lat0 = math.radians(coords[0][1])
    xy = [((lng) * MILES_PER_DEGREE_LAT * math.cos(lat0), lat * MILES_PER_DEGREE_LAT) for lng, lat in coords]

    def perp(p, a, b):
        """Distance from point ``p`` to segment ``a``-``b`` in the flat x/y plane.

        Clamps the projection to the segment, so a point beyond an endpoint
        is measured to that endpoint. Returns the Euclidean distance.
        """
        (x, y), (x1, y1), (x2, y2) = p, a, b
        dx, dy = x2 - x1, y2 - y1
        if dx == 0 and dy == 0:
            return math.hypot(x - x1, y - y1)
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
        return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))

    keep = [False] * len(coords)
    keep[0] = keep[-1] = True
    # Explicit stack of (lo, hi) index ranges instead of recursion, so long routes cannot hit the recursion limit.
    stack = [(0, len(coords) - 1)]
    while stack:
        lo, hi = stack.pop()
        best_i, best_d = None, -1.0
        for i in range(lo + 1, hi):
            d = perp(xy[i], xy[lo], xy[hi])
            if d > best_d:
                best_i, best_d = i, d
        if best_i is not None and best_d > tolerance_miles:
            keep[best_i] = True
            stack.append((lo, best_i))
            stack.append((best_i, hi))
    return [c for c, k in zip(coords, keep, strict=True) if k]
