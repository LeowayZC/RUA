#!/usr/bin/env bash
# Invoked by publish.py over SSH. The only input on stdin is the three packs.
set -euo pipefail
umask 077
root=$1
expected=$2
sha=$3
[[ $root =~ ^(/[a-zA-Z0-9_-]+)+/rua_sync$ && ! -L $root ]]
for rev in "$3" "$4" "$5"; do [[ $rev =~ ^[0-9a-f]{40}$ ]]; done
mkdir -p "$root"
cd "$root"
[[ ! -L releases && ! -L .publish.lock ]]
mkdir -p releases
exec 9>>.publish.lock
flock -w 60 9
old=none
if [[ -L current ]]; then old=$(readlink current); else [[ ! -e current ]]; fi
[[ $old = "$expected" ]] || { echo "Concurrent release. Retry from main." >&2; exit 1; }
dest="releases/$sha"
[[ ! -L $dest ]]
tmp=$(mktemp -d .stage.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT

restore() {
  git init -q "$1"
  echo "$2" > "$1/.git/shallow"
  git -C "$1" index-pack --stdin < "$tmp/$3.pack" > /dev/null
  git -C "$1" checkout --quiet --detach "$2"
  git -C "$1" fsck --no-dangling
}

verify() {
  local state
  [[ $(git -C "$1" rev-parse HEAD) = "$sha" ]]
  [[ $(git -C "$1/Fast-RUA" rev-parse HEAD) = "$2" ]]
  [[ $(git -C "$1/PyRUA-Lean" rev-parse HEAD) = "$3" ]]
  state=$(git -C "$1" status --porcelain --ignore-submodules=none)
  [[ -z $state ]]
}

if [[ $old != "$dest" ]]; then
  tar -xf - -C "$tmp" 0.pack 1.pack 2.pack
  if [[ ! -e $dest ]]; then
    restore "$tmp/work" "$sha" 0
    restore "$tmp/work/Fast-RUA" "$4" 1
    restore "$tmp/work/PyRUA-Lean" "$5" 2
    git -C "$tmp/work" submodule init
    verify "$tmp/work" "$4" "$5"
    mv -T "$tmp/work" "$dest"
  fi
  verify "$dest" "$4" "$5"
  ln -s "$dest" "$tmp/current"
  mv -Tf "$tmp/current" current
fi
verify current "$4" "$5"
git -C current rev-parse HEAD
git -C current submodule status
