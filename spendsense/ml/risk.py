"""Cash-flow risk: will the balance run low before the next income?

Projects the balance forward with the average daily spend of the last
`window_days` and reports how many days it lasts. Deliberately simple and
explainable: the point is an early warning, not a forecast to the rupee.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


WINDOW_DAYS = 30


@dataclass
class Risk:
    daily_spend: float
    days_left: float | None
    level: str  # "low", "medium" or "high"


def assess(balance: float, spends: list[tuple[date, float]], today: date, days_to_income: int,
           window_days: int = WINDOW_DAYS) -> Risk:
    since = today - timedelta(days=window_days)
    recent = sum(amount for day, amount in spends if since < day <= today)
    daily = recent / window_days
    if daily <= 0:
        return Risk(0.0, None, "low")
    days_left = balance / daily
    if days_left < days_to_income:
        level = "high"
    elif days_left < days_to_income * 1.5:
        level = "medium"
    else:
        level = "low"
    return Risk(round(daily, 2), round(days_left, 1), level)
