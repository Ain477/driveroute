"""OpenRouteService directions client: one call returns geometry and distance."""

import re
from dataclasses import dataclass

import requests
from django.conf import settings

TIMEOUT_SECONDS = 15

# One shared session keeps the TLS connection to ORS open between requests. Opening a
# new connection costs about 1 s on this route; a reused one answers in about 0.25 s.
_session = requests.Session()


class RoutingError(Exception):
    """Raised when the routing provider cannot produce a usable route.

    Covers a missing API key, a network failure, a non-200 response, and a
    response payload that does not have the expected shape.
    """


class NoRouteError(RoutingError):
    """Raised when ORS answers, but no driving route exists between the points.

    Typically one point has no road within the search radius (for example, a
    location in Alaska or Hawaii, which are not connected by road to the lower 48).
    The ``point`` attribute is ``"start"`` or ``"finish"`` when ORS says which one.
    """

    def __init__(self, message, point=None):
        """Store the explanation and which location ORS could not route from.

        Args:
            message: Technical explanation (kept for ``detail``).
            point: ``"start"``, ``"finish"``, or None if ORS did not say which.
        """
        super().__init__(message)
        self.point = point


@dataclass(frozen=True)
class RouteResult:
    """A driving route returned by OpenRouteService.

    Attributes:
        coords: Route geometry as ``[(lng, lat), ...]`` in GeoJSON order, from start to finish.
        distance_meters: Total driving distance, in metres.
        duration_seconds: Estimated driving time, in seconds.
    """

    coords: list  # [(lng, lat), ...]
    distance_meters: float
    duration_seconds: float


def _error_object(resp):
    """Return the ``error`` object of an ORS JSON error body, or None if the body has another shape."""
    try:
        data = resp.json()
    except ValueError:
        return None
    error = data.get('error') if isinstance(data, dict) else None
    return error if isinstance(error, dict) else None


def _is_no_route(resp):
    """True when an ORS error body reports that no routable point or route exists.

    Args:
        resp: The ``requests`` response with a 404 status.

    Returns:
        bool: True for ORS error codes 2010 (no routable point near a coordinate) and 2099 (no route).
    """
    error = _error_object(resp)
    return error is not None and error.get('code') in (2010, 2099)


def _point_from_error(resp):
    """Which location ORS could not route from: ``"start"``, ``"finish"`` or None.

    ORS names the coordinate index in its message ("... of specified coordinate 0: ...").
    Index 0 is the start and index 1 is the finish.
    """
    error = _error_object(resp)
    message = error.get('message', '') if error is not None else ''
    match = re.search(r'coordinate (\d+)', message)
    if not match:
        return None
    return 'start' if match.group(1) == '0' else 'finish'


def get_route(start, finish):
    """Get the driving route between two points from OpenRouteService.

    Makes one POST to the ORS driving-car directions endpoint. ORS expects
    ``[lng, lat]`` pairs, so the coordinates are flipped on the way out, and
    the returned geometry is flipped back to ``(lng, lat)`` (GeoJSON order).

    Args:
        start: Start point as ``(lat, lng)``.
        finish: Finish point as ``(lat, lng)``.

    Returns:
        RouteResult: Route geometry, distance and duration.

    Raises:
        RoutingError: If ``ORS_API_KEY`` is not set, the service is unreachable
            or times out (15 s), returns a non-200 status, or returns a payload
            missing the expected fields.
    """
    if not settings.ORS_API_KEY:
        raise RoutingError('ORS_API_KEY is not configured')
    url = f'{settings.ORS_BASE_URL}/v2/directions/driving-car/geojson'
    body = {'coordinates': [[start[1], start[0]], [finish[1], finish[0]]]}
    try:
        resp = _session.post(
            url,
            json=body,
            headers={'Authorization': settings.ORS_API_KEY, 'Content-Type': 'application/json'},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise RoutingError(f'routing service unreachable: {exc}') from exc
    if resp.status_code == 404 and _is_no_route(resp):
        point = _point_from_error(resp)
        raise NoRouteError(f'routing service found no road: {resp.text[:200]}', point=point)
    if resp.status_code != 200:
        raise RoutingError(f'routing service returned HTTP {resp.status_code}: {resp.text[:200]}')
    try:
        feature = resp.json()['features'][0]
        summary = feature['properties']['summary']
        coords = [(float(lng), float(lat)) for lng, lat in feature['geometry']['coordinates']]
        return RouteResult(
            coords=coords,
            distance_meters=float(summary['distance']),
            duration_seconds=float(summary['duration']),
        )
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RoutingError('routing service returned an unexpected payload') from exc
