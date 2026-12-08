# Keep the uv executable and dependency installation out of the runtime image.
FROM ghcr.io/astral-sh/uv:0.12.23 AS uv-bin

FROM python:3.12.16-slim-bookworm AS dependencies
COPY --from=uv-bin /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.12.16-slim-bookworm AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    DASHBOARD_DATA_FILE=/app/data/service-usage.json

WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --home-dir /app app

COPY --from=dependencies --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app app ./app
# Source data remains owned by root and is not exposed through a writable volume.
COPY data/service-usage.json ./data/service-usage.json

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/health', timeout=2)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
