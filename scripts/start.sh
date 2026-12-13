#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
test -f frontend/dist/index.html || { echo "Run sh scripts/setup.sh first" >&2; exit 1; }
exec .venv/bin/uvicorn backend.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-3000}"
