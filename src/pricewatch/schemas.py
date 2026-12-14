"""Pydantic v2 request and response schemas."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

type AlertDirection = Literal["below", "above"]

_PAIR_PATTERN = re.compile(r"^[A-Z0-9]{2,10}-[A-Z0-9]{2,10}$")


class _ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TargetCreate(BaseModel):
    pair: str = Field(
        ...,
        description="Currency or asset pair in BASE-QUOTE format (e.g., USD-BRL, BTC-BRL).",
        examples=["USD-BRL", "BTC-BRL"],
    )
    target_price: Decimal = Field(
        ...,
        gt=Decimal("0"),
        allow_inf_nan=False,
        description="Positive target price threshold for triggering alerts.",
        examples=["5.50"],
    )
    direction: AlertDirection = Field(
        default="below",
        description=(
            "Alert trigger condition: 'below' (price <= target) or 'above' (price >= target)."
        ),
    )

    @field_validator("pair")
    @classmethod
    def normalize_and_validate_pair(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not _PAIR_PATTERN.match(normalized):
            raise ValueError("Pair must follow the BASE-QUOTE format (e.g., USD-BRL or BTC-BRL).")

        base, quote = normalized.split("-", maxsplit=1)
        if base == quote:
            raise ValueError("Base and quote currencies must be different.")

        return normalized


class TargetRead(_ORMModel):
    id: int
    pair: str
    target_price: Decimal
    direction: AlertDirection
    created_at: datetime


class PriceRecordRead(_ORMModel):
    id: int
    target_id: int
    price: Decimal
    alert_triggered: bool
    checked_at: datetime


class PriceCheckResponse(BaseModel):
    record_id: int
    target_id: int
    pair: str
    target_price: Decimal
    direction: AlertDirection
    current_price: Decimal
    alert_triggered: bool
    checked_at: datetime
