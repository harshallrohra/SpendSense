#!/usr/bin/env bash
# One-command SpendSense benchmark. Usage: bash bench/run.sh [users] [duration] [rows]
# Example: bash bench/run.sh 50 60s 3000
# Uses SQLite, or PostgreSQL if DATABASE_URL is set (its transactions table is emptied first!).
set -euo pipefail
USERS=${1:-50}; DURATION=${2:-60s}; ROWS=${3:-3000}
cd "$(dirname "$0")/.."
pip install -q locust >/dev/null
[ -f models/categorizer.joblib ] || { python data/generate.py && python -m spendsense.ml.train; }
python bench/seed.py --db bench/bench.db --rows "$ROWS"
SPENDSENSE_DB=bench/bench.db uvicorn spendsense.api:app --port 8000 --log-level warning &
SERVER=$!; trap 'kill $SERVER 2>/dev/null' EXIT
sleep 3
locust -f bench/locustfile.py --host http://127.0.0.1:8000 --headless -u "$USERS" -r "$USERS" \
       -t "$DURATION" --csv bench/out_run --only-summary >/dev/null 2>&1 || true
python bench/summarize.py bench/out_run "$USERS" "$DURATION" "$ROWS"
