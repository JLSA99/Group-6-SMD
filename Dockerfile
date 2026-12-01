# Image of the Shopping Detective API.
# Shared job: containers and configuration (Blas G.).

FROM python:3.12-slim

# uv installs the dependencies from uv.lock (same versions as on our laptops).
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv

WORKDIR /code
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

# 1. Dependencies first: Docker reuses this layer while they do not change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 2. Then the application code.
COPY app ./app

ENV PATH="/code/.venv/bin:$PATH"
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
