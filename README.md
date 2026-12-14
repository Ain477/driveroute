# Fuel Route API

A Django API for the DriveRoute. Give it a start and a finish inside the USA and it returns:

- the driving route as GeoJSON, drawn on an interactive map,
- the cost-optimal fuel stops along the route for a truck with a 50-gallon tank (500 miles at 10 MPG),
- the total fuel cost, including the fuel burned on detours to reach each station.

The app has a map UI, Swagger API docs, a Postman collection, and a Docker image that runs on Cloudflare Containers.

## Contents

- [Quick start](#quick-start)
- [Running locally](#running-locally)
- [Pages and endpoints](#pages-and-endpoints)
- [API reference](#api-reference)
- [How planning works](#how-planning-works)
- [Environment variables](#environment-variables)
- [Data](#data)
- [Project layout](#project-layout)
- [Tests](#tests)
- [Container and deployment](#container-and-deployment)
- [Limitations](#limitations)

## Quick start

Requirements: Python 3.13 or newer (the container image uses 3.13), and a free [OpenRouteService](https://openrouteservice.org/dev/#/signup) API key.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# Put the key in a .env file in the project root (gitignored), or export it:
echo "ORS_API_KEY=your_key_here" > .env

python manage.py migrate
python manage.py load_stations data/stations_sample.csv --geocoded
python manage.py runserver
```

Then open http://127.0.0.1:8000/.

The `.env` file is loaded automatically at startup. Variables already set in your shell take priority over it. If the server returns `routing service returned HTTP 403`, check that no old or placeholder `ORS_API_KEY` is exported in the shell that started the server.

## Running locally

There are three ways to run the app. Pick the one that matches what you're testing.

| Mode | Command | Reloads on save | Routing and place search | Use it for |
|---|---|---|---|---|
| Django dev server | `python manage.py runserver` | Yes, for Python and templates | Works | Day-to-day development |
| Docker container | `docker run --rm -p 8080:8080 -e ORS_API_KEY=... fuel-route-api` | No, rebuild the image | Works | Testing the exact image that gets deployed |
| Cloudflare dev | `npm run dev` (runs `cf dev`) | Worker code only. Python and template changes need a restart | Works (outbound calls go through the Worker) | Testing the Worker, Durable Object and outbound wiring |

**Django dev server** (port 8000). Use this for almost all work. It reloads when you save a Python file or template, so you don't need to restart it.

**React map UI** (the `/map/` page). The app lives in [`frontend/`](frontend/) and is built with React, MUI and Vite. Django serves the built bundle from `fuel/static/fuel/app/` (gitignored), so build it once before using `/map/` locally: `npm install`, then `npm run ui:build`. Until then `/map/` returns 503 with that hint. While you work on the UI, run `npm run ui:dev` (Vite on port 5173, hot reload) next to `python manage.py runserver 8000`. Vite proxies `/api` to Django, so the planner works in the browser at `http://localhost:5173`. The Docker image builds the UI itself in a Node stage, so the container needs no local build.

**Docker container** (port 8080). Runs the same image as deployment, with gunicorn and `DJANGO_DEBUG=0`. Rebuild the image after any change (`docker build --platform linux/amd64 -t fuel-route-api .`).

**Cloudflare dev** (port 5151, set in [`vite.config.ts`](vite.config.ts); use `http://localhost:5151`). Runs `cf dev`, which starts the Worker locally and builds and starts the container from the Docker image, so it needs Docker running. Secrets come from `.dev.vars`.

- **No hot reload for the app.** The Python code, templates and static files are baked into the container image when `cf dev` starts. Changes to them don't show until you stop and start `cf dev` again, which rebuilds the image. Changes to [`src/index.ts`](src/index.ts) reload on save.
- **Outbound calls are allowlisted.** The container has no general internet access. Its requests to OpenRouteService, Nominatim and the Census geocoder go through `OutboundHandler` in [`src/index.ts`](src/index.ts), which allows only those hosts. Other hosts get a 403. To call a new external API, add its host to `ALLOWED_HOSTS`.

## Pages and endpoints

| Path | What it is |
|---|---|
| `/` | Landing page with links to the map, docs and spec |
| `/map/` | Interactive planner: enter a start and finish, see the route, stops and costs |
| `/api/docs/` | Swagger UI. Try the endpoints in the browser |
| `/api/openapi.json` | OpenAPI 3 spec (machine-readable) |
| `/api/route/` | The planning API (see below) |
| `/api/places/?q=` | Place search used by the map's autocomplete |

A Postman collection is in [`postman/fuel-route-api.postman_collection.json`](postman/fuel-route-api.postman_collection.json). Import it and set `base_url` to your server.

## API reference

### `GET /api/route/?start=<location>&finish=<location>[&tank_gallons=<n>][&mpg=<n>]`

`start` and `finish` each accept either:

- a place name, such as `Dallas, TX`, resolved with OpenStreetMap Nominatim, or
- coordinates, `lat,lng`, such as `32.7767,-96.7970`, used as given.

Both points must fall inside the US bounding box.

Optional truck settings, each applied per request:

- `tank_gallons`: usable tank size in gallons, 1 to 500. Default 50.
- `mpg`: fuel economy in miles per gallon, 1 to 100. Default 10.

The range is `tank_gallons × mpg`. Out-of-range or non-numeric values return 400.

Example:

```bash
curl "http://127.0.0.1:8000/api/route/?start=Dallas,%20TX&finish=Chicago,%20IL"
```

Response (illustrative: values are abridged, and real responses include many more coordinate points and stations):

```json
{
  "route": {
    "type": "LineString",
    "coordinates": [[-96.797, 32.7767], "..."],
    "distance_miles": 967.5,
    "duration_minutes": 908.2
  },
  "fuel_stops": [
    {
      "name": "EXTRA MILE TRUCK STOP",
      "address": "...", "city": "Hooks", "state": "TX",
      "lat": 33.47, "lng": -94.28,
      "mile_marker": 163.0,
      "miles_from_previous_stop": 163.0,
      "detour_miles": 0.6,
      "price_per_gallon": 2.8173,
      "gallons": 16.3,
      "cost": 45.9,
      "cheaper_ahead": {
        "name": "...", "city": "...", "state": "...",
        "price_per_gallon": 2.79, "miles_ahead": 88.0
      }
    }
  ],
  "all_stations": [
    {
      "name": "...", "address": "...", "city": "...", "state": "...",
      "lat": 33.1, "lng": -95.0, "mile_marker": 120.4,
      "price_per_gallon": 2.9, "detour_miles": 1.2,
      "chosen": false, "cheaper_ahead": null
    }
  ],
  "legs": [
    {"from": "start", "to": "EXTRA MILE TRUCK STOP", "route_miles": 163.0, "detour_miles": 0.6},
    {"from": "EXTRA MILE TRUCK STOP", "to": "HUCKS FOOD & FUEL #379", "route_miles": 486.7, "detour_miles": 1.9},
    {"from": "HUCKS FOOD & FUEL #379", "to": "finish", "route_miles": 317.9, "detour_miles": 0.0}
  ],
  "total_gallons": 47.0,
  "total_fuel_cost": 135.84,
  "total_distance_miles": 967.5,
  "fuel_estimate": {
    "assumes_full_tank_at_start": true,
    "tank_gallons": 50,
    "gallons_used": 96.75,
    "cheapest_price_per_gallon": 2.82,
    "estimated_cost": 272.85
  },
  "mpg": 10,
  "tank_gallons": 50,
  "range_miles": 500
}
```

Field notes:

- `fuel_stops`: planned stops in route order. `gallons` and `cost` are what the truck buys there. `cheaper_ahead` is the nearest cheaper station further along the route, or `null` if there is none.
- `all_stations`: every station near the route. `chosen` marks the planned stops.
- `legs`: the route split into start → first stop, stop → stop, and last stop → finish. Their `route_miles` add up to the total distance.
- `route.coordinates` is simplified for display. Distances and costs come from the full route.

Errors:

| Status | Meaning |
|---|---|
| 400 | Missing input, unknown place, or a location outside the USA |
| 422 | A stretch longer than 500 miles has no fuel station. `uncovered_miles` gives the gap |
| 502 | The routing service or place lookup failed, is unreachable, or is not configured. `message` is readable text for users; `detail` has the technical reason |

### `GET /api/places/?q=<text>`

Autocomplete suggestions for US places: `{"results": [{"label", "lat", "lng"}, ...]}`. Queries under 3 characters return an empty list. Results are cached for a day.

## How planning works

1. **Locations.** Place names go through Nominatim. Coordinates are used as given. Both must be inside the US bounding box.
2. **Route.** One call to OpenRouteService's driving directions returns the road geometry and distance. This is the only routing call per request. Place search is separate and calls Nominatim.
3. **Candidate stations.** The route is densified to about one point per mile and indexed on a grid. Each station within 10 miles of the route is matched to its nearest route point. That gives its mile marker and offset.
4. **Detour cost.** Stopping at a station costs a round trip: twice the offset. That fuel is burned from the tank and bought at that station's price.
5. **Optimizer.** An exact dynamic program on a 0.1-mile grid chooses the stops. The truck starts with a full tank, and the API states this assumption in its responses. Passing a station costs nothing, and the plan never runs out of fuel. The result is the cheapest feasible plan, and the optimizer minimizes cost, not the number of stops.
6. **Totals.** Gallons are the miles of range bought divided by 10. Cost is gallons times each stop's price.
7. **Speed.** Planning takes about 30 ms on the full station set. Most of the response time is the single routing call.

The optimizer is checked against a brute-force search in [`fuel/tests/test_optimizer.py`](fuel/tests/test_optimizer.py), and each plan is replayed to confirm it never runs out of fuel.

## Environment variables

Settings come from environment variables, with defaults for local development. Set them in your shell, in a `.env` file for local Django runs, in `.dev.vars` for `cf dev`, or in the secrets file for `cf deploy`. None of these files are committed.

| Variable | Required | Default | Used by | Purpose |
|---|---|---|---|---|
| `ORS_API_KEY` | Yes, for routing | (empty) | Django, Worker secret | OpenRouteService key. Without it, routing returns HTTP 502 |
| `DJANGO_SECRET_KEY` | Yes, when deployed | a dev-only value | Django, Worker secret | Django secret key. Use a long random value in any shared or deployed environment |
| `DJANGO_DEBUG` | No | `1` | Django | Set to `0` in production |
| `DJANGO_ALLOWED_HOSTS` | No | `localhost,127.0.0.1,[::1],testserver` | Django | Comma-separated hosts. The container uses `*`, because only the Worker reaches it |
| `STATIONS_CSV` | No | The real export if `data/stations_geocoded.csv` exists, otherwise `data/stations_sample.csv` | Entrypoint | Geocoded station file the container loads at start. Set it to override the default (see [Data](#data)) |

**Where each file is read**

- **`.env`** (local Django runs): loaded at startup by `python-dotenv`. A variable already set in the shell takes priority over the file.
- **`.dev.vars`** (`cf dev`): read by `cf dev` and passed to the container.
- **`./.env` as the secrets file** (`npm run deploy`): `cf deploy --secrets-file ./.env` uploads these values as Worker secrets. The file can be JSON or `.env` format. `ORS_API_KEY` and `DJANGO_SECRET_KEY` must both be in it.

Example `.env`:

```bash
ORS_API_KEY=your_openrouteservice_key
DJANGO_SECRET_KEY=replace-with-a-long-random-string
```

The container sets `DJANGO_DEBUG=0` and `DJANGO_ALLOWED_HOSTS=*` itself (see the [`Dockerfile`](Dockerfile)), so you don't set them for deployment. The entrypoint also sets `REQUESTS_CA_BUNDLE` inside the container, for Cloudflare's outbound interception certificate. You never set that one yourself.

### Fixed settings

These values are fixed in [`config/settings.py`](config/settings.py). They are not environment variables; change them in code:

| Setting | Value | Meaning |
|---|---|---|
| `FUEL_TANK_GALLONS` | 50 | Tank size |
| `FUEL_MPG` | 10 | Fuel economy |
| `FUEL_RANGE_MILES` | 500 | Range on a full tank (tank × MPG) |
| `ROUTE_CANDIDATE_RADIUS_MILES` | 10 | How far off the route a station can be |
| `ORS_BASE_URL` | `https://api.heigit.org/openrouteservice` | Routing API. The old `api.openrouteservice.org` host now returns 410 |
| `NOMINATIM_BASE_URL` | `https://nominatim.openstreetmap.org` | Place lookup |

Routing uses OpenRouteService. Census batch geocoding and the Census place gazetteer are used for the station data. Place lookup uses Nominatim, whose usage policy limits requests to about one per second. The map page waits 400 ms after typing before searching.

## Data

The repo ships **synthetic sample data**, not the real station list. The real data is OPIS fuel price data, which must not be published without a licence.

- **Sample file:** [`data/stations_sample.csv`](data/stations_sample.csv) has 5,739 stations. Each row keeps the real city, state, coordinates and geocode source, so routing behaves like the real data. Names (`Sample Stop 0001`), addresses, OPIS IDs and prices are generated, so the file contains no operator names and no licensed prices.
- **How it is made:** [`scripts/make_sample_stations.py`](scripts/make_sample_stations.py) reads a private copy of the real export and writes the sample. The seed is fixed, so the output is the same every time. Run `python scripts/make_sample_stations.py` to regenerate it.
- **Deployment:** the real export is never committed: [`.gitignore`](.gitignore) excludes `data/stations_geocoded.csv`. The image build copies it in when the file exists on the build machine ([`.dockerignore`](.dockerignore) does not exclude it), so deploying from that machine ships the real data. A clone without the file builds with the sample instead.

Load a file with `load_stations`. The file must have the header `opis_id,name,address,city,state,price,lat,lng,geocode_source`:

```bash
python manage.py load_stations data/stations_sample.csv --geocoded   # the sample (default)
python manage.py load_stations path/to/your_export.csv --geocoded    # your own geocoded export
```

**How the real export was built** (for maintainers with the raw OPIS CSV, `fuel-prices-for-be-assessment.csv`, 8,151 rows; the raw file is not committed):

- **Filtering:** only the 50 states and DC are kept. Canadian provinces are dropped. Duplicate OPIS IDs keep the lowest price. Result: 6,626 US stations.
- **Coordinates:** the CSV has none, so they were added in two passes:
  - 526 stations were matched exactly by the Census batch geocoder on their street address.
  - 5,213 were placed at the centroid of their city, from the Census place gazetteer. This is approximate. A station can be several miles from the centre of its city, so its route match and mile marker are approximate too.
  - 887 could not be placed and are excluded from routing.
- **Regenerate** (needs network access; writes the private `data/stations_geocoded.csv`):

  ```bash
  python manage.py load_stations path/to/fuel-prices-for-be-assessment.csv
  python manage.py geocode_stations
  ```

## Project layout

- **Project settings**
  - [`config/`](config/): Django project settings, root URLs, WSGI and ASGI entry points
- **Fuel app** ([`fuel/`](fuel/))
  - [`models.py`](fuel/models.py): Station model
  - [`csv_loader.py`](fuel/csv_loader.py): reads the OPIS CSV, keeps US stations and the lowest price per station
  - [`geo.py`](fuel/geo.py): distance, route index, grid lookup and route simplification
  - [`optimizer.py`](fuel/optimizer.py): exact fuel-stop dynamic program
  - [`openapi.py`](fuel/openapi.py): OpenAPI spec, served at `/api/openapi.json`
  - [`views.py`](fuel/views.py) and [`urls.py`](fuel/urls.py): HTTP endpoints and pages
  - Services ([`fuel/services/`](fuel/services/))
    - [`route_planner.py`](fuel/services/route_planner.py): orchestrates a trip from locations to response
    - [`ors.py`](fuel/services/ors.py): OpenRouteService client, one call per request
    - [`census.py`](fuel/services/census.py): Census batch geocoder client
    - [`gazetteer.py`](fuel/services/gazetteer.py): Census place gazetteer, for city centroids
    - [`geocode.py`](fuel/services/geocode.py): Nominatim place lookup and autocomplete
    - [`stations.py`](fuel/services/stations.py): in-memory station index, loaded once per process
  - Management commands ([`fuel/management/commands/`](fuel/management/commands/))
    - [`load_stations.py`](fuel/management/commands/load_stations.py): loads stations from the raw CSV or the geocoded export
    - [`geocode_stations.py`](fuel/management/commands/geocode_stations.py): geocodes stations and writes the export
  - Templates ([`templates/fuel/`](fuel/templates/fuel/)): [`index.html`](fuel/templates/fuel/index.html) and [`docs.html`](fuel/templates/fuel/docs.html)
  - Static files ([`static/fuel/`](fuel/static/fuel/)): [`docs.js`](fuel/static/fuel/docs.js), the Swagger UI script served by WhiteNoise. The built map app goes to `static/fuel/app/` (gitignored)
- **React map UI** ([`frontend/`](frontend/))
  - [`src/App.tsx`](frontend/src/App.tsx): page layout and plan state
  - [`src/components/`](frontend/src/components/): form with place autocomplete, results panel, Leaflet map and station popup card
  - [`src/api.ts`](frontend/src/api.ts): calls to `/api/route/` and `/api/places/`
  - [`src/format.ts`](frontend/src/format.ts): money and time formatting, search rules (unit-tested)
  - [`vite.config.ts`](frontend/vite.config.ts) and [`tsconfig.json`](frontend/tsconfig.json): build and type settings
  - [`tests/`](fuel/tests/): test suite (pytest and pytest-django)
- **Data**
  - [`data/`](data/): synthetic sample station file (`stations_sample.csv`)
  - [`scripts/`](scripts/): `make_sample_stations.py`, which regenerates the sample
- **Postman**
  - [`postman/`](postman/): Postman collection
- **Container and Cloudflare**
  - [`Dockerfile`](Dockerfile) and [`entrypoint.sh`](entrypoint.sh): container image
  - [`src/index.ts`](src/index.ts): Cloudflare Worker and Durable Object code
  - [`cloudflare.config.ts`](cloudflare.config.ts): Worker, Durable Object, container and secret configuration (read by `cf`)
  - [`vite.config.ts`](vite.config.ts): Cloudflare Vite plugin used by `cf dev` and `cf build`

## Tests

```bash
pytest
```

The suite has 369 tests, about 90% line coverage. The React app has its own unit tests (`npm run ui:test`). Routing, place search and Census calls are mocked, so the suite runs offline. The optimizer is checked against a brute-force search on 200 random instances, and 100 plans are replayed for feasibility. The live routing check needs `ORS_API_KEY`, and you can run it by starting the server and opening `/map/`.

## Code quality

| Check | Command | Tool |
|---|---|---|
| Python lint | `ruff check .` | [ruff](https://docs.astral.sh/ruff/), rules in [`pyproject.toml`](pyproject.toml) |
| Python format | `ruff format --check .` | ruff formatter (single quotes, 120 columns) |
| Python types | `mypy fuel config manage.py` | [mypy](https://mypy.readthedocs.io/) with the django-stubs plugin |
| Python tests | `pytest` | pytest, with pytest-django |
| Browser code lint | `npm run lint:js` | [ESLint](https://eslint.org/) with typescript-eslint and react-hooks rules, config in [`eslint.config.mjs`](eslint.config.mjs) |
| React app types | `npm run ui:typecheck` | `tsc` on [`frontend/`](frontend/) |
| React app tests | `npm run ui:test` | [Vitest](https://vitest.dev/) |
| Worker TypeScript | `npm run check` | `tsc --noEmit` |

Install the Python tools with `pip install -r requirements-dev.txt`, and the JavaScript tools with `npm install`.

## Container and deployment

The app runs as a container image. The entrypoint applies migrations, loads the station file, and starts gunicorn on port 8080.

Build and run locally. Pass the key at runtime. It is never written into the image:

```bash
docker build --platform linux/amd64 -t fuel-route-api .
docker run --rm -p 8080:8080 -e ORS_API_KEY=your_key -e DJANGO_SECRET_KEY=change-me fuel-route-api
```

Deploy to Cloudflare Containers with the [`cf`](https://developers.cloudflare.com/cf/) CLI. A Durable Object (`src/index.ts`) starts the container on first use, waits for it to answer, and forwards requests to it. The project is configured in `cloudflare.config.ts`:

```bash
npm install                 # installs cf, the Cloudflare Vite plugin and TypeScript
npx cf auth login           # sign in once (not needed for the dry run)
npm run deploy:dry-run      # builds the Worker and image and validates the config; no upload
npm run deploy              # cf deploy --secrets-file ./.env; needs Docker running; the first deploy can take several minutes
```

`npm run deploy` passes `./.env` as the secrets file, so put `ORS_API_KEY` and `DJANGO_SECRET_KEY` there (`.env` is gitignored). The file can be JSON or `.env` format.

Local development: `npm run dev` (`cf dev`, port 5151) reads secrets from `.dev.vars` (gitignored). Routing and place search work there, because outbound calls are intercepted by `OutboundHandler` (see `ALLOWED_HOSTS` in [`src/index.ts`](src/index.ts)). The container trusts Cloudflare's interception CA through [`entrypoint.sh`](entrypoint.sh).

Run `npm run typegen` (`cf workers types`) after changing bindings in [`cloudflare.config.ts`](cloudflare.config.ts). The generated types go to [`.cloudflare/types/`](.cloudflare/types/), which is gitignored.

The image excludes `.env`, `.dev.vars`, the venv, the Worker sources and the SQLite database (see [`.dockerignore`](.dockerignore)). It includes the real station export when that file exists on the build machine, which is how the deployed container gets real data. The image is stored in your Cloudflare account, so treat it as private.

**Station data in the container.** The entrypoint logs the file it loads (`Loading stations from ...`). Check that line in the container logs to confirm which data is in use.

## Limitations

- **Station locations are approximate.** About 91% of the placed stations use a city centre, not the actual exit. Route matching and mile markers can be off by several miles.
- **887 stations are not placed** and so are never planned. Those are often at highway exits in towns the gazetteer doesn't list.
- **Prices are a snapshot.** The CSV is a single point in time.
- **Detours assume a straight out-and-back** at the station's offset from the route. Real road access may be longer.
- **Routing depends on OpenRouteService.** The service has moved hosts before, so check `ORS_BASE_URL` if routing fails with 410 or 404.
- **Vehicle model is simple.** Constant 10 MPG, a 50-gallon tank, the truck starts full, and fuel left at the finish has no value.
