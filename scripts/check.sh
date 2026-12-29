#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
if [[ $# -gt 1 || ( $# -eq 1 && "${1:-}" != "--vision" ) ]]; then
  echo "Usage: bash scripts/check.sh [--vision]" >&2
  exit 2
fi
python3 scripts/check.py
python3 -I -B scripts/check_fast_arx5.py Fast-RUA
for suite in codex_bridge experiments/{atomic_libero,atomic_robotwin,bimanual_observation,fast27_real,fast9_libero_pro,hardware_libero_pro,tabletop}; do
  python3 -m unittest discover -s "$suite" -v
done
if [[ "${1:-}" == "--vision" ]]; then
  python3 -B scripts/check_fast_arx5.py Fast-RUA --angles
  for suite in experiments/{cube_sim,real2sim_rgb,tabletop_rgb}; do
    python3 -m unittest discover -s "$suite" -v
  done
fi
for backend in fast pyrua; do
  for env in libero robodojo; do
    python3 codex_bridge/run_case.py "$backend" "$env" --model offline-check
  done
done
