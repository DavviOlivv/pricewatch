"""Domain services for target management, price checks, and alert evaluation."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from pricewatch.client import AwesomeAPIClient
from pricewatch.models import PriceRecord, Target
from pricewatch.schemas import AlertDirection, PriceCheckResponse, TargetCreate


class TargetNotFoundError(Exception):
    def __init__(self, target_id: int) -> None:
        self.target_id = target_id
        super().__init__(f"Target with id={target_id} was not found.")


def is_alert_triggered(
    *,
    current_price: Decimal,
    target_price: Decimal,
    direction: AlertDirection,
) -> bool:
    return current_price <= target_price if direction == "below" else current_price >= target_price


def create_target(session: Session, payload: TargetCreate) -> Target:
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
    stmt = select(Target).order_by(Target.id.asc())
    return list(session.scalars(stmt).all())


def get_target_or_raise(session: Session, target_id: int) -> Target:
    target = session.get(Target, target_id)
    if target is None:
        raise TargetNotFoundError(target_id)
    return target


async def check_target_price(
    session: Session,
    quote_client: AwesomeAPIClient,
    target_id: int,
) -> PriceCheckResponse:
    target = get_target_or_raise(session, target_id)
    current_price = await quote_client.fetch_price(target.pair)
    alert_triggered = is_alert_triggered(
        current_price=current_price,
        target_price=target.target_price,
        direction=target.direction,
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
        direction=target.direction,
        current_price=record.price,
        alert_triggered=record.alert_triggered,
        checked_at=record.checked_at,
    )


def get_target_history(session: Session, target_id: int) -> list[PriceRecord]:
    get_target_or_raise(session, target_id)
    stmt = (
        select(PriceRecord)
        .where(PriceRecord.target_id == target_id)
        .order_by(PriceRecord.checked_at.desc(), PriceRecord.id.desc())
    )
    return list(session.scalars(stmt).all())
