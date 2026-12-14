# Django fuel route API container image.
# Built for linux/amd64, the platform Cloudflare Containers runs.
# Secrets (ORS_API_KEY, DJANGO_SECRET_KEY) are supplied at runtime and are never baked into the image.

# Stage 1: build the React map app (frontend/) with Vite. The output lands in
# fuel/static/fuel/app/, which the Python stage copies in. Node is needed only here.
FROM node:22-slim AS ui
WORKDIR /ui
COPY package.json package-lock.json ./
# --ignore-scripts skips install hooks (such as the workerd download) that the build does not need.
RUN npm ci --ignore-scripts
COPY frontend ./frontend
RUN npm run ui:build

# Stage 2: the Python app. Slim Python base image. 3.13 is a supported release that Django 6.1 runs on.
FROM python:3.13-slim

# PYTHONDONTWRITEBYTECODE: no .pyc files in the image.
# PYTHONUNBUFFERED: logs are written immediately, so `docker logs` and `cf dev` show them live.
# DJANGO_DEBUG=0: production mode. Override only for local debugging.
# DJANGO_ALLOWED_HOSTS=*: the container is reached only through the Worker, which sets the Host header.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_DEBUG=0 \
    DJANGO_ALLOWED_HOSTS=*

WORKDIR /app

# Copy requirements first so the dependency layer is cached until requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application. .dockerignore keeps out secrets, the venv and local data.
COPY . .
# The built React app from stage 1 (WhiteNoise serves it under /static/fuel/app/).
COPY --from=ui /ui/fuel/static/fuel/app ./fuel/static/fuel/app
RUN chmod +x entrypoint.sh

# Run as a non-root user. The entrypoint writes the SQLite database and
# collected static files under /app, so that tree belongs to this user.
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser

# Port gunicorn listens on. The Worker forwards requests here.
EXPOSE 8080

# Migrate, load station data, then start gunicorn (see entrypoint.sh).
CMD ["./entrypoint.sh"]
