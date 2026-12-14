#!/bin/sh
# Container entrypoint. Prepares the database, then serves the app.
#
# Steps:
#   0. Trust Cloudflare's outbound-interception CA, when the platform provides it.
#   1. Collect static files (the map and docs scripts) for WhiteNoise to serve.
#   2. Apply database migrations (creates db.sqlite3 on first start).
#   3. Load the station file named by STATIONS_CSV (default: the synthetic sample in data/).
#      This takes a few seconds and needs no network.
#   4. Replace this shell with gunicorn (exec), so gunicorn receives stop signals directly.
#
# `set -e` makes the script stop at the first failing step.
set -e

# Outbound HTTPS is intercepted by Cloudflare, which re-signs it with its own CA.
# When that CA file is present, add it to the certificate bundle Python's requests uses.
CF_CA=/etc/cloudflare/certs/cloudflare-containers-ca.crt
if [ -f "$CF_CA" ]; then
  cat "$(python -c 'import certifi; print(certifi.where())')" "$CF_CA" > /tmp/ca-bundle.pem
  export REQUESTS_CA_BUNDLE=/tmp/ca-bundle.pem
fi

python manage.py collectstatic --noinput
python manage.py migrate --noinput
# STATIONS_CSV selects the station file. Production sets it to the real export, which is supplied at runtime.
python manage.py load_stations "${STATIONS_CSV:-data/stations_sample.csv}" --geocoded

# Two sync workers, 60-second request timeout (the route call can take a few seconds),
# access log to stdout so the logs show each request.
exec gunicorn config.wsgi:application --bind 0.0.0.0:8080 --workers 2 --timeout 60 --access-logfile -
