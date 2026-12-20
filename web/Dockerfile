# md2PDF Web - Docker Image (Railway)
#
# Stages:
#   base    - System-Bibliotheken für WeasyPrint + Python-Pakete
#   test    - führt beim Bauen die Tests aus:  docker build --target test .
#   runtime - Production-Image (letzte Stage, die Railway baut)

FROM python:3.13-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore

# WeasyPrint braucht Pango (Textsatz) und HarfBuzz-Subset (Schrift-Einbettung).
# Schriften: Liberation = Ersatz für Arial/Helvetica/Times, Noto = Ersatz für
# Georgia/Palatino, DejaVu Sans Mono = Codeblöcke, Noto Color Emoji = Emojis
# (nur Ersatz für fehlende Zeichen). Ein Wechsel ändert das PDF-Aussehen.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 \
        libpangoft2-1.0-0 \
        libharfbuzz-subset0 \
        fonts-liberation \
        fonts-dejavu-core \
        fonts-noto-core \
        fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt


FROM base AS test
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt
COPY . .
RUN python -m pytest -q


FROM base AS runtime

RUN useradd --create-home --uid 10001 app

# Nur was zur Laufzeit gebraucht wird (keine Tests, keine Doku).
COPY app.py converter.py url_fetcher.py pdf_style.css ./
COPY templates ./templates
COPY static ./static

USER app

ENV PORT=8080
EXPOSE 8080

# Gunicorn: 1 Worker reicht für Einzelnutzung/sporadische Last; weniger RAM als 2 Worker.
# 2 Threads: parallele kleine Requests (z. B. /health während längerem /export).
# max-requests: Worker nach vielen PDF-Läufen neu starten (WeasyPrint kann Speicher halten).
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120 --max-requests 200 --max-requests-jitter 50 app:app"]
