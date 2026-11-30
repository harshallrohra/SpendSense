"""Train the categoriser on data/transactions.csv and report held-out accuracy."""
from __future__ import annotations

import csv
from pathlib import Path

from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split

from spendsense.ml import categorizer

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "models" / "categorizer.joblib"


def main() -> None:
    with (ROOT / "data" / "transactions.csv").open() as f:
        rows = list(csv.DictReader(f))
    X = [r["description"] for r in rows]
    y = [r["category"] for r in rows]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=0, stratify=y)
    model = categorizer.build().fit(X_train, y_train)
    print(classification_report(y_test, model.predict(X_test), digits=3))

    # Harder test: whole merchants the model never saw (one per category).
    # This is the number that matters for a new shop on a real statement.
    held = {}
    for r in rows:
        held.setdefault(r["category"], r["merchant"])
    unseen = set(held.values())
    tr = [r for r in rows if r["merchant"] not in unseen]
    te = [r for r in rows if r["merchant"] in unseen]
    m2 = categorizer.build().fit([r["description"] for r in tr], [r["category"] for r in tr])
    acc = sum(p == r["category"] for p, r in zip(m2.predict([r["description"] for r in te]), te)) / len(te)
    print(f"accuracy on unseen merchants ({', '.join(sorted(unseen))}): {acc:.3f}")
    categorizer.save(categorizer.build().fit(X, y), MODEL_PATH)
    print(f"saved {MODEL_PATH}")


if __name__ == "__main__":
    main()
