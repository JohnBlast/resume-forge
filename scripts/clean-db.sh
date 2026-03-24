#!/bin/bash
# Delete the SQLite database and recreate tables (requires backend to be stopped)
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
DB="$ROOT/data/resumeforge.db"

if [ -f "$DB" ]; then
  rm -f "$DB"
  echo "Removed $DB"
else
  echo "No database file found at $DB (nothing to clean)"
fi

# Recreate schema
cd backend
python3 -m alembic upgrade head
echo "Database recreated (empty)"
cd "$ROOT"
