# md2PDF Web - Docker Image
# Optimiert für Railway.app Deployment

FROM python:3.11-slim-bookworm

# System-Abhängigkeiten für WeasyPrint + curl für Healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libpangoft2-1.0-0 \
    libharfbuzz0b \
    libfribidi0 \
    libgdk-pixbuf2.0-0 \
    libffi-dev \
    libcairo2 \
    shared-mime-info \
    fonts-liberation \
    fonts-dejavu-core \
    fonts-noto-core \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Arbeitsverzeichnis
WORKDIR /app

# Python Dependencies zuerst (für Cache)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# App-Code kopieren
COPY . .

# Port
ENV PORT=8080
EXPOSE 8080

# Gunicorn: 1 Worker reicht für Einzelnutzung/sporadische Last; weniger RAM als 2 Worker.
# 2 Threads: parallele kleine Requests (z. B. /health während längerem /export).
# max-requests: Worker nach vielen PDF-Läufen neu starten (WeasyPrint kann Speicher halten).
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120 --max-requests 200 --max-requests-jitter 50 app:app"]
