from __future__ import annotations

from datetime import date as Date

from pydantic import BaseModel, Field


class TransactionIn(BaseModel):
    date: Date
    description: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0, le=10_000_000, description="Spend in INR")


class Transaction(TransactionIn):
    id: int
    category: str
    source: str
    unusual: bool


class Correction(BaseModel):
    category: str = Field(min_length=1, max_length=40)


class RiskIn(BaseModel):
    balance: float = Field(ge=0)
    days_to_income: int = Field(gt=0, le=62)
    today: Date | None = None
