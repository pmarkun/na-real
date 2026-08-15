set dotenv-load := true
set shell := ["bash", "-cu"]
api_port := env_var_or_default("API_PORT", "8000")

bootstrap:
    uv sync --project apps/api --all-groups
    pnpm install

db-migrate:
    mkdir -p data
    uv run --project apps/api alembic -c apps/api/alembic.ini upgrade head

sync-tse:
    uv run --project apps/api na-real sync-tse

parse-plans *ARGS:
    uv run --project apps/api na-real parse-plans {{ARGS}}

preview-plan *ARGS:
    uv run --project apps/api na-real preview-plan {{ARGS}}

preview-all:
    uv run --project apps/api na-real preview-all

release-extraction *ARGS:
    uv run --project apps/api na-real release-extraction {{ARGS}}

publish-extraction *ARGS:
    uv run --project apps/api na-real publish-extraction {{ARGS}}

approve-valid:
    uv run --project apps/api na-real approve-valid

revalidate-citations:
    uv run --project apps/api na-real revalidate-citations

repair-citations:
    uv run --project apps/api na-real repair-citations

align-topics *ARGS:
    uv run --project apps/api na-real align-topics {{ARGS}}

api:
    uv run --project apps/api uvicorn app.main:app --app-dir apps/api --reload --host 0.0.0.0 --port {{api_port}}

web:
    API_PORT={{api_port}} pnpm --dir apps/web dev --host 0.0.0.0

dev:
    trap 'kill 0' EXIT; just api & just web & wait

check:
    uv run --project apps/api ruff check apps/api
    uv run --project apps/api mypy apps/api/app
    uv run --project apps/api pytest apps/api/tests
    pnpm --dir apps/web check
    pnpm --dir apps/web test -- --run
    pnpm --dir apps/web build
    pnpm --dir apps/web e2e

smoke-gemini:
    uv run --project apps/api na-real smoke-gemini
