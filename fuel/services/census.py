"""US Census geocoder client (free, no API key)."""

import csv
import io

import requests
from django.conf import settings

TIMEOUT_SECONDS = 10
BATCH_LIMIT = 5000


def geocode_batch(rows):
    """Geocode up to BATCH_LIMIT street addresses with one Census batch request.

    Builds the CSV the Census batch endpoint expects, posts it, and reads the
    matches back. Only exact street matches count. Anything the Census cannot
    match comes back as None so the caller can fall back to a coarser lookup.

    Args:
        rows: List of dicts, each with keys ``id`` (any value; it is echoed
            back as a string), ``street``, ``city`` and ``state``. ZIP is
            sent blank.

    Returns:
        dict[str, tuple[float, float] | None]: Maps each returned row ID to
        ``(lat, lng)`` when matched, or to None when not. IDs missing from the
        response are absent from the dict. An empty input returns ``{}``
        without making a request.

    Raises:
        ValueError: If ``rows`` holds more than BATCH_LIMIT entries. Callers
            must chunk the input first.
        requests.HTTPError: If the Census service returns an error status.
        requests.RequestException: On network failure or timeout (120 s).
    """
    if not rows:
        return {}
    if len(rows) > BATCH_LIMIT:
        raise ValueError(f'batch too large: {len(rows)} > {BATCH_LIMIT}')
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow([row['id'], row['street'], row['city'], row['state'], ''])
    url = f'{settings.CENSUS_BASE_URL}/locations/addressbatch'
    resp = requests.post(
        url,
        files={'addressFile': ('addresses.csv', buf.getvalue(), 'text/csv')},
        data={'benchmark': 'Public_AR_Current'},
        timeout=120,
    )
    resp.raise_for_status()
    results = {}
    for line in csv.reader(io.StringIO(resp.text)):
        if len(line) < 3:
            continue
        row_id, status = line[0], line[2]
        coords = line[5] if len(line) > 5 else ''
        if status != 'Match' or not coords:
            results[row_id] = None
            continue
        lng, lat = (float(v) for v in coords.split(','))
        results[row_id] = (lat, lng)
    return results
