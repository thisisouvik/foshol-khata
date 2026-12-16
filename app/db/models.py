"""Persistent onboarding state. Plot facts belong in Geniffy."""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """Return UTC normalized for SQLite's timezone-naive DATETIME columns."""
    return datetime.now(UTC).replace(tzinfo=None)


class OnboardingState(StrEnum):
    AWAITING_CONSENT = "awaiting_consent"
    AWAITING_PLOT = "awaiting_plot"
    READY = "ready"


class ConsentScope(StrEnum):
    MEMORY = "memory"
    REMINDERS = "reminders"
    WORKER_SHARING = "worker_sharing"


class Base(DeclarativeBase):
    pass


class Farmer(Base):
    __tablename__ = "farmers"
    language: Mapped[str | None] = mapped_column(String(2))

    farmer_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    status: Mapped[OnboardingState] = mapped_column(
        Enum(
            OnboardingState,
            values_callable=lambda states: [state.value for state in states],
            name="onboarding_state",
            native_enum=False,
            create_constraint=True,
        ),
        default=OnboardingState.AWAITING_CONSENT,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class MarketPrice(Base):
    __tablename__ = "market_prices"
    series: Mapped[str] = mapped_column(String(64), primary_key=True)
    day = mapped_column(Date, primary_key=True)
    district: Mapped[str] = mapped_column(String(100))
    market: Mapped[str] = mapped_column(String(100))
    crop: Mapped[str] = mapped_column(String(100))
    variety: Mapped[str] = mapped_column(String(100))
    grade: Mapped[str] = mapped_column(String(100))
    low: Mapped[int] = mapped_column(Integer)
    high: Mapped[int] = mapped_column(Integer)
    modal: Mapped[int] = mapped_column(Integer)
    provider: Mapped[str] = mapped_column(String(16), default="ogd", server_default="ogd")


class PriceWatch(Base):
    __tablename__ = "price_watches"
    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"), primary_key=True
    )
    series: Mapped[str] = mapped_column(String(64))
    target: Mapped[int] = mapped_column(Integer)
    destination: Mapped[str] = mapped_column(String(256))
    last_day = mapped_column(Date, nullable=True)


class WarningWatch(Base):
    __tablename__ = "warning_watches"
    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"), primary_key=True
    )
    district: Mapped[str] = mapped_column(String(3))
    destination: Mapped[str] = mapped_column(String(256))
    delivered: Mapped[str] = mapped_column(String, default="[]")


class WeatherWatch(Base):
    """A row represents explicit opt-in for a single plot."""

    __tablename__ = "weather_watches"
    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"), primary_key=True
    )
    plot_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    encrypted: Mapped[str] = mapped_column(String)
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class TurnTrace(Base):
    __tablename__ = "turn_traces"
    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    details: Mapped[str] = mapped_column(String)


class Identity(Base):
    __tablename__ = "identities"

    channel: Mapped[str] = mapped_column(String(32), primary_key=True)
    channel_user_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class Consent(Base):
    __tablename__ = "consents"

    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
        primary_key=True,
    )
    scope: Mapped[ConsentScope] = mapped_column(
        Enum(
            ConsentScope,
            values_callable=lambda scopes: [scope.value for scope in scopes],
            name="consent_scope",
            native_enum=False,
            create_constraint=True,
        ),
        primary_key=True,
    )
    version: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(16))
    granted_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)


class DiaryDeletion(Base):
    """A pending deletion, kept until Geniffy and local records are erased."""

    __tablename__ = "diary_deletions"

    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
        primary_key=True,
    )


class FollowUp(Base):
    """Only routing and delivery state. The work and result stay in Geniffy."""

    __tablename__ = "followups"
    event_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"), index=True
    )
    plot_id: Mapped[str] = mapped_column(String(32))
    destination: Mapped[str | None] = mapped_column(String(256))
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    state: Mapped[str] = mapped_column(String(16), default="pending")


class DrillEvent(Base):
    __tablename__ = "drill_events"
    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime)


class CycloneDrill(Base):
    """One explicit enrolment and delivery receipt per farmer and exercise."""

    __tablename__ = "cyclone_drills"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"), index=True
    )
    event_id: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(16))
    destination: Mapped[str | None] = mapped_column(String(256))
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime)
    plots: Mapped[str] = mapped_column(String)
    __table_args__ = (UniqueConstraint("farmer_id", "event_id", name="uq_drill_delivery"),)
