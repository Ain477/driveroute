"""HTTP views: the JSON route API, place search, OpenAPI spec and HTML pages."""

from pathlib import Path

import requests
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from fuel import optimizer
from fuel.openapi import SPEC
from fuel.services import ors
from fuel.services.geocode import search_places
from fuel.services.route_planner import LocationError, TruckError, plan_trip

# Built output of the React map app (see frontend/ and `npm run ui:build`).
UI_INDEX = Path(__file__).resolve().parent / 'static' / 'fuel' / 'app' / 'index.html'

ROUTING_UNAVAILABLE_MESSAGE = (
    "We couldn't get a driving route from the routing service (OpenRouteService). "
    'Check your internet connection and the ORS_API_KEY setting, then try again.'
)
PLACE_LOOKUP_UNAVAILABLE_MESSAGE = (
    "We couldn't look up one of the locations (OpenStreetMap place search). "
    'Check your internet connection, or enter the location as coordinates (lat,lng) instead.'
)


@require_GET
def route_view(request):
    """GET /api/route/?start=...&finish=... : plan a trip and its fuel stops.

    Query parameters:
        start: Start location, as a place name (e.g. ``Dallas, TX``) or
            ``lat,lng``.
        finish: Finish location, in the same formats as ``start``.
        tank_gallons: Optional usable tank size in gallons (1-500). Defaults to 50.
        mpg: Optional fuel economy in miles per gallon (1-100). Defaults to 10.

    Responses:
        200: JSON trip plan from ``route_planner.plan_trip`` (route geometry,
            fuel stops, legs, totals and all candidate stations).
        400: JSON ``{"error": ...}``. A location is missing, not found, or
            outside the USA, or the tank size or MPG is out of range.
        422: JSON ``{"error", "uncovered_start_mile", "uncovered_miles"}``. The
            route has a stretch no full tank can cover with the stations we have.
            Or ``{"error": "no driving route", "message"}``: no road connects the
            two locations (for example, Alaska or Hawaii).
        502: JSON ``{"error": "routing service unavailable", "message", "detail"}``.
            The routing provider, or the place-name lookup it depends on, failed.
            ``message`` is written for people; ``detail`` is the technical cause.
        405: Returned by ``require_GET`` for any non-GET request.

    Args:
        request: The incoming Django ``HttpRequest``.

    Returns:
        JsonResponse: The plan or an error payload with the status above.
    """
    start = request.GET.get('start', '')
    finish = request.GET.get('finish', '')
    try:
        tank_gallons = _number_param(request, 'tank_gallons')
        mpg = _number_param(request, 'mpg')
        payload = plan_trip(start, finish, tank_gallons, mpg)
    except (LocationError, TruckError) as exc:
        return JsonResponse({'error': str(exc), 'message': str(exc)}, status=400)
    except optimizer.UnreachableRoute as exc:
        return JsonResponse(
            {
                'error': str(exc),
                'message': str(exc),
                'uncovered_start_mile': round(exc.gap_start_mile, 1),
                'uncovered_miles': round(exc.gap_miles, 1),
            },
            status=422,
        )
    except ors.NoRouteError as exc:
        return JsonResponse(
            {
                'error': 'no driving route',
                'message': no_route_message(exc.point),
                'detail': str(exc),
            },
            status=422,
        )
    except ors.RoutingError as exc:
        return JsonResponse(
            {
                'error': 'routing service unavailable',
                'message': ROUTING_UNAVAILABLE_MESSAGE,
                'detail': str(exc),
            },
            status=502,
        )
    except requests.RequestException as exc:
        # The place-name lookup (Nominatim) failed on the network. Report it as an
        # upstream failure instead of letting Django return a bare 500.
        return JsonResponse(
            {
                'error': 'routing service unavailable',
                'message': PLACE_LOOKUP_UNAVAILABLE_MESSAGE,
                'detail': str(exc),
            },
            status=502,
        )
    return JsonResponse(payload)


def no_route_message(point):
    """Plain-language explanation for a trip that has no driving route.

    Args:
        point: ``"start"``, ``"finish"``, or None when it is not known which one.

    Returns:
        str: Message for the user, naming the location when known.
    """
    where = {'start': 'the start', 'finish': 'the finish'}.get(point, 'one of the locations')
    return (
        f'No driving route was found from {where}. Check that it is on the road network. '
        'Alaska and Hawaii are not connected by road to the lower 48, so trips to or from them '
        'cannot be planned.'
    )


def _number_param(request, name):
    """Read an optional numeric query parameter.

    Args:
        request: The incoming Django ``HttpRequest``.
        name: Query parameter name, e.g. ``"mpg"``.

    Returns:
        float | None: The parsed number, or None if the parameter is absent or empty.

    Raises:
        TruckError: If the parameter is present but not a number.
    """
    raw = request.GET.get(name, '').strip()
    if raw == '':
        return None
    try:
        return float(raw)
    except ValueError as exc:
        raise TruckError(f'{name} must be a number') from exc


@require_GET
def map_page(request):
    """GET /map/ : serve the React map app that calls ``route_view``.

    The app is built by Vite (``npm run ui:build``) into ``fuel/static/fuel/app/``.
    This returns that built ``index.html``; its script and style links point at
    ``/static/fuel/app/`` and are served by WhiteNoise.

    Args:
        request: The incoming Django ``HttpRequest``.

    Returns:
        HttpResponse: The built HTML page, or 503 with a plain-text hint when the
        UI has not been built yet. Non-GET requests get 405.
    """
    try:
        html = UI_INDEX.read_text(encoding='utf-8')
    except FileNotFoundError:
        return HttpResponse(
            'The map UI has not been built. Run `npm run ui:build` (or `npm run ui:dev` for development).',
            status=503,
            content_type='text/plain; charset=utf-8',
        )
    return HttpResponse(html, content_type='text/html; charset=utf-8')


@require_GET
def openapi_json(request):
    """Return the OpenAPI 3 description of the API as JSON."""
    return JsonResponse(SPEC)


@require_GET
def docs_page(request):
    """Render the Swagger UI page that reads the OpenAPI spec."""
    return render(request, 'fuel/docs.html')


@require_GET
def places_view(request):
    """Place search for autocomplete.

    Returns ``{"results": [...]}``. Upstream failures give 502 with an empty result list.
    """
    try:
        return JsonResponse({'results': search_places(request.GET.get('q', ''))})
    except requests.RequestException:
        return JsonResponse({'results': [], 'error': 'place search unavailable'}, status=502)


@require_GET
def index_page(request):
    """Render the landing page with links to the map, docs and spec."""
    return render(request, 'fuel/index.html')
