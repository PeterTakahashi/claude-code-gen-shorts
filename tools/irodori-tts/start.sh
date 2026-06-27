#!/usr/bin/env bash
# Start the Irodori-TTS HTTP server (port 10104, Japanese VoiceDesign backend).
#
# The server imports the `irodori_tts` package + torch, which live in the
# Irodori-TTS project's own virtualenv (not this repo's .venv). Point
# IRODORI_REPO at that checkout; defaults to a sibling directory.
set -euo pipefail

IRODORI_REPO="${IRODORI_REPO:-/Users/apple/dev/claude-code/Irodori-TTS}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PY="$IRODORI_REPO/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  echo "Irodori venv python not found at $PY" >&2
  echo "Clone https://github.com/Aratako/Irodori-TTS and run 'uv sync --extra cpu' there," >&2
  echo "or set IRODORI_REPO to the checkout path." >&2
  exit 1
fi

export IRODORI_PORT="${IRODORI_PORT:-10104}"
# irodori_tts is a local package in the repo (not pip-installed); put it on the path.
export PYTHONPATH="$IRODORI_REPO${PYTHONPATH:+:$PYTHONPATH}"
exec "$PY" "$HERE/server.py"
