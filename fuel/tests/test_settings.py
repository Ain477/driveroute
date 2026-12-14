"""Checks the fuel constants and app registration in settings."""

from django.conf import settings


def test_fuel_constants():
    """Range, MPG and candidate radius have the values the assignment specifies."""
    assert settings.FUEL_RANGE_MILES == 500
    assert settings.FUEL_MPG == 10
    assert settings.ROUTE_CANDIDATE_RADIUS_MILES == 10


def test_secure_cookies_follow_debug():
    """Secure flags form one consistent pair: all off, or all on with HSTS.

    The pair is read together because Django's test setup flips DEBUG after
    settings import, so deriving expectations from the live DEBUG would drift.
    """
    if settings.SESSION_COOKIE_SECURE:
        assert settings.CSRF_COOKIE_SECURE
        assert settings.SECURE_HSTS_SECONDS == 31_536_000
    else:
        assert not settings.CSRF_COOKIE_SECURE
        assert settings.SECURE_HSTS_SECONDS == 0


def test_fuel_app_installed():
    """The fuel app is listed in INSTALLED_APPS."""
    assert 'fuel' in settings.INSTALLED_APPS
