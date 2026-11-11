# syntax=docker/dockerfile:1
# Zwei Stufen: Die Build-Werkzeuge fuer die BSON-C-Erweiterung bleiben in der ersten Stufe zurueck.

# --- Stufe 1: Pakete bauen ---
FROM python:3.12-alpine AS builder
RUN apk add --no-cache build-base python3-dev linux-headers
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# --- Stufe 2: Laufzeit ---
FROM python:3.12-alpine
ARG VERSION=dev
LABEL org.opencontainers.image.title="polaris-engine-moodle-course-activity-over-time" \
      org.opencontainers.image.licenses="GPL-3.0-or-later" \
      org.opencontainers.image.version="${VERSION}"
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --from=builder /wheels /wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt \
 && rm -rf /wheels \
 && python -c "import sys; from bson import has_c; sys.exit(0 if has_c() else 1)"
COPY . /app
RUN adduser -D -u 10001 engine
USER engine

# Token und URL kommen als Argumente oder aus ANALYTICS_TOKEN / POLARIS_URL (setzt der Polaris-Runner).
# CMD statt ENTRYPOINT: Ein "command:" im Compose (Scheduler) oder ein Command im Runner ersetzt es vollstaendig.
CMD ["python", "main.py"]
