"""Public demo mode (SPENDSENSE_DEMO=1): start from generated spends and cap how many can be added."""
from __future__ import annotations

import os
import random
from datetime import date, timedelta

from data.generate import generate

ENABLED = os.environ.get("SPENDSENSE_DEMO") == "1"
MAX_ROWS = 2000


def reset(store, model, today: date, n: int = 200, days: int = 60) -> None:
    """Replace everything with n generated spends from the last `days` days."""
    rng = random.Random(7)
    spends = rng.sample(generate(), n)
    categories = model.predict([s["description"] for s in spends])
    rows = [((today - timedelta(days=rng.randrange(days))).isoformat(), s["description"], s["amount"], str(c))
            for s, c in zip(spends, categories)]
    with store.transaction() as conn:
        conn.execute("DELETE FROM transactions")
        conn.execute("DELETE FROM corrections")
    store.insert_many("INSERT INTO transactions (date, description, amount, category, source) "
                      "VALUES (?, ?, ?, ?, 'model')", rows)


def is_full(store) -> bool:
    return store.query("SELECT COUNT(*) AS n FROM transactions")[0]["n"] >= MAX_ROWS
