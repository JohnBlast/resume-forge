#!/bin/bash
set -e
mkdir -p /app/data /app/data/models
cd /app && alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
