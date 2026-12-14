"""Read the OPIS fuel price CSV: keep US stations only, one row per station."""

import csv
from decimal import Decimal

US_STATES = frozenset(
    [
        'AL',
        'AK',
        'AZ',
        'AR',
        'CA',
        'CO',
        'CT',
        'DE',
        'FL',
        'GA',
        'HI',
        'ID',
        'IL',
        'IN',
        'IA',
        'KS',
        'KY',
        'LA',
        'ME',
        'MD',
        'MA',
        'MI',
        'MN',
        'MS',
        'MO',
        'MT',
        'NE',
        'NV',
        'NH',
        'NJ',
        'NM',
        'NY',
        'NC',
        'ND',
        'OH',
        'OK',
        'OR',
        'PA',
        'RI',
        'SC',
        'SD',
        'TN',
        'TX',
        'UT',
        'VT',
        'VA',
        'WA',
        'WV',
        'WI',
        'WY',
        'DC',
    ]
)


def read_stations(path):
    """Parse the OPIS fuel price CSV into one clean record per station.

    This keeps only US rows (dropping Canadian and other non-state entries),
    then collapses duplicates so each OPIS ID appears once. When a station has
    several rows, the one with the lowest retail price is kept.

    Args:
        path: Filesystem path to the OPIS CSV. Must contain the columns
            ``State``, ``OPIS Truckstop ID``, ``Retail Price``,
            ``Truckstop Name``, ``Address`` and ``City``.

    Returns:
        list[dict]: One dict per station with keys ``opis_id`` (int), ``name``,
        ``address``, ``city``, ``state`` (upper-case) and ``price``
        (``Decimal``). The list order is not guaranteed.

    Raises:
        KeyError: If a required column is missing from the CSV header.
        ValueError: If an OPIS ID or price cannot be parsed as a number.
        decimal.InvalidOperation: If a price is not a valid decimal string.
    """
    best = {}
    with open(path, newline='', encoding='utf-8') as fh:
        for row in csv.DictReader(fh):
            state = row['State'].strip().upper()
            if state not in US_STATES:
                continue
            opis_id = int(row['OPIS Truckstop ID'])
            price = Decimal(row['Retail Price'].strip())
            current = best.get(opis_id)
            if current is None or price < current['price']:
                best[opis_id] = {
                    'opis_id': opis_id,
                    'name': row['Truckstop Name'].strip(),
                    'address': row['Address'].strip(),
                    'city': row['City'].strip(),
                    'state': state,
                    'price': price,
                }
    return list(best.values())
