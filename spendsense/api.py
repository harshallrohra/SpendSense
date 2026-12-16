"""REST API. Run with: uvicorn spendsense.api:app --reload"""
from __future__ import annotations

import os
import threading
from collections import defaultdict
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException

from spendsense import db
from spendsense.ml import anomaly, categorizer, risk
from spendsense.schemas import Correction, RiskIn, Transaction, TransactionIn

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(os.environ.get("SPENDSENSE_MODEL", ROOT / "models" / "categorizer.joblib"))
DB_PATH = os.environ.get("SPENDSENSE_DB", str(ROOT / "spendsense.db"))

app = FastAPI(title="SpendSense", version="1.0.0")
_local = threading.local()
_baseline_lock = threading.Lock()
_baseline_cache: dict = {"version": -1, "value": {}}
_write_version = 0  # bumped on every write so cached baselines are recomputed only when data changes


class _Conn:
    """One SQLite connection per worker thread (a shared connection corrupts rows under concurrency)."""

    def __getattr__(self, name):
        c = getattr(_local, "conn", None)
        if c is None:
            c = _local.conn = db.connect(DB_PATH)
        return getattr(c, name)


conn = _Conn()
model = categorizer.load(MODEL_PATH)
CATEGORIES = sorted(model.classes_)


def _mark_write() -> None:
    global _write_version
    with _baseline_lock:
        _write_version += 1


def baselines() -> dict[str, anomaly.Baseline]:
    """Per-category baselines, cached until the next write instead of rescanning the table per request."""
    with _baseline_lock:
        if _baseline_cache["version"] == _write_version:
            return _baseline_cache["value"]
        version = _write_version
    by_cat: dict[str, list[float]] = defaultdict(list)
    for row in conn.execute("SELECT category, amount FROM transactions"):
        by_cat[row["category"]].append(row["amount"])
    value = anomaly.fit(by_cat)
    with _baseline_lock:
        if version >= _baseline_cache["version"]:
            _baseline_cache.update(version=version, value=value)
    return value


def categorise(description: str) -> tuple[str, str]:
    """A user's correction for this merchant wins over the model."""
    fixed = conn.execute("SELECT category FROM corrections WHERE merchant_key = ?",
                         (categorizer.clean(description),)).fetchone()
    if fixed:
        return fixed["category"], "user"
    return str(model.predict([description])[0]), "model"


def to_out(row, base) -> Transaction:
    return Transaction(id=row["id"], date=row["date"], description=row["description"], amount=row["amount"],
                       category=row["category"], source=row["source"],
                       unusual=anomaly.is_anomaly(row["amount"], base.get(row["category"])))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "categories": CATEGORIES}


@app.post("/transactions", response_model=Transaction, status_code=201)
def add_transaction(tx: TransactionIn) -> Transaction:
    category, source = categorise(tx.description)
    cur = conn.execute("INSERT INTO transactions (date, description, amount, category, source) VALUES (?, ?, ?, ?, ?)",
                       (tx.date.isoformat(), tx.description, tx.amount, category, source))
    conn.commit()
    _mark_write()
    row = conn.execute("SELECT * FROM transactions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return to_out(row, baselines())


@app.get("/transactions", response_model=list[Transaction])
def list_transactions(category: str | None = None, limit: int = 100) -> list[Transaction]:
    limit = max(1, min(limit, 1000))
    if category:
        rows = conn.execute("SELECT * FROM transactions WHERE category = ? ORDER BY date DESC LIMIT ?", (category, limit))
    else:
        rows = conn.execute("SELECT * FROM transactions ORDER BY date DESC LIMIT ?", (limit,))
    base = baselines()
    return [to_out(r, base) for r in rows]


@app.put("/transactions/{tx_id}/category", response_model=Transaction)
def correct_category(tx_id: int, fix: Correction) -> Transaction:
    """Fix one transaction's category; the fix is remembered for that merchant."""
    if fix.category not in CATEGORIES:
        raise HTTPException(422, f"category must be one of {CATEGORIES}")
    row = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "transaction not found")
    key = categorizer.clean(row["description"])
    conn.execute("INSERT INTO corrections (merchant_key, category) VALUES (?, ?) "
                 "ON CONFLICT(merchant_key) DO UPDATE SET category = excluded.category", (key, fix.category))
    conn.execute("UPDATE transactions SET category = ?, source = 'user' WHERE id = ?", (fix.category, tx_id))
    conn.commit()
    _mark_write()
    return to_out(conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone(), baselines())


@app.get("/insights/summary")
def summary() -> dict:
    rows = conn.execute("SELECT category, SUM(amount) AS total, COUNT(*) AS n FROM transactions GROUP BY category "
                        "ORDER BY total DESC").fetchall()
    total = sum(r["total"] for r in rows)
    return {"total": round(total, 2),
            "by_category": [{"category": r["category"], "total": round(r["total"], 2), "count": r["n"],
                             "share": round(r["total"] / total, 3) if total else 0.0} for r in rows]}


@app.get("/insights/unusual", response_model=list[Transaction])
def unusual() -> list[Transaction]:
    base = baselines()
    rows = conn.execute("SELECT * FROM transactions ORDER BY date DESC")
    return [t for t in (to_out(r, base) for r in rows) if t.unusual]


@app.post("/insights/cash-flow-risk")
def cash_flow_risk(body: RiskIn) -> dict:
    today = body.today or date.today()
    spends = [(date.fromisoformat(r["date"]), r["amount"]) for r in conn.execute("SELECT date, amount FROM transactions")]
    r = risk.assess(body.balance, spends, today, body.days_to_income)
    return {"daily_spend": r.daily_spend, "days_left": r.days_left, "level": r.level}
