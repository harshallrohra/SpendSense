import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPENDSENSE_DB", str(tmp_path / "test.db"))
    import spendsense.api as api
    importlib.reload(api)
    return TestClient(api.app)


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
