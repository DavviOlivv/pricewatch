"""Pydantic v2 request and response schemas."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

AlertDirection = Literal["below", "above"]

_PAIR_PATTERN = re.compile(r"^[A-Z0-9]{2,10}-[A-Z0-9]{2,10}$")


class TargetCreate(BaseModel):
    """Request payload for creating a monitored price target."""

    pair: str = Field(
        ...,
        description="Currency or asset pair in BASE-QUOTE format (e.g., USD-BRL, BTC-BRL).",
        examples=["USD-BRL", "BTC-BRL"],
    )
    target_price: Decimal = Field(
        ...,
        gt=Decimal("0"),
        description="Positive target price threshold for triggering alerts.",
        examples=["5.50"],
    )
    direction: AlertDirection = Field(
        default="below",
        description=(
            "Alert trigger condition: 'below' (price <= target) or 'above' (price >= target)."
        ),
    )

    @field_validator("pair", mode="before")
    @classmethod
    def normalize_and_validate_pair(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Pair must be a string in BASE-QUOTE format."
            raise ValueError(msg)

        normalized = value.strip().upper()
        if not _PAIR_PATTERN.match(normalized):
            msg = "Pair must follow the BASE-QUOTE format (e.g., USD-BRL or BTC-BRL)."
            raise ValueError(msg)

        base, quote = normalized.split("-", maxsplit=1)
        if base == quote:
            msg = "Base and quote currencies must be different."
            raise ValueError(msg)

        return normalized

    @field_validator("target_price")
    @classmethod
    def validate_finite_price(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            msg = "Target price must be a finite decimal number."
            raise ValueError(msg)
        return value


class TargetRead(BaseModel):
    """Response schema representing a registered monitoring target."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    pair: str
    target_price: Decimal
    direction: AlertDirection
    created_at: datetime


class PriceRecordRead(BaseModel):
    """Response schema representing a historical price snapshot."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    target_id: int
    price: Decimal
    alert_triggered: bool
    checked_at: datetime


class PriceCheckResponse(BaseModel):
    """Response schema returned after checking the current market price for a target."""

    record_id: int
    target_id: int
    pair: str
    target_price: Decimal
    direction: AlertDirection
    current_price: Decimal
    alert_triggered: bool
    checked_at: datetime


class HealthResponse(BaseModel):
    """Simple healthcheck response."""

    status: Literal["ok"] = "ok"
