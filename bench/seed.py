"""Seed a fresh SpendSense database with N generated transactions for benchmarking.

Rows are categorised by the trained model and inserted straight into the database
(PostgreSQL if DATABASE_URL is set, otherwise SQLite),
so seeding is fast and the API starts with a realistic amount of history.
Usage: python bench/seed.py --db bench/bench.db --rows 3000
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spendsense import db  # noqa: E402
from spendsense.ml import categorizer  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "bench" / "bench.db"))
    ap.add_argument("--rows", type=int, default=3000)
    args = ap.parse_args()

    csv_path = ROOT / "data" / "transactions.csv"
    rows = list(csv.DictReader(open(csv_path)))
    if not rows:
        sys.exit(f"no rows in {csv_path}; run python data/generate.py first")
    model = categorizer.load(ROOT / "models" / "categorizer.joblib")

    url = os.environ.get("DATABASE_URL")
    if not url:
        Path(args.db).unlink(missing_ok=True)
    store = db.connect(url, args.db)
    store.query("DELETE FROM transactions RETURNING id")  # start clean on PostgreSQL too
    picked = [rows[i % len(rows)] for i in range(args.rows)]
    cats = model.predict([r["description"] for r in picked])
    store.insert_many(
        "INSERT INTO transactions (date, description, amount, category, source) VALUES (?, ?, ?, ?, 'model')",
        [(r["date"], r["description"], float(r["amount"]), str(c)) for r, c in zip(picked, cats)],
    )
    n = store.query("SELECT COUNT(*) AS n FROM transactions")[0]["n"]
    print(f"seeded {n} transactions into {store.name}")
    store.close()


if __name__ == "__main__":
    main()
