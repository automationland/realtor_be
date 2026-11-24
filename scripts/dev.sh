#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
C="docker compose -f deploy/docker-compose.yml --env-file deploy/.env"
REMOTE="${REMOTE:-tritai-chatbot}"
REMOTE_DIR="${REMOTE_DIR:-realtor-ai}"

case "${1:-help}" in
  env)
    [ -f deploy/.env ] || { cp deploy/.env.example deploy/.env; sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" deploy/.env; chmod 600 deploy/.env; }
    mkdir -p import ;;
  build) $C build ;;
  up) $C up -d db api ;;
  down) $C down ;;
  migrate) $C run --rm --no-deps worker alembic upgrade head ;;
  revision) shift; docker run --rm --user "$(id -u)" --network realtor-ai_default --env-file deploy/.env \
      -e DATABASE_URL="postgresql+psycopg://realtor:$(grep ^POSTGRES_PASSWORD= deploy/.env | cut -d= -f2)@db:5432/realtor" \
      -v "$PWD":/src -w /src realtor-ai:latest alembic revision --autogenerate -m "$*" ;;
  test) $C run --rm --no-deps -e RUFF_CACHE_DIR=/tmp/ruff worker sh -c "ruff check app tests && python -m pytest -q -p no:cacheprovider" ;;
  fmt) docker run --rm --user "$(id -u)" -e RUFF_CACHE_DIR=/tmp/ruff -v "$PWD":/src -w /src realtor-ai:latest \
      sh -c "ruff check --fix app tests migrations/env.py; ruff format app tests migrations/env.py" ;;
  cli) shift; $C run --rm worker python -m app.interfaces.cli "$@" ;;
  logs) $C logs -f --tail=100 api ;;
  deploy)
    rsync -az --delete --exclude .git --exclude legacy --exclude __pycache__ --exclude deploy/.env \
      --exclude deploy/secrets --exclude import ./ "$REMOTE:$REMOTE_DIR/"
    ssh "$REMOTE" "cd $REMOTE_DIR && scripts/dev.sh env && DEV=1 scripts/dev.sh build && scripts/dev.sh up && scripts/dev.sh migrate && scripts/dev.sh test" ;;
  *) echo "usage: scripts/dev.sh env|build|up|down|migrate|revision <msg>|test|fmt|cli <args>|logs|deploy" ;;
esac
