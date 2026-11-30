"""Generate a synthetic but realistic bank-transaction dataset.

Real bank statements are private, so SpendSense trains on generated data:
merchant descriptions are drawn per category with noise (reference numbers,
city names, payment-rail prefixes) so the categoriser has to learn from the
words rather than an exact string match. A few unusually large spends are
injected so anomaly detection has something to find.
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

MERCHANTS: dict[str, list[str]] = {
    "food": ["SWIGGY", "ZOMATO", "DOMINOS PIZZA", "STARBUCKS", "CHAAYOS", "BURGER KING", "MCDONALDS", "HALDIRAMS"],
    "groceries": ["BIGBASKET", "BLINKIT", "ZEPTO", "DMART", "RELIANCE FRESH", "MORE SUPERMARKET", "JIOMART"],
    "transport": ["UBER", "OLA CABS", "RAPIDO", "IRCTC", "INDIAN OIL", "HP PETROL PUMP", "NAMMA METRO", "REDBUS"],
    "shopping": ["AMAZON", "FLIPKART", "MYNTRA", "AJIO", "NYKAA", "DECATHLON", "CROMA"],
    "bills": ["AIRTEL", "JIO PREPAID", "BESCOM", "TATA POWER", "ACT FIBERNET", "BSNL", "GAS BILL"],
    "entertainment": ["NETFLIX", "SPOTIFY", "BOOKMYSHOW", "PVR CINEMAS", "HOTSTAR", "STEAM"],
    "health": ["APOLLO PHARMACY", "PHARMEASY", "1MG", "PRACTO", "CULT FIT", "MEDPLUS"],
    "education": ["COURSERA", "UDEMY", "SRM FEES", "LEETCODE", "BOOKS AND CO", "UNACADEMY"],
}
# Typical amount range (INR) for each category.
AMOUNTS: dict[str, tuple[int, int]] = {
    "food": (80, 900), "groceries": (150, 3000), "transport": (40, 1500), "shopping": (300, 6000),
    "bills": (199, 2500), "entertainment": (99, 900), "health": (100, 2500), "education": (199, 8000),
}
PREFIXES = ["UPI/", "POS ", "NEFT-", "IMPS/", "CARD ", ""]
CITIES = ["CHENNAI", "BENGALURU", "MUMBAI", "PUNE", "DELHI", "HYDERABAD", ""]


def describe(merchant: str, rng: random.Random) -> str:
    ref = rng.randint(100000, 999999)
    parts = [rng.choice(PREFIXES) + merchant, rng.choice(CITIES), str(ref)]
    return " ".join(p for p in parts if p)


def generate(n: int = 3000, seed: int = 42, anomaly_rate: float = 0.01) -> list[dict]:
    rng = random.Random(seed)
    start = date(2025, 1, 1)
    rows = []
    for i in range(n):
        category = rng.choice(list(MERCHANTS))
        lo, hi = AMOUNTS[category]
        amount = round(rng.uniform(lo, hi), 2)
        is_anomaly = rng.random() < anomaly_rate
        if is_anomaly:
            amount = round(hi * rng.uniform(4, 10), 2)
        merchant = rng.choice(MERCHANTS[category])
        rows.append({
            "id": i + 1,
            "date": (start + timedelta(days=rng.randint(0, 364))).isoformat(),
            "description": describe(merchant, rng),
            "merchant": merchant,
            "amount": amount,
            "category": category,
            "is_anomaly": int(is_anomaly),
        })
    rows.sort(key=lambda r: r["date"])
    return rows


def main() -> None:
    out = Path(__file__).parent / "transactions.csv"
    rows = generate()
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
