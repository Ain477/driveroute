"""Orchestrates a trip: locations -> route -> candidate stations -> fuel plan."""

import re

from django.conf import settings

from fuel import optimizer
from fuel.geo import RouteIndex, haversine_miles, simplify_coords
from fuel.services import geocode, ors
from fuel.services.stations import load_index

LATLNG_RE = re.compile(r'^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$')
# Contiguous US, Alaska and Hawaii, as a coarse bounding box.
US_BOUNDS = {'lat': (17.5, 72.0), 'lng': (-170.0, -64.0)}


class LocationError(Exception):
    """Raised when a start or finish location is missing, unknown, or outside the USA.

    The message is safe to show to the API caller.
    """


def parse_location(text):
    """Turn a user-typed location into coordinates, accepting two formats.

    Accepts either an explicit ``lat,lng`` pair (e.g. ``"32.78,-96.80"``),
    which is used as-is, or a place name (e.g. ``"Dallas, TX"``), which is
    looked up with Nominatim. Either way the result must fall inside a
    coarse US bounding box (contiguous states, Alaska and Hawaii).

    Args:
        text: The raw location string from the request. Surrounding whitespace is ignored.

    Returns:
        tuple[float, float]: ``(lat, lng)`` in decimal degrees.

    Raises:
        LocationError: If ``text`` is empty or blank, if a place name cannot
            be resolved, or if the resulting point is outside the US box.
        requests.RequestException: If the place-name lookup fails on the network.
    """
    if not text or not text.strip():
        raise LocationError('location is required')
    m = LATLNG_RE.match(text)
    if m:
        lat, lng = float(m.group(1)), float(m.group(2))
    else:
        found = geocode.resolve_location(text.strip())
        if found is None:
            raise LocationError(f'could not find location: {text!r}')
        lat, lng = found
    if not (US_BOUNDS['lat'][0] <= lat <= US_BOUNDS['lat'][1] and US_BOUNDS['lng'][0] <= lng <= US_BOUNDS['lng'][1]):
        raise LocationError(f'location is outside the USA: {text!r}')
    return lat, lng


TANK_GALLONS_LIMITS = (1, 500)
MPG_LIMITS = (1, 100)


class TruckError(ValueError):
    """The tank size or fuel economy is missing, not a number, or outside its allowed range."""


def truck_settings(tank_gallons=None, mpg=None):
    """Return the tank size and MPG to plan with, using the configured defaults for anything omitted.

    Args:
        tank_gallons: Usable tank size in gallons, or None for ``FUEL_TANK_GALLONS``.
        mpg: Fuel economy in miles per gallon, or None for ``FUEL_MPG``.

    Returns:
        tuple[float, float]: ``(tank_gallons, mpg)``.

    Raises:
        TruckError: If a value is not a number or is outside its limits
            (tank 1-500 gallons, MPG 1-100).
    """
    tank = settings.FUEL_TANK_GALLONS if tank_gallons is None else tank_gallons
    economy = settings.FUEL_MPG if mpg is None else mpg
    for name, value, (low, high) in (('tank_gallons', tank, TANK_GALLONS_LIMITS), ('mpg', economy, MPG_LIMITS)):
        if not isinstance(value, (int, float)) or not low <= value <= high:
            raise TruckError(f'{name} must be a number from {low} to {high}')
    return float(tank), float(economy)


def plan_trip(start_text, finish_text, tank_gallons=None, mpg=None):
    """Plan a full trip: route, candidate stations, cheapest fuel stops.

    The truck's tank size and fuel economy can be overridden per request. The
    range is tank size times MPG, and the fuel cost uses the same MPG.

    Steps:
        1. Resolve both locations (``parse_location``).
        2. If the two points are effectively the same (under 0.01 mile apart),
           return an empty trip with no external calls.
        3. Fetch the driving route from OpenRouteService.
        4. Keep stations within ``ROUTE_CANDIDATE_RADIUS_MILES`` of the route,
           recording each one's mile marker and off-route detour (out and back,
           so twice the offset).
        5. Choose the cheapest set of stops that keeps the truck fuelled
           (``optimizer.plan_fuel_stops``).
        6. Shape the result for the API (``_response``).

    Args:
        start_text: Start location, as accepted by ``parse_location``.
        finish_text: Finish location, as accepted by ``parse_location``.

    Returns:
        dict: JSON-ready trip plan. See ``_response`` for the keys.

    Raises:
        LocationError: If either location is invalid (see ``parse_location``).
        ors.RoutingError: If the route cannot be fetched.
        optimizer.UnreachableRoute: If no stop plan can cover the route.
    """
    start = parse_location(start_text)
    finish = parse_location(finish_text)
    tank, economy = truck_settings(tank_gallons, mpg)
    if haversine_miles(*start, *finish) < 0.01:
        return _empty_trip(start, finish, tank, economy)

    route = ors.get_route(start, finish)
    index = RouteIndex(route.coords)
    radius = settings.ROUTE_CANDIDATE_RADIUS_MILES

    candidates = []
    for s in load_index():
        hit = index.project(s['lat'], s['lng'], radius)
        if hit is None:
            continue
        candidates.append(
            optimizer.Candidate(
                name=s['name'],
                address=s['address'],
                city=s['city'],
                state=s['state'],
                lat=s['lat'],
                lng=s['lng'],
                price=float(s['price']),
                mile=hit[0],
                detour_miles=2 * hit[1],  # out and back from the route point
            )
        )

    plan = optimizer.plan_fuel_stops(
        candidates,
        index.total_miles,
        tank * economy,
        economy,
    )
    return _response(route, index, plan, candidates, tank, economy)


def _empty_trip(start, finish, tank, economy):
    """Build the response for a trip whose start and finish are the same place.

    No route, stations or fuel are needed, so this skips every external call.
    The response keeps the same shape as a normal trip so clients need no special case.

    Args:
        start: Start point as ``(lat, lng)``.
        finish: Finish point as ``(lat, lng)``.

    Returns:
        dict: Trip payload with zero distance, no stops and no legs. The
        ``route`` is a straight two-point line.
    """
    return {
        'route': {
            'type': 'LineString',
            'coordinates': [[start[1], start[0]], [finish[1], finish[0]]],
            'distance_miles': 0.0,
            'duration_minutes': 0.0,
        },
        'fuel_stops': [],
        'all_stations': [],
        'legs': [],
        'total_gallons': 0.0,
        'total_fuel_cost': 0.0,
        'total_distance_miles': 0.0,
        'fuel_estimate': _fuel_estimate(0.0, [], tank, economy),
        'mpg': economy,
        'tank_gallons': tank,
        'range_miles': tank * economy,
    }


def _fuel_estimate(distance_miles, candidates, tank, economy):
    """Estimate the fuel the trip burns and what it would cost at the cheapest station on the route.

    The API assumes the truck starts with a full tank. A short trip needs no stop, so
    the purchase total is zero; this estimate gives a meaningful figure instead: the
    gallons burned, priced at the cheapest station near the route.

    Args:
        distance_miles: Route length in miles.
        candidates: Stations near the route (``optimizer.Candidate``), or an empty list.

    Returns:
        dict: ``assumes_full_tank_at_start``, ``tank_gallons``, ``gallons_used``,
        ``cheapest_price_per_gallon`` and ``estimated_cost``. The last two are None
        when no station is near the route to price the fuel.
    """
    gallons_used = distance_miles / economy
    cheapest = min((c.price for c in candidates), default=None)
    return {
        'assumes_full_tank_at_start': True,
        'tank_gallons': tank,
        'gallons_used': round(gallons_used, 2),
        'cheapest_price_per_gallon': round(cheapest, 4) if cheapest is not None else None,
        'estimated_cost': round(gallons_used * cheapest, 2) if cheapest is not None else None,
    }


def _cheaper_ahead(stop_c, candidates):
    """Find the nearest cheaper station further along the route, as a tip for the user.

    Helps the caller see that a better price is coming up soon, even when the
    optimizer did not stop there.

    Args:
        stop_c: The station being described (a ``Candidate``).
        candidates: All candidate stations for the trip.

    Returns:
        dict | None: ``None`` if no cheaper station lies ahead. Otherwise
        ``name``, ``city``, ``state``, ``price_per_gallon`` (rounded to 4 dp)
        and ``miles_ahead`` (rounded to 0.1 mi from ``stop_c``).
    """
    ahead = [c for c in candidates if c.mile > stop_c.mile and c.price < stop_c.price]
    if not ahead:
        return None
    best = min(ahead, key=lambda c: c.mile)
    return {
        'name': best.name,
        'city': best.city,
        'state': best.state,
        'price_per_gallon': round(best.price, 4),
        'miles_ahead': round(best.mile - stop_c.mile, 1),
    }


def _response(route, index, plan, candidates, tank, economy):
    """Shape the route, plan and candidates into the JSON body the API returns.

    Converts internal objects into plain dicts and rounds the numbers for
    display: miles to 0.1, money to cents, gallons to 0.001 and prices to 4 dp.
    The route geometry is simplified (Douglas-Peucker) so the payload stays small.

    Args:
        route: ``ors.RouteResult`` with the full route geometry and duration.
        index: ``RouteIndex`` for the same route; supplies the total mileage.
        plan: ``optimizer.Plan`` of the chosen fuel stops.
        candidates: Every candidate station (``optimizer.Candidate``). Used
            for ``all_stations`` and for the ``cheaper_ahead`` hints.

    Returns:
        dict: With these keys:
            - ``route``: GeoJSON-style ``LineString`` (``coordinates`` in
              ``[lng, lat]``), plus ``distance_miles`` and ``duration_minutes``.
            - ``fuel_stops``: Chosen stops in route order, each with location,
              ``mile_marker``, ``miles_from_previous_stop``, ``detour_miles``,
              ``price_per_gallon``, ``gallons``, ``cost`` and ``cheaper_ahead``.
            - ``all_stations``: Every candidate sorted by mile, flagged
              ``chosen`` if it is in the plan.
            - ``legs``: Driving segments from start to finish, one per stop plus the last.
            - ``total_gallons``, ``total_fuel_cost``, ``total_distance_miles``.
            - ``mpg``, ``tank_gallons``, ``range_miles``: the vehicle settings used.
    """
    chosen_keys = {(s.candidate.name, s.candidate.mile) for s in plan.stops}
    all_stations = [
        {
            'name': c.name,
            'address': c.address,
            'city': c.city,
            'state': c.state,
            'lat': c.lat,
            'lng': c.lng,
            'mile_marker': round(c.mile, 1),
            'price_per_gallon': round(c.price, 4),
            'detour_miles': round(c.detour_miles, 1),
            'chosen': (c.name, c.mile) in chosen_keys,
            'cheaper_ahead': _cheaper_ahead(c, candidates),
        }
        for c in sorted(candidates, key=lambda c: c.mile)
    ]
    distance = index.total_miles
    stops = []
    legs = []
    prev_name, prev_mile = 'start', 0.0
    for stop in plan.stops:
        c = stop.candidate
        stops.append(
            {
                'name': c.name,
                'address': c.address,
                'city': c.city,
                'state': c.state,
                'lat': c.lat,
                'lng': c.lng,
                'mile_marker': round(c.mile, 1),
                'miles_from_previous_stop': round(c.mile - prev_mile, 1),
                'detour_miles': round(c.detour_miles, 1),
                'price_per_gallon': round(c.price, 4),
                'gallons': round(stop.gallons, 3),
                'cost': round(stop.cost, 2),
                'cheaper_ahead': _cheaper_ahead(c, candidates),
            }
        )
        legs.append(
            {
                'from': prev_name,
                'to': c.name,
                'route_miles': round(c.mile - prev_mile, 1),
                'detour_miles': round(c.detour_miles, 1),
            }
        )
        prev_name, prev_mile = c.name, c.mile
    legs.append({'from': prev_name, 'to': 'finish', 'route_miles': round(distance - prev_mile, 1), 'detour_miles': 0.0})
    return {
        'route': {
            'type': 'LineString',
            'coordinates': [[lng, lat] for lng, lat in simplify_coords(route.coords)],
            'distance_miles': round(distance, 1),
            'duration_minutes': round(route.duration_seconds / 60, 1),
        },
        'fuel_stops': stops,
        'all_stations': all_stations,
        'legs': legs,
        'total_gallons': round(plan.total_gallons, 3),
        'total_fuel_cost': round(plan.total_cost, 2),
        'total_distance_miles': round(distance, 1),
        'fuel_estimate': _fuel_estimate(distance, candidates, tank, economy),
        'mpg': economy,
        'tank_gallons': tank,
        'range_miles': tank * economy,
    }
