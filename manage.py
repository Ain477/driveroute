#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""

import os
import sys


def main():
    """Entry point for Django's admin commands (runserver, migrate, test, ...).

    Sets ``DJANGO_SETTINGS_MODULE`` to ``config.settings`` unless it is
    already set in the environment, then hands ``sys.argv`` to Django.
    Exits through Django's own command runner, so it does not return normally.

    Raises:
        ImportError: If Django is not installed or not on ``PYTHONPATH``.
    """
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            'available on your PYTHONPATH environment variable? Did you '
            'forget to activate a virtual environment?'
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
