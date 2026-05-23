FROM debian:13-slim AS builder

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements-app.txt requirements-export.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    python3 -m venv /opt/app-venv && \
    # CPU-only torch (без nvidia/cuda пакетов ~2-3GB)
    /opt/app-venv/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch==2.12.0+cpu && \
    /opt/app-venv/bin/pip install --retries 10 -r requirements-app.txt && \
    if [ "$EXPORT_ONNX" = "true" ]; then \
        /opt/app-venv/bin/pip install --retries 10 -r requirements-export.txt; \
    fi

FROM debian:13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 libpq5 curl ca-certificates dumb-init \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash appuser

WORKDIR /app

COPY --from=builder /opt/app-venv/lib/python3.13/site-packages /usr/local/lib/python3.13/dist-packages
COPY --from=builder /opt/app-venv/bin/ /usr/local/bin/
RUN sed -i '1s|^#!/opt/app-venv/bin/python3$|#!/usr/bin/env python3|' /usr/local/bin/*
COPY --chown=appuser:appuser . .

ARG EXPORT_ONNX=false
RUN if [ "$EXPORT_ONNX" = "true" ]; then \
        python3 tools/export_onnx.py --check-existing && \
        chown -R appuser:appuser /app/models; \
    fi

USER appuser

RUN mkdir -p /home/appuser/.cache/huggingface && \
    chown -R appuser:appuser /home/appuser/.cache/huggingface && \
    chmod -R 755 /home/appuser/.cache/huggingface

EXPOSE 8000

ENTRYPOINT ["/usr/bin/dumb-init", "--"]
CMD ["python3", "-m", "uvicorn", "app.core.main:app", "--host", "0.0.0.0", "--port", "8000"]