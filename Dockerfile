# ── Stage 1: base ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

# Prevent .pyc files and enable stdout flushing
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# ── Stage 2: builder ───────────────────────────────────────────────────────
FROM base AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --upgrade pip \
    && pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Stage 3: runtime ───────────────────────────────────────────────────────
FROM base AS runtime

# Copy installed packages from builder stage
COPY --from=builder /install /usr/local

# Create a non-root user
RUN groupadd --gid 1001 appgroup \
    && useradd --uid 1001 --gid appgroup --shell /bin/bash --create-home appuser

# Create runtime directories with correct ownership
RUN mkdir -p /app/data /app/logs && chown -R appuser:appgroup /app

# Copy application source
COPY --chown=appuser:appgroup . /app

USER appuser

# Flask dashboard + WebSocket server
EXPOSE 5000 8765

# Health check via the Flask endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" \
    || exit 1

CMD ["python", "main.py"]
