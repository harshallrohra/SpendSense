"""Turn Locust's CSV output into a short Markdown results table (bench/out_latest.md)."""
from __future__ import annotations

import csv
import os
import platform
import sys
from datetime import datetime
from pathlib import Path


def main(prefix: str, users: int, duration: str, rows: int) -> None:
    stats = list(csv.DictReader(open(f"{prefix}_stats.csv")))
    database = "PostgreSQL" if os.environ.get("DATABASE_URL") else "SQLite"
    lines = [
        f"# SpendSense load test ({datetime.now():%Y-%m-%d %H:%M})",
        "",
        f"- Machine: {platform.machine()}, {os.cpu_count()} CPU cores, {platform.system()} {platform.release()}",
        f"- Server: 1 Uvicorn worker, {database} with {rows} seeded transactions",
        f"- Load: {users} concurrent users, {duration}, mix = list 40 / add 30 / summary 15 / risk 10 / unusual 5",
        "",
        "| Endpoint | Requests | Failures | Req/s | p50 ms | p95 ms | p99 ms |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in stats:
        name = s["Name"] if s["Name"] != "Aggregated" else "**All requests**"
        lines.append(f"| {name} | {s['Request Count']} | {s['Failure Count']} | {float(s['Requests/s']):.1f} | "
                     f"{s['50%']} | {s['95%']} | {s['99%']} |")
    out = Path(__file__).with_name("out_latest.md")
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwritten to {out}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
