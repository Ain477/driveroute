"""US Census place gazetteer: city-level centroids used when a street match fails."""

import csv
import io
import re
import zipfile
from pathlib import Path

import requests

GAZETTEER_URL = 'https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_place_national.zip'
DEFAULT_CACHE = Path('.context/tmp/gaz/2024_Gaz_place_national.txt')
LSAD_SUFFIXES = (' city', ' town', ' village', ' borough', ' township', ' municipality')


def normalise_city(name):
    """Reduce a city name to a comparison key so differently written names match.

    Gazetteer names carry extra text that station city names do not, e.g.
    ``"Indianapolis city (balance)"``, ``"Nashville-Davidson metropolitan
    government"`` or ``"Hartford town"``. This strips that and removes case,
    spaces, periods and hyphens.

    Args:
        name: City name as written in either source.

    Returns:
        str: The normalised key, e.g. ``"Saint Louis"`` -> ``"stlouis"``.
    """
    name = name.strip().lower()
    name = re.sub(r'\(.*?\)', '', name).strip()  # "Indianapolis city (balance)"
    name = re.split(r'-[a-z ]*metropolitan', name)[0].strip()  # "Nashville-Davidson metropolitan government"
    name = re.sub(r'\bsaint\b', 'st', name)
    name = re.sub(r'\bst\.', 'st', name)
    for suffix in LSAD_SUFFIXES:
        name = name.removesuffix(suffix)
    return re.sub(r'[\s.\-]', '', name)


def load_centroids(path):
    """Build a lookup of city centroids from a Census place gazetteer file.

    Reads the tab-separated gazetteer and keys each place by state and
    normalised name. When two places share a key (common for names repeated
    across a state), the one with the larger land area (``ALAND``) is kept.

    Args:
        path: Path to the extracted gazetteer ``.txt`` file. Required columns:
            ``USPS``, ``NAME``, ``ALAND``, ``INTPTLAT`` and ``INTPTLONG``.

    Returns:
        dict[tuple[str, str], tuple[float, float]]: Maps ``(state, city_key)``
        (key from ``normalise_city``) to the ``(lat, lng)`` centroid.

    Raises:
        OSError: If the file cannot be opened.
        KeyError: If a required column is missing.
        ValueError: If a land area or coordinate is not numeric.
    """
    best = {}
    with open(path, newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh, delimiter='\t')
        reader.fieldnames = [f.strip() for f in reader.fieldnames]
        for row in reader:
            key = (row['USPS'].strip(), normalise_city(row['NAME']))
            area = float(row['ALAND'])
            if key not in best or area > best[key][0]:
                best[key] = (area, float(row['INTPTLAT']), float(row['INTPTLONG']))
    return {k: (lat, lng) for k, (_, lat, lng) in best.items()}


def ensure_downloaded(path=DEFAULT_CACHE):
    """Return the local gazetteer file, downloading it first if it is not cached.

    The Census publishes the gazetteer as a zip. This downloads it once and
    extracts the ``.txt`` inside. Later calls reuse the cached copy, so the
    network is only touched on the first run.

    Args:
        path: Where to store the extracted ``.txt``. Defaults to
            ``DEFAULT_CACHE``. Parent directories are created as needed.

    Returns:
        pathlib.Path: Path to the extracted gazetteer text file.

    Raises:
        requests.HTTPError: If the download returns an error status.
        requests.RequestException: On network failure or timeout (120 s).
        zipfile.BadZipFile: If the download is not a valid zip archive.
        StopIteration: If the zip contains no ``.txt`` file.
    """
    path = Path(path)
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(GAZETTEER_URL, timeout=120)
    resp.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        name = next(n for n in zf.namelist() if n.endswith('.txt'))
        path.write_bytes(zf.read(name))
    return path
