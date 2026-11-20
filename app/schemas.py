"""Request and response models."""

from __future__ import annotations

import datetime as dt
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ExpenseIn(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount_cents: int = Field(gt=0, le=100_000_000, description="Amount in cents, e.g. 1250 = 12.50")
    category: str = Field(min_length=1, max_length=40)
    spent_on: dt.date

    @field_validator("category")
    @classmethod
    def normalise_category(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("description cannot be blank")
        return cleaned


class ExpensePatch(BaseModel):
    description: Optional[str] = Field(default=None, min_length=1, max_length=200)
    amount_cents: Optional[int] = Field(default=None, gt=0, le=100_000_000)
    category: Optional[str] = Field(default=None, min_length=1, max_length=40)
    spent_on: Optional[dt.date] = None


class Expense(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    description: str
    amount_cents: int
    category: str
    spent_on: dt.date
    created_at: str
    updated_at: str


class ExpensePage(BaseModel):
    items: List[Expense]
    total: int
    limit: int
    offset: int


class CategoryTotal(BaseModel):
    category: str
    total_cents: int
    count: int


class MonthTotal(BaseModel):
    month: str
    total_cents: int


class Summary(BaseModel):
    total_cents: int
    count: int
    by_category: List[CategoryTotal]
    by_month: List[MonthTotal]
