from datetime import date, timedelta

from spendsense.ml import anomaly, categorizer, risk


def test_clean_drops_payment_noise():
    assert categorizer.clean("UPI/SWIGGY CHENNAI 482913") == "swiggy chennai"


def test_categoriser_learns_merchants():
    X = ["UPI/SWIGGY 1", "ZOMATO 2", "UBER 3", "OLA CABS 4"] * 5
    y = ["food", "food", "transport", "transport"] * 5
    model = categorizer.build().fit(X, y)
    assert model.predict(["POS SWIGGY BENGALURU 99"])[0] == "food"
    assert model.predict(["UBER TRIP 7"])[0] == "transport"


def test_anomaly_is_judged_per_category():
    base = anomaly.fit({"food": [200, 250, 300, 220, 280, 260], "shopping": [3000, 4000, 5000, 3500, 4500]})
    assert anomaly.is_anomaly(5000, base["food"])
    assert not anomaly.is_anomaly(5000, base["shopping"])
    assert not anomaly.is_anomaly(270, base["food"])


def test_anomaly_needs_enough_history():
    assert anomaly.fit({"food": [100, 200]}) == {}
    assert not anomaly.is_anomaly(10_000, None)


def test_cash_flow_risk_levels():
    today = date(2025, 6, 30)
    spends = [(today - timedelta(days=i), 500.0) for i in range(30)]  # ₹500/day
    assert risk.assess(3000, spends, today, days_to_income=10).level == "high"    # lasts 6 days
    assert risk.assess(6000, spends, today, days_to_income=10).level == "medium"  # lasts 12 days
    assert risk.assess(20000, spends, today, days_to_income=10).level == "low"
    assert risk.assess(1000, [], today, days_to_income=10).level == "low"
