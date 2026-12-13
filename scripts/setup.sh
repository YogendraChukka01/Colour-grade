#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
uv sync --locked --system-certs --link-mode copy
cd frontend
npm ci --no-fund --no-audit
npm run build
