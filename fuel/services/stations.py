"""In-memory index of geocoded stations, loaded once per process."""

from fuel.models import Station

_index = None


def load_index(refresh=False):
    """Return the geocoded stations, loading them from the database on first use.

    The station list is cached in a module-level variable, so the database is
    queried once per process instead of once per request. The cache is never
    invalidated automatically, so newly geocoded stations only appear after a
    restart or a ``refresh=True`` call.

    Args:
        refresh: If True, reload from the database even when the cache is
            already filled. Defaults to False.

    Returns:
        list[dict]: One dict per geocoded station with keys ``opis_id``,
        ``name``, ``address``, ``city``, ``state``, ``price`` (``Decimal``),
        ``lat`` and ``lng``. Stations without coordinates are excluded.
    """
    global _index
    if _index is None or refresh:
        _index = list(
            Station.objects.filter(geocoded=True, lat__isnull=False, lng__isnull=False).values(
                'opis_id', 'name', 'address', 'city', 'state', 'price', 'lat', 'lng'
            )
        )
    return _index
