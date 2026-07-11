# ─────────────────────────────────────────────────────────────────
# Farming Assistant — Unified Docker Image (UV Multi-stage Build)
# ─────────────────────────────────────────────────────────────────
# Single-container strategy:
#   - 4 services in one image, exposed on port 8000
#   - Gunicorn + UvicornWorker (async, multi-process)
#   - --preload: model weights & Appwrite cache loaded ONCE in the
#     master process and shared via Linux Copy-on-Write across workers
# ─────────────────────────────────────────────────────────────────

# ── Stage 1: Builder (Dependency installation) ───────────────────
FROM python:3.12-slim AS builder

# Install uv from the official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Enable bytecode compilation and use copy mode
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

WORKDIR /app

# Install dependencies using cache mount
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    uv sync --frozen --no-install-project --no-dev

# ── Stage 2: Final (Runtime environment) ─────────────────────────
FROM python:3.12-slim AS final

LABEL maintainer="Farming Assistant Team"
LABEL description="Unified Farming Assistant API — 4 services in 1 container"

WORKDIR /app

# Install system dependencies required by OpenCV / Pillow / Torchvision
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Add non-root user for security best practices (required by HF Spaces + security)
RUN useradd -m -u 1000 appuser

# Copy virtual environment from builder stage
COPY --from=builder /app/.venv /app/.venv

# Copy application source code
# NOTE: The weights file mobilenetv2_plant.pth is already placed in
# app/features/plant_pathology/model_assets/ and will be copied over.
COPY --chown=appuser:appuser app /app/app

# Switch to non-root user
USER appuser

# Ensure the virtual environment is in the PATH
ENV PATH="/app/.venv/bin:$PATH"

# Expose port
EXPOSE 7860

# Production server command
# -w 4           → 4 worker processes  (tune to 2×CPU cores + 1)
# -k             → UvicornWorker for async FastAPI support
# --preload      → Load app in master before forking (CoW memory sharing)
# --timeout 120  → Generous timeout for deep learning inference (~400 ms)
# --graceful-timeout 30 → Allow in-flight requests to finish on shutdown
CMD ["gunicorn", "app.main:app", \
     "--workers", "4", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:7860", \
     "--preload", \
     "--timeout", "120", \
     "--graceful-timeout", "30", \
     "--log-level", "info"]
