# syntax=docker/dockerfile:1
# Backend de SignReady. Mismo esquema que FactuMov: imagen de uv, dependencias en una capa
# aparte para que un cambio de código no reinstale nada.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    SIGNREADY_JOBS_DIR=/var/lib/signready

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000

# Un solo worker: los .zip viven en disco y cualquier worker los encontraría, pero con una
# oficina usándolo no hace falta más, y así la RAM de la VM queda para Balance360 y FactuMov.
CMD ["uvicorn", "signready.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
