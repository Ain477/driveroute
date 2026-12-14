"""Application configuration for the fuel app."""

from django.apps import AppConfig


class FuelConfig(AppConfig):
    """Django app configuration for the ``fuel`` app.

    Registered in ``INSTALLED_APPS`` so Django finds its models, admin,
    management commands and tests. ``name`` is the importable package path.
    """

    name = 'fuel'
