"""SQLAlchemy 2.0 ORM models for monitored targets and price history."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import DateTime, Dialect, ForeignKey, String, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship

from pricewatch.database import Base
from pricewatch.schemas import AlertDirection


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """Persist UTC timestamps and always return timezone-aware UTC datetimes."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        return _ensure_utc(value)

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        return _ensure_utc(value)


class ExactDecimal(TypeDecorator[Decimal]):
    """Store Decimal values losslessly as strings in SQLite."""

    impl = String(36)
    cache_ok = True

    def process_bind_param(
        self,
        value: Decimal | None,
        dialect: Dialect,
    ) -> str | None:
        return None if value is None else format(value, "f")

    def process_result_value(
        self,
        value: str | None,
        dialect: Dialect,
    ) -> Decimal | None:
        return None if value is None else Decimal(value)


class Target(Base):
    __tablename__ = "targets"

    id: Mapped[int] = mapped_column(primary_key=True)
    pair: Mapped[str] = mapped_column(String(24), index=True)
    target_price: Mapped[Decimal] = mapped_column(ExactDecimal())
    direction: Mapped[AlertDirection] = mapped_column(String(8), default="below")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_utcnow)

    price_records: Mapped[list["PriceRecord"]] = relationship(
        back_populates="target",
        cascade="all, delete-orphan",
    )


class PriceRecord(Base):
    __tablename__ = "price_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int] = mapped_column(
        ForeignKey("targets.id", ondelete="CASCADE"),
        index=True,
    )
    price: Mapped[Decimal] = mapped_column(ExactDecimal())
    alert_triggered: Mapped[bool] = mapped_column()
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_utcnow)

    target: Mapped[Target] = relationship(back_populates="price_records")
