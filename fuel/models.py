"""Database models for fuel stations."""

from django.db import models


class Station(models.Model):
    """A US truck stop with its current diesel price and, once geocoded, its location.

    Rows are created from the OPIS price CSV (``load_stations``). Coordinates
    are filled in later by ``geocode_stations``, which sets ``geocoded`` to
    True. Only geocoded stations take part in route planning.

    Attributes:
        opis_id: OPIS Truckstop ID. Unique key used to update rows on re-import.
        name: Truck stop name.
        address: Street address.
        city: City name.
        state: Two-letter US state code.
        price: Retail diesel price in dollars per gallon.
        lat: Latitude in decimal degrees, or None until geocoded.
        lng: Longitude in decimal degrees, or None until geocoded.
        geocoded: True once ``lat``/``lng`` are set.
        geocode_source: How the coordinates were found: ``census_address``
            (exact street match) or ``census_city`` (city centroid fallback).
    """

    opis_id = models.IntegerField(unique=True)
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=300)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    price = models.DecimalField(max_digits=7, decimal_places=4)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    geocoded = models.BooleanField(default=False)
    geocode_source = models.CharField(max_length=20, blank=True, default='')  # census_address | census_city

    class Meta:
        """Default ordering by OPIS ID."""

        ordering = ('opis_id',)

    def __str__(self):
        """Return a short label for admin pages and shell output.

        Returns:
            str: The name, city and state, and the price, e.g.
            ``"Some Stop (Dallas, TX) $3.4900"``.
        """
        return f'{self.name} ({self.city}, {self.state}) ${self.price}'
