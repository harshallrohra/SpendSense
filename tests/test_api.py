import importlib
import os
from datetime import date

import pytest
from fastapi.testclient import TestClient


PG_URL = os.environ.get("TEST_DATABASE_URL")  # set in CI, so every API test runs on both databases


@pytest.fixture(params=["sqlite", "postgresql"])
def client(request, tmp_path, monkeypatch):
    monkeypatch.setenv("SPENDSENSE_DB", str(tmp_path / "test.db"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    if request.param == "postgresql":
        if not PG_URL:
            pytest.skip("TEST_DATABASE_URL is not set")
        monkeypatch.setenv("DATABASE_URL", PG_URL)
    import spendsense.api as api
    importlib.reload(api)
    assert api.store.name == request.param
    if request.param == "postgresql":
        with api.store.transaction() as conn:
            conn.execute("TRUNCATE transactions, corrections RESTART IDENTITY")
    yield TestClient(api.app)
    api.store.close()


def add(client, desc, amount, day="2025-06-01"):
    r = client.post("/transactions", json={"date": day, "description": desc, "amount": amount})
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_new_transaction_is_categorised(client):
    assert add(client, "UPI/SWIGGY CHENNAI 123456", 350)["category"] == "food"


def test_rejects_bad_input(client):
    assert client.post("/transactions", json={"date": "2025-06-01", "description": "X", "amount": -5}).status_code == 422
    assert client.post("/transactions", json={"date": "not-a-date", "description": "X", "amount": 5}).status_code == 422


def test_correction_is_remembered_for_the_merchant(client):
    tx = add(client, "POS NEWCAFE CHENNAI 111", 300)
    fixed = client.put(f"/transactions/{tx['id']}/category", json={"category": "food"}).json()
    assert fixed["category"] == "food" and fixed["source"] == "user"
    again = add(client, "POS NEWCAFE CHENNAI 222", 250)
    assert again["category"] == "food" and again["source"] == "user"


def test_correction_validates(client):
    assert client.put("/transactions/999/category", json={"category": "food"}).status_code == 404
    tx = add(client, "SWIGGY 1", 200)
    assert client.put(f"/transactions/{tx['id']}/category", json={"category": "rockets"}).status_code == 422


def test_unusual_spend_is_flagged(client):
    for amount in [200, 250, 300, 220, 280, 260]:
        add(client, "SWIGGY 1", amount)
    big = add(client, "SWIGGY 9", 6000)
    assert big["unusual"]
    assert [t["id"] for t in client.get("/insights/unusual").json()] == [big["id"]]


def test_summary_and_risk(client):
    add(client, "SWIGGY 1", 300, "2025-06-10")
    add(client, "UBER 2", 700, "2025-06-20")
    s = client.get("/insights/summary").json()
    assert s["total"] == 1000.0 and {c["category"] for c in s["by_category"]} == {"food", "transport"}
    r = client.post("/insights/cash-flow-risk", json={"balance": 100, "days_to_income": 20, "today": "2025-06-30"}).json()
    assert r["level"] == "high"


def test_unusual_matches_python_scoring_and_respects_limit(client):
    for amount in [200, 250, 300, 220, 280, 260, 240]:
        add(client, "SWIGGY 1", amount)
    for amount in [100, 120, 110, 90, 130, 105]:
        add(client, "UBER 2", amount)
    big = [add(client, "SWIGGY 9", 5000 + i, f"2025-06-0{i + 2}") for i in range(3)]
    add(client, "UBER 7", 2000)
    every = client.get("/transactions?limit=1000").json()
    expected = {t["id"] for t in every if t["unusual"]}
    got = client.get("/insights/unusual").json()
    assert {t["id"] for t in got} == expected and len(expected) == 4
    assert all(t["unusual"] for t in got)
    assert len(client.get("/insights/unusual?limit=2").json()) == 2


def test_risk_only_counts_the_last_30_days(client):
    add(client, "UBER 1", 9000, "2025-01-01")          # far outside the window: must be ignored
    add(client, "SWIGGY 1", 300, "2025-06-10")
    add(client, "UBER 2", 600, "2025-06-25")
    r = client.post("/insights/cash-flow-risk", json={"balance": 3000, "days_to_income": 5, "today": "2025-06-30"}).json()
    assert r["daily_spend"] == 30.0 and r["days_left"] == 100.0 and r["level"] == "low"


def test_failed_correction_leaves_nothing_behind(client):
    import spendsense.api as api
    with pytest.raises(RuntimeError):
        with api.store.transaction() as conn:
            conn.execute("INSERT INTO corrections (merchant_key, category) VALUES (?, ?)", ("newcafe", "food"))
            raise RuntimeError("crash between the two writes")
    assert api.store.query("SELECT * FROM corrections") == []


def test_demo_reset_and_limit(client, monkeypatch):
    import spendsense.api as api
    from spendsense import demo
    add(client, "SWIGGY 1", 300)
    demo.reset(api.store, api.model, date(2026, 12, 17), n=50)
    rows = client.get("/transactions?limit=1000").json()
    assert len(rows) == 50 and all("2026-10-19" <= r["date"] <= "2026-12-17" for r in rows)
    monkeypatch.setattr(demo, "ENABLED", True)
    monkeypatch.setattr(demo, "MAX_ROWS", 51)
    add(client, "SWIGGY 1", 300)
    r = client.post("/transactions", json={"date": "2026-12-17", "description": "SWIGGY 2", "amount": 5})
    assert r.status_code == 429
