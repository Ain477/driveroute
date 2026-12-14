"""Create the synthetic station sample, data/stations_sample.csv.

Reads a geocoded station export (the format written by ``geocode_stations`` and read by
``load_stations --geocoded``) and writes a copy that keeps only the location fields:
``city``, ``state``, ``lat``, ``lng`` and ``geocode_source``. Every other field is generated:

- ``opis_id`` is renumbered 1..N.
- ``name`` is ``Sample Stop NNNN``, so no operator or brand names are copied.
- ``address`` is ``N Sample Street``.
- ``price`` is a random diesel price between MIN_PRICE and MAX_PRICE. No licensed price data is copied.

The output is deterministic: the same input always gives the same file.

Usage:
    python scripts/make_sample_stations.py [INPUT] [OUTPUT]

INPUT defaults to data/stations_geocoded.csv, your private copy of the real export (not committed).
OUTPUT defaults to data/stations_sample.csv.
"""

import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / 'data' / 'stations_geocoded.csv'
DEFAULT_OUTPUT = ROOT / 'data' / 'stations_sample.csv'

SEED = 42
MIN_PRICE = 3.00
MAX_PRICE = 3.90

FIELDS = ['opis_id', 'name', 'address', 'city', 'state', 'price', 'lat', 'lng', 'geocode_source']


def make_sample(src: Path, dst: Path) -> int:
    """Write the sample file and return the number of stations written.

    Args:
        src: Path to the geocoded export with the real names and prices.
        dst: Path to write the synthetic sample to. Overwritten if it exists.

    Returns:
        int: The number of station rows written, not counting the header.
    """
    rng = random.Random(SEED)
    with src.open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))

    with dst.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for n, row in enumerate(rows, start=1):
            price = f'{rng.uniform(MIN_PRICE, MAX_PRICE):.4f}'
            writer.writerow([
                n,
                f'Sample Stop {n:04d}',
                f'{n} Sample Street',
                row['city'],
                row['state'],
                price,
                row['lat'],
                row['lng'],
                row['geocode_source'],
            ])
    return len(rows)


def main(argv: list[str]) -> int:
    """Command-line entry point.

    Args:
        argv: The command-line arguments, with the script name first.

    Returns:
        int: 0 on success, 1 if the input file is missing.
    """
    src = Path(argv[1]) if len(argv) > 1 else DEFAULT_INPUT
    dst = Path(argv[2]) if len(argv) > 2 else DEFAULT_OUTPUT
    if not src.is_file():
        print(f'Input not found: {src}. Pass the path to your geocoded export as the first argument.', file=sys.stderr)
        return 1
    count = make_sample(src, dst)
    print(f'Wrote {count} synthetic stations to {dst}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
