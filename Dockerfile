FROM python:3.12-slim AS builder

# Copy uv binary from the official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Enable bytecode compilation and use copy link mode for cache mount compatibility
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Copy dependency definition files first for efficient caching
COPY pyproject.toml uv.lock ./

# Install project dependencies.
# We use --no-install-project because the actual source code hasn't been copied yet.
RUN uv sync --frozen --no-install-project --no-dev


FROM python:3.12-slim

# Prevent Python from writing .pyc files, enable unbuffered logging,
# and put the virtual environment on the PATH.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Create a non-privileged group and user for running the application securely
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -m -s /bin/bash appuser && \
    mkdir -p logs && \
    chown -R appuser:appgroup /app

# Copy the virtual environment from the builder stage
COPY --from=builder --chown=appuser:appgroup /app/.venv /app/.venv

# Copy application source code and configurations
COPY --chown=appuser:appgroup app/ ./app/
COPY --chown=appuser:appgroup pyproject.toml .

# Switch to the non-privileged runtime user
USER appuser

EXPOSE 8000

# Use 'exec' to replace the shell process with the uvicorn process, allowing proper signal propagation (SIGTERM etc.)
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
