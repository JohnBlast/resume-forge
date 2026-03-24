#!/bin/bash
# Seed test data (Jordan Ellison fictional PM persona).
# Requires backend running at http://localhost:8000
set -e
cd "$(dirname "$0")/.."
python3 scripts/seed_test_data.py
