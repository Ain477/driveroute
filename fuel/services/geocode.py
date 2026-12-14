"""Free-text location lookup for trip start and finish (OpenStreetMap Nominatim)."""

import hashlib

import requests
from django.conf import settings

TIMEOUT_SECONDS = 10
CACHE_SECONDS = 24 * 60 * 60

# Shared session: keeps the Nominatim connection open between lookups (saves a TLS handshake each time).
_session = requests.Session()
USER_AGENT = 'fuel-route-api-assessment/0.1'


def resolve_location(text):
    """Turn a free-text US place name into coordinates, caching successful lookups for one day.

    Repeated trips between the same places skip the Nominatim call entirely. Only
    real matches are cached; a "no match" or a network error is not stored, so the
    next request tries again. Nominatim's usage policy allows about one request per
    second, which is another reason to avoid repeat lookups.

    Args:
        text: Place description, e.g. ``"Dallas, TX"``.

    Returns:
        tuple[float, float] | None: ``(lat, lng)``, or None if nothing matched.

    Raises:
        requests.RequestException: On network failure (see ``_lookup_place``).
    """
    from django.core.cache import cache

    # Hash the normalised name: cache keys must not contain spaces or punctuation.
    key = 'geocode:' + hashlib.sha256(' '.join(text.lower().split()).encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return tuple(cached)
    for candidate in _search_candidates(text):
        found = _lookup_place(candidate)
        if found is not None:
            cache.set(key, list(found), CACHE_SECONDS)
            return found
    return None


def _search_candidates(text):
    """List the search strings to try for one place, most specific first.

    Long labels, such as the full address from autocomplete, sometimes match nothing
    on Nominatim, even though a shorter form of the same place does. The candidates
    are: the full text without ZIP code and country; then, for labels with more than
    two parts, the first part plus the last part (e.g. ``"Airport, Louisiana"``).

    Args:
        text: Place description as typed or picked from autocomplete.

    Returns:
        list[str]: Unique search strings, in the order to try them.
    """
    parts = [p.strip() for p in text.split(',') if p.strip()]
    cleaned = [p for p in parts if not p.isdigit() and p.lower() not in ('united states', 'usa')]
    candidates = [', '.join(cleaned)]
    if len(cleaned) > 2:
        candidates.append(f'{cleaned[0]}, {cleaned[-1]}')
    unique = []
    for c in candidates:
        if c and c not in unique:
            unique.append(c)
    return unique or [text]


def _lookup_place(text):
    """Look up one place name with Nominatim (no caching). See ``resolve_location``.

    Args:
        text: Place description.

    Returns:
        tuple[float, float] | None: ``(lat, lng)`` of the top US match, or None.

    Raises:
        requests.HTTPError: If Nominatim returns an error status.
        requests.RequestException: On network failure or timeout (10 s).
    """
    resp = _session.get(
        f'{settings.NOMINATIM_BASE_URL}/search',
        params={'q': text, 'countrycodes': 'us', 'format': 'json', 'limit': 1},
        headers={'User-Agent': USER_AGENT},
        timeout=TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    hits = resp.json()
    if not hits:
        return None
    return float(hits[0]['lat']), float(hits[0]['lon'])


MIN_QUERY_LENGTH = 3
SUGGESTION_LIMIT = 5


def _without_country(label):
    """Drop a trailing ", United States" or ", USA" from a place label.

    Every place here is in the USA, so the country adds noise to suggestions.

    Args:
        label: Display name from Nominatim, e.g. ``"Chicago, Cook County, Illinois, United States"``.

    Returns:
        str: The label without the country, e.g. ``"Chicago, Cook County, Illinois"``.
    """
    for suffix in (', United States', ', USA'):
        if label.endswith(suffix):
            return label[: -len(suffix)]
    return label


def search_places(text):
    """Autocomplete suggestions for US places: [{label, lat, lng}, ...].

    Cached for a day, so repeated keystrokes and reloads don't hit Nominatim.
    """
    from django.core.cache import cache

    query = (text or '').strip()
    if len(query) < MIN_QUERY_LENGTH:
        return []
    key = 'places2:' + query.lower()  # v2: labels without the country (old entries are ignored)
    cached = cache.get(key)
    if cached is not None:
        return cached
    resp = _session.get(
        f'{settings.NOMINATIM_BASE_URL}/search',
        params={'q': query, 'countrycodes': 'us', 'format': 'json', 'limit': SUGGESTION_LIMIT, 'addressdetails': 0},
        headers={'User-Agent': USER_AGENT},
        timeout=TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    results = [
        {'label': _without_country(hit['display_name']), 'lat': float(hit['lat']), 'lng': float(hit['lon'])}
        for hit in resp.json()
    ]
    cache.set(key, results, 60 * 60 * 24)
    return results
