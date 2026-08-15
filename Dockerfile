FROM node:22-bookworm-slim AS web-build

RUN corepack enable && corepack prepare pnpm@10.14.0 --activate
WORKDIR /build
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/package.json
RUN pnpm install --frozen-lockfile
COPY apps/web apps/web
RUN pnpm --dir apps/web build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/apps/api/.venv/bin:$PATH"
WORKDIR /app

COPY apps/api/pyproject.toml apps/api/uv.lock apps/api/
RUN uv sync --project apps/api --frozen --no-dev --no-install-project
COPY apps/api apps/api
RUN uv sync --project apps/api --frozen --no-dev
COPY --from=web-build /build/apps/web/dist apps/web/dist
COPY deploy/entrypoint.sh /app/deploy/entrypoint.sh
RUN chmod +x /app/deploy/entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/app/deploy/entrypoint.sh"]
