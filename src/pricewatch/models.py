"""SQLAlchemy 2.0 ORM models for monitored targets and price check history."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Dialect, ForeignKey, String, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship

from pricewatch.database import Base


def _utcnow() -> datetime:
    """Return the current UTC timezone-aware timestamp."""
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """Persist timestamps in UTC and always return timezone-aware UTC datetimes."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class ExactDecimal(TypeDecorator[Decimal]):
    """Store Decimal values losslessly as strings in SQLite."""

    impl = String(36)
    cache_ok = True

    def process_bind_param(
        self,
        value: Decimal | None,
        dialect: Dialect,
    ) -> str | None:
        if value is None:
            return None
        return format(value, "f")

    def process_result_value(
        self,
        value: str | None,
        dialect: Dialect,
    ) -> Decimal | None:
        if value is None:
            return None
        return Decimal(value)


class Target(Base):
    """Monitored asset/currency pair with a target price alert threshold."""

    __tablename__ = "targets"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pair: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    target_price: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), default="below", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_utcnow, nullable=False)

    price_records: Mapped[list["PriceRecord"]] = relationship(
        back_populates="target",
        cascade="all, delete-orphan",
        order_by="desc(PriceRecord.checked_at), desc(PriceRecord.id)",
    )


class PriceRecord(Base):
    """Historical price snapshot collected for a monitored target."""

    __tablename__ = "price_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    target_id: Mapped[int] = mapped_column(
        ForeignKey("targets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    price: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    alert_triggered: Mapped[bool] = mapped_column(Boolean, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_utcnow, nullable=False)

    target: Mapped[Target] = relationship(back_populates="price_records")
