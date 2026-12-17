"""REST API. Run with: uvicorn spendsense.api:app --reload"""
from __future__ import annotations

import os
import threading
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from spendsense import db, demo
from spendsense.ml import anomaly, categorizer, risk
from spendsense.schemas import Correction, RiskIn, Transaction, TransactionIn

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(os.environ.get("SPENDSENSE_MODEL", ROOT / "models" / "categorizer.joblib"))
DB_PATH = os.environ.get("SPENDSENSE_DB", str(ROOT / "spendsense.db"))

app = FastAPI(title="SpendSense", version="1.0.0")
_baseline_lock = threading.Lock()
_baseline_cache: dict = {"version": -1, "value": {}}
_write_version = 0  # bumped on every write so cached baselines are recomputed only when data changes


store = db.connect(os.environ.get("DATABASE_URL"), DB_PATH)
model = categorizer.load(MODEL_PATH)
CATEGORIES = sorted(model.classes_)
if demo.ENABLED:
    demo.reset(store, model, date.today())


def _mark_write() -> None:
    global _write_version
    with _baseline_lock:
        _write_version += 1


_recompute_lock = threading.Lock()


def baselines() -> dict[str, anomaly.Baseline]:
    """Per-category baselines, cached until the next write.

    Single-flight: when the cache is stale, one thread recomputes it while the others keep using
    the previous value (stale by at most one recompute), instead of every thread rescanning the table.
    """
    with _baseline_lock:
        fresh = _baseline_cache["version"] == _write_version
        value, version = _baseline_cache["value"], _write_version
    if fresh:
        return value
    if not _recompute_lock.acquire(blocking=_baseline_cache["version"] < 0):
        return value  # someone else is recomputing: serve the last good baselines
    try:
        by_cat: dict[str, list[float]] = defaultdict(list)
        for row in store.query("SELECT category, amount FROM transactions"):
            by_cat[row["category"]].append(row["amount"])
        value = anomaly.fit(by_cat)
        with _baseline_lock:
            if version >= _baseline_cache["version"]:
                _baseline_cache.update(version=version, value=value)
        return value
    finally:
        _recompute_lock.release()


def categorise(description: str) -> tuple[str, str]:
    """A user's correction for this merchant wins over the model."""
    fixed = store.query("SELECT category FROM corrections WHERE merchant_key = ?", (categorizer.clean(description),))
    if fixed:
        return fixed[0]["category"], "user"
    return str(model.predict([description])[0]), "model"


def to_out(row, base) -> Transaction:
    return Transaction(id=row["id"], date=row["date"], description=row["description"], amount=row["amount"],
                       category=row["category"], source=row["source"],
                       unusual=anomaly.is_anomaly(row["amount"], base.get(row["category"])))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "database": store.name, "demo": demo.ENABLED, "categories": CATEGORIES}


@app.post("/transactions", response_model=Transaction, status_code=201)
def add_transaction(tx: TransactionIn) -> Transaction:
    if demo.ENABLED and demo.is_full(store):
        raise HTTPException(429, "The demo is full. It resets when the server restarts.")
    category, source = categorise(tx.description)
    row = store.query("INSERT INTO transactions (date, description, amount, category, source) "
                      "VALUES (?, ?, ?, ?, ?) RETURNING *",
                      (tx.date.isoformat(), tx.description, tx.amount, category, source))[0]
    _mark_write()
    return to_out(row, baselines())


@app.get("/transactions", response_model=list[Transaction])
def list_transactions(category: str | None = None, limit: int = 100) -> list[Transaction]:
    limit = max(1, min(limit, 1000))
    if category:
        rows = store.query("SELECT * FROM transactions WHERE category = ? ORDER BY date DESC, id DESC LIMIT ?",
                           (category, limit))
    else:
        rows = store.query("SELECT * FROM transactions ORDER BY date DESC, id DESC LIMIT ?", (limit,))
    base = baselines()
    return [to_out(r, base) for r in rows]


@app.put("/transactions/{tx_id}/category", response_model=Transaction)
def correct_category(tx_id: int, fix: Correction) -> Transaction:
    """Fix one transaction's category; the fix is remembered for that merchant."""
    if fix.category not in CATEGORIES:
        raise HTTPException(422, f"category must be one of {CATEGORIES}")
    with store.transaction() as conn:  # both writes commit together or not at all
        row = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "transaction not found")
        conn.execute("INSERT INTO corrections (merchant_key, category) VALUES (?, ?) "
                     "ON CONFLICT (merchant_key) DO UPDATE SET category = excluded.category",
                     (categorizer.clean(row["description"]), fix.category))
        row = conn.execute("UPDATE transactions SET category = ?, source = 'user' WHERE id = ? RETURNING *",
                           (fix.category, tx_id)).fetchone()
    _mark_write()
    return to_out(row, baselines())


@app.get("/insights/summary")
def summary() -> dict:
    rows = store.query("SELECT category, SUM(amount) AS total, COUNT(*) AS n FROM transactions GROUP BY category "
                        "ORDER BY total DESC")
    total = sum(r["total"] for r in rows)
    return {"total": round(total, 2),
            "by_category": [{"category": r["category"], "total": round(r["total"], 2), "count": r["n"],
                             "share": round(r["total"] / total, 3) if total else 0.0} for r in rows]}


@app.get("/insights/unusual", response_model=list[Transaction])
def unusual(limit: int = 100) -> list[Transaction]:
    """Unusually high spends, newest first. Each category's cutoff is pushed into SQL, so only the
    flagged rows are read instead of scoring every transaction in Python."""
    limit = max(1, min(limit, 1000))
    base = baselines()
    if not base:
        return []
    clauses = " OR ".join("(category = ? AND amount > ?)" for _ in base)
    params: list = []
    for category, b in base.items():
        params += [category, anomaly.cutoff(b)]
    rows = store.query(f"SELECT * FROM transactions WHERE {clauses} ORDER BY date DESC, id DESC LIMIT ?",
                       (*params, limit))
    return [to_out(r, base) for r in rows]


def _as_date(value: date | str) -> date:
    """PostgreSQL returns dates as date objects, SQLite as ISO text."""
    return date.fromisoformat(value) if isinstance(value, str) else value


@app.post("/insights/cash-flow-risk")
def cash_flow_risk(body: RiskIn) -> dict:
    today = body.today or date.today()
    # Only the risk window is needed, so the index on date does the filtering.
    since = today - timedelta(days=risk.WINDOW_DAYS)
    spends = [(_as_date(r["date"]), r["amount"]) for r in store.query(
        "SELECT date, amount FROM transactions WHERE date > ? AND date <= ?", (since.isoformat(), today.isoformat()))]
    r = risk.assess(body.balance, spends, today, body.days_to_income)
    return {"daily_spend": r.daily_spend, "days_left": r.days_left, "level": r.level}


# The built React page (web/). Mounted last so it never hides an API route.
if (ROOT / "spendsense" / "static").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "spendsense" / "static", html=True), name="web")
