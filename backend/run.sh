#!/bin/bash
# Run the backend locally (use when Docker/pip aren't in PATH)
set -e
cd "$(dirname "$0")"
mkdir -p ../data

# WeasyPrint needs Homebrew libs (Pango, Cairo) on macOS - help linker find them
if [[ "$(uname)" == "Darwin" ]]; then
  for libdir in /opt/homebrew/lib /usr/local/lib; do
    if [[ -d "$libdir" ]]; then
      export DYLD_FALLBACK_LIBRARY_PATH="${DYLD_FALLBACK_LIBRARY_PATH:+$DYLD_FALLBACK_LIBRARY_PATH:}$libdir"
    fi
  done
fi

# Prefer venv to avoid greenlet/async mismatches with system Python
if [ -f .venv/bin/python ]; then
  PYTHON=".venv/bin/python"
else
  PYTHON="python3"
fi
"$PYTHON" -m pip install -q -r requirements.txt
"$PYTHON" -m alembic upgrade head
"$PYTHON" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
