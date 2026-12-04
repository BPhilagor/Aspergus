# Backend image: FastAPI served by uvicorn, dependencies installed with uv.
FROM python:3.13.5-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /uvx /bin/

ARG APP_UID=10001
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependency layer first, so it is cached when only the source changes.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app

RUN useradd --system --uid "${APP_UID}" --no-create-home app \
    && mkdir -p /data/uploads \
    && chown -R app /data
USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
