"""Seed a fresh SpendSense database with N generated transactions for benchmarking.

Rows are categorised by the trained model and inserted straight into SQLite,
so seeding is fast and the API starts with a realistic amount of history.
Usage: python bench/seed.py --db bench/bench.db --rows 3000
"""
from __future__ import annotations

import argparse
import csv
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

    Path(args.db).unlink(missing_ok=True)
    conn = db.connect(args.db)
    picked = [rows[i % len(rows)] for i in range(args.rows)]
    cats = model.predict([r["description"] for r in picked])
    conn.executemany(
        "INSERT INTO transactions (date, description, amount, category, source) VALUES (?, ?, ?, ?, 'model')",
        [(r["date"], r["description"], float(r["amount"]), str(c)) for r, c in zip(picked, cats)],
    )
    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    print(f"seeded {n} transactions into {args.db}")


if __name__ == "__main__":
    main()
