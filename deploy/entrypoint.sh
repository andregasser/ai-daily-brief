#!/usr/bin/env bash
# Compose runs this file from /srv/docker. Only editorial commands need a checkout.
set -euo pipefail

# Keep existing systemd commands working during migration.
if [[ ${1:-} == bash && ${2:-} == automation/local_daily.sh ]]; then
  shift
fi
if [[ ${1:-} == automation/local_daily.sh ]]; then
  shift
  if (( $# == 0 )); then set -- --preview; fi
fi
case "${1:---local}" in
  --local|--preview|--submit|--test) ;;
  --*) echo "Usage: $0 [--local|--preview|--submit|--test] or a command" >&2; exit 2 ;;
  *) exec "$@" ;;
esac
if (( $# > 1 )); then echo "Expected one run mode" >&2; exit 2; fi

: "${BRIEF_REMOTE:?Set BRIEF_REMOTE to the AI Daily Brief repository}"
export BRIEF_STATE_DIR="${BRIEF_STATE_DIR:-$HOME/runs}"
unset OPENAI_API_KEY CODEX_API_KEY
checkout=$(mktemp -d)
trap 'rm -rf -- "$checkout"' EXIT
git clone --quiet --depth=1 --single-branch --branch main -- "$BRIEF_REMOTE" "$checkout"
cd "$checkout"
echo "AI Daily Brief main @ $(git rev-parse --short HEAD)"
if [[ ${1:-} == --test ]]; then
  python3 -m unittest discover -s tests
else
  BRIEF_FRESH_CHECKOUT="$checkout" bash automation/local_daily.sh "${1:---local}"
fi
