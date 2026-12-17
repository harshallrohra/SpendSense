"""Unusual-spend detection.

A spend is judged against its own category: ₹5,000 is normal for shopping
but strange for food. For each category we keep the median and the median
absolute deviation (MAD) of past amounts and flag a new amount whose robust
z-score is above a threshold. Median/MAD are used instead of mean/std so the
anomalies themselves do not drag the baseline up.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import median

# 0.6745 makes the MAD comparable to a standard deviation for normal data.
SCALE = 0.6745


@dataclass
class Baseline:
    median: float
    mad: float


def fit(amounts_by_category: dict[str, list[float]]) -> dict[str, Baseline]:
    out = {}
    for category, amounts in amounts_by_category.items():
        if len(amounts) < 5:
            continue
        m = median(amounts)
        mad = median(abs(a - m) for a in amounts) or 1.0
        out[category] = Baseline(m, mad)
    return out


def score(amount: float, baseline: Baseline) -> float:
    """Robust z-score; only unusually high spends count, so it is one-sided."""
    return SCALE * (amount - baseline.median) / baseline.mad


THRESHOLD = 3.5


def is_anomaly(amount: float, baseline: Baseline | None, threshold: float = THRESHOLD) -> bool:
    return baseline is not None and score(amount, baseline) > threshold


def cutoff(baseline: Baseline, threshold: float = THRESHOLD) -> float:
    """The amount above which a spend is unusual (score > threshold), so the filter can run in SQL."""
    return baseline.median + threshold * baseline.mad / SCALE
