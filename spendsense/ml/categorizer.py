"""Transaction categoriser: TF-IDF over the cleaned description + logistic regression.

Descriptions carry noise that says nothing about the category (UPI/POS
prefixes, reference numbers, city names), so they are cleaned first. Word and
character n-grams are combined, so a merchant spelled slightly differently
("OLA CABS" vs "OLACABS") still lands near the right category.
"""
from __future__ import annotations

import re
from pathlib import Path

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

NOISE = re.compile(r"\b(upi|pos|neft|imps|card)\b|[/\-]|\d+")


def clean(description: str) -> str:
    return re.sub(r"\s+", " ", NOISE.sub(" ", description.lower())).strip()


def build() -> Pipeline:
    features = FeatureUnion([
        ("words", TfidfVectorizer(preprocessor=clean, ngram_range=(1, 2))),
        ("chars", TfidfVectorizer(preprocessor=clean, analyzer="char_wb", ngram_range=(3, 5))),
    ])
    return Pipeline([("features", features), ("clf", LogisticRegression(max_iter=1000))])


def save(model: Pipeline, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)


def load(path: Path) -> Pipeline:
    return joblib.load(path)
