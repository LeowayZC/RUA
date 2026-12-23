#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 scripts/check.py
python3 -m unittest discover -s codex_bridge -v
for backend in fast pyrua; do
  for env in libero robodojo; do
    python3 codex_bridge/run_case.py "$backend" "$env" --model offline-check
  done
done
