"""Locust load test for SpendSense: a realistic mix of reads and writes.

Traffic mix (weights): list transactions 40, add a transaction 30,
category summary 15, cash-flow risk 10, unusual spends 5.
Run headless via bench/run.sh, or interactively: locust -f bench/locustfile.py --host http://127.0.0.1:8000
"""
import random
from datetime import date, timedelta

from locust import HttpUser, between, task

MERCHANTS = ["SWIGGY", "ZOMATO", "UBER", "OLA CABS", "AMAZON", "FLIPKART", "BIGBASKET", "BLINKIT",
             "AIRTEL", "NETFLIX", "APOLLO PHARMACY", "COURSERA", "IRCTC", "MYNTRA", "ZEPTO", "SPOTIFY"]
PREFIXES = ["UPI/", "POS ", "NEFT-", "IMPS/", "CARD ", ""]
CITIES = ["CHENNAI", "BENGALURU", "MUMBAI", "PUNE", "DELHI", ""]


def random_tx() -> dict:
    desc = " ".join(p for p in [random.choice(PREFIXES) + random.choice(MERCHANTS), random.choice(CITIES),
                                str(random.randint(100000, 999999))] if p)
    day = date(2026, 1, 1) + timedelta(days=random.randint(0, 330))
    return {"date": day.isoformat(), "description": desc, "amount": round(random.uniform(50, 5000), 2)}


class SpendSenseUser(HttpUser):
    wait_time = between(0.0, 0.05)  # near-constant pressure: measures server capacity, not think time

    @task(40)
    def list_transactions(self):
        self.client.get("/transactions?limit=50", name="GET /transactions")

    @task(30)
    def add_transaction(self):
        self.client.post("/transactions", json=random_tx(), name="POST /transactions")

    @task(15)
    def summary(self):
        self.client.get("/insights/summary", name="GET /insights/summary")

    @task(10)
    def cash_flow_risk(self):
        self.client.post("/insights/cash-flow-risk", json={"balance": 20000, "days_to_income": 12,
                                                           "today": "2026-11-30"},
                         name="POST /insights/cash-flow-risk")

    @task(5)
    def unusual(self):
        self.client.get("/insights/unusual", name="GET /insights/unusual")
