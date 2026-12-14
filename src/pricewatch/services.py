"""Domain services implementing target management, price checks, and alert evaluation."""

from decimal import Decimal
from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from pricewatch.client import QuoteFetcher
from pricewatch.models import PriceRecord, Target
from pricewatch.schemas import AlertDirection, PriceCheckResponse, TargetCreate


class TargetNotFoundError(Exception):
    """Raised when a target ID does not exist in the database."""

    def __init__(self, target_id: int) -> None:
        self.target_id = target_id
        super().__init__(f"Target with id={target_id} was not found.")


def is_alert_triggered(
    *,
    current_price: Decimal,
    target_price: Decimal,
    direction: AlertDirection,
) -> bool:
    """Evaluate whether the current price satisfies the target alert condition."""
    if direction == "below":
        return current_price <= target_price
    return current_price >= target_price


def create_target(session: Session, payload: TargetCreate) -> Target:
    """Persist a new monitored target in the database."""
    target = Target(
        pair=payload.pair,
        target_price=payload.target_price,
        direction=payload.direction,
    )
    session.add(target)
    session.commit()
    session.refresh(target)
    return target


def list_targets(session: Session) -> list[Target]:
    """Return all registered targets ordered by creation ID."""
    stmt = select(Target).order_by(Target.id.asc())
    return list(session.scalars(stmt).all())


def get_target_or_raise(session: Session, target_id: int) -> Target:
    """Fetch a target by ID or raise TargetNotFoundError."""
    target = session.get(Target, target_id)
    if target is None:
        raise TargetNotFoundError(target_id)
    return target


async def check_target_price(
    session: Session,
    quote_client: QuoteFetcher,
    target_id: int,
) -> PriceCheckResponse:
    """Fetch the live price for a target, persist a history record, and evaluate the alert."""
    target = get_target_or_raise(session, target_id)
    current_price = await quote_client.fetch_price(target.pair)

    direction = cast(AlertDirection, target.direction)
    alert_triggered = is_alert_triggered(
        current_price=current_price,
        target_price=target.target_price,
        direction=direction,
    )

    record = PriceRecord(
        target_id=target.id,
        price=current_price,
        alert_triggered=alert_triggered,
    )
    session.add(record)
    session.commit()
    session.refresh(record)

    return PriceCheckResponse(
        record_id=record.id,
        target_id=target.id,
        pair=target.pair,
        target_price=target.target_price,
        direction=direction,
        current_price=record.price,
        alert_triggered=record.alert_triggered,
        checked_at=record.checked_at,
    )


def get_target_history(session: Session, target_id: int) -> list[PriceRecord]:
    """Return all recorded price checks for a target ordered from newest to oldest."""
    get_target_or_raise(session, target_id)
    stmt = (
        select(PriceRecord)
        .where(PriceRecord.target_id == target_id)
        .order_by(PriceRecord.checked_at.desc(), PriceRecord.id.desc())
    )
    return list(session.scalars(stmt).all())
