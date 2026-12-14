#!/bin/sh
# One-command install. Creates a local environment and a starter config.
set -eu
cd "$(dirname "$0")"

if command -v uv >/dev/null 2>&1; then
  uv venv --python python3 .venv
  uv pip install --python .venv/bin/python -r requirements.txt
elif python3 -m venv .venv; then
  .venv/bin/pip install -r requirements.txt
else
  echo "Need either uv, or python3-venv (Debian: apt install python3-venv)." >&2
  exit 1
fi

if [ ! -f config.yaml ]; then
  cp config.example.yaml config.yaml
fi

echo "Installed."
echo "Edit config.yaml, then start with:"
echo "  .venv/bin/python -m purpose_board"
