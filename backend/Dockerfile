# Stage 1: Builder
FROM python:3.11-slim as builder

RUN apt-get update && apt-get install -y \
    build-essential libsndfile1-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-service.txt .

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Service mode only - no PyTorch/ML dependencies (~300MB vs ~1.2GB)
RUN pip install --no-cache-dir -r requirements-service.txt

# Stage 2: Runtime
FROM python:3.11-slim

RUN apt-get update && apt-get install -y libsndfile1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 appuser

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY src/ ./src/
COPY config/ ./config/

RUN mkdir -p output/transcripts output/logs output/summaries \
    && chown -R appuser:appuser /app

USER appuser

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src
ENV AUDIO_DEVICE_INDEX=0
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["python", "-m", "navi.main", "--mode", "service", "--host", "0.0.0.0", "--port", "8000"]
