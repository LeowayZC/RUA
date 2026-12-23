#!/usr/bin/env bash
# First clone only. Fetch the exact gitlinks without fetching unrelated branches.
set -euo pipefail
cd "$(dirname "$0")/.."
for name in Fast-RUA PyRUA-Lean; do
  expected=$(git rev-parse "HEAD:$name")
  url=$(git config --file .gitmodules --get "submodule.$name.url")
  case "$name:$url" in
    Fast-RUA:https://github.com/roboterax/Fast-RUA.git|PyRUA-Lean:https://github.com/DAGroup-PKU/PyRUA-Lean.git) ;;
    *) echo "Review the upstream URL for $name" >&2; exit 1 ;;
  esac
  if [ -L "$name" ]; then
    echo "Refusing to modify a symlink at $name" >&2
    exit 1
  fi
  git submodule init -- "$name"
  if [ ! -e "$name/.git" ]; then
    if [ -d "$name" ] && [ -n "$(ls -A "$name")" ]; then
      echo "Refusing to overwrite $name" >&2
      exit 1
    fi
    git init -q "$name"
    git -C "$name" remote add origin "$url"
  fi
  test "$(git -C "$name" remote get-url origin)" = "$url"
  if current=$(git -C "$name" rev-parse --verify HEAD 2>/dev/null); then
    if [ "$current" != "$expected" ]; then
      echo "Existing checkout differs. Review changes before running git submodule update." >&2
      exit 1
    fi
  else
    git -C "$name" fetch --depth=1 --no-tags origin "$expected"
    git -C "$name" checkout -q --detach "$expected"
  fi
  git submodule absorbgitdirs -- "$name"
  test "$(git -C "$name" rev-parse HEAD)" = "$expected"
done
git submodule status
