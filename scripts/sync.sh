#!/usr/bin/env bash
# Update only a clean main branch. No stash, reset or automatic merge.
set -eu
cd "$(dirname "$0")/.."
if [ "$(git branch --show-current)" != main ] || [ -n "$(git status --porcelain)" ]; then
  echo "Commit local changes and switch to a clean main branch first." >&2
  exit 1
fi
git pull --ff-only origin main
git submodule sync
git submodule update --init
git submodule status
