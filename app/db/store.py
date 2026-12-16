"""Transactional access to identities, scoped consent, and onboarding progress."""

import hmac
import re
from base64 import urlsafe_b64encode
from hashlib import sha256
from uuid import uuid4

from cryptography.fernet import Fernet
from sqlalchemy import Engine, create_engine, delete, event, or_, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db.models import (
    Consent,
    ConsentScope,
    CycloneDrill,
    DiaryDeletion,
    Farmer,
    FollowUp,
    Identity,
    OnboardingState,
    PriceWatch,
    WarningWatch,
    WeatherWatch,
    utc_now,
)


def operational_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    if url.get_backend_name() in ("postgres", "postgresql"):
        return create_engine(
            url.set(drivername="postgresql+psycopg"),
            pool_pre_ping=True,
            pool_size=3,
            max_overflow=2,
            connect_args={"connect_timeout": 10, "prepare_threshold": None},
        )
    if url.get_backend_name() != "sqlite":
        raise ValueError("Use SQLite or PostgreSQL for the operational store")
    engine = create_engine(url)

    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


class OperationalStore:
    def __init__(self, engine: Engine, identity_secret: str) -> None:
        if len(identity_secret.encode()) < 32:
            raise ValueError(
                "Set IDENTITY_HASH_SECRET to a stable random secret of at least 32 bytes"
            )
        self._identity_secret = identity_secret.encode()
        self.insert = postgres_insert if engine.dialect.name == "postgresql" else sqlite_insert
        self._sessions = sessionmaker(engine)
        self.delivery_cipher = Fernet(
            urlsafe_b64encode(
                hmac.digest(self._identity_secret, b"foshol-khata:telegram-delivery:v1", "sha256")
            )
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> "OperationalStore":
        return cls(
            operational_engine(settings.database_url),
            settings.identity_hash_secret.get_secret_value(),
        )

    def _identity_key(self, channel: str, channel_user_id: str) -> tuple[str, str]:
        channel = channel.strip().lower()
        channel_user_id = channel_user_id.strip()
        if not re.fullmatch(r"[a-z0-9_-]{1,32}", channel) or not channel_user_id:
            raise ValueError("A channel and channel user ID are required")
        digest = hmac.new(
            self._identity_secret,
            f"{channel}\0{channel_user_id}".encode(),
            sha256,
        ).hexdigest()
        return channel, digest

    def find_farmer(self, channel: str, channel_user_id: str) -> str | None:
        with self._sessions() as session:
            identity = session.get(Identity, self._identity_key(channel, channel_user_id))
            return identity.farmer_id if identity is not None else None

    def get_or_create_farmer(self, channel: str, channel_user_id: str) -> str:
        """Resolve a channel identity without storing its raw identifier."""
        existing = self.find_farmer(channel, channel_user_id)
        if existing is not None:
            return existing

        channel, digest = self._identity_key(channel, channel_user_id)
        farmer_id = str(uuid4())
        try:
            with self._sessions.begin() as session:
                session.add(Farmer(farmer_id=farmer_id))
                session.flush()
                session.add(
                    Identity(channel=channel, channel_user_hash=digest, farmer_id=farmer_id)
                )
        except IntegrityError:
            # Another request may have already created this channel identity.
            with self._sessions() as session:
                identity = session.get(Identity, (channel, digest))
                if identity is not None:
                    return identity.farmer_id
            raise
        return farmer_id

    def grant_consent(
        self,
        farmer_id: str,
        scope: ConsentScope,
        *,
        version: str,
        language: str,
    ) -> None:
        """Record the latest consent for one scope and start plot onboarding when allowed."""
        if not 1 <= len(version.strip()) <= 32 or not 1 <= len(language.strip()) <= 16:
            raise ValueError("A valid consent version and language are required")
        grant = self.insert(Consent).values(
            farmer_id=farmer_id,
            scope=scope,
            version=version.strip(),
            language=language.strip(),
            granted_at=utc_now(),
        )
        with self._sessions.begin() as session:
            session.execute(
                grant.on_conflict_do_update(
                    index_elements=[Consent.farmer_id, Consent.scope],
                    set_={
                        "version": grant.excluded.version,
                        "language": grant.excluded.language,
                        "granted_at": grant.excluded.granted_at,
                        "revoked_at": None,
                    },
                    where=or_(
                        Consent.revoked_at.is_not(None),
                        Consent.version != grant.excluded.version,
                        Consent.language != grant.excluded.language,
                    ),
                )
            )
            if scope == ConsentScope.MEMORY:
                session.execute(
                    update(Farmer)
                    .where(
                        Farmer.farmer_id == farmer_id,
                        Farmer.status == OnboardingState.AWAITING_CONSENT,
                    )
                    .values(status=OnboardingState.AWAITING_PLOT)
                )

    def has_consent(self, farmer_id: str, scope: ConsentScope) -> bool:
        with self._sessions() as session:
            consent = session.get(Consent, (farmer_id, scope))
            return consent is not None and consent.revoked_at is None

    def revoke_consent(self, farmer_id: str, scope: ConsentScope) -> None:
        with self._sessions.begin() as session:
            if scope == ConsentScope.MEMORY:
                session.execute(delete(PriceWatch).where(PriceWatch.farmer_id == farmer_id))
            if scope in (ConsentScope.MEMORY, ConsentScope.REMINDERS):
                session.execute(delete(FollowUp).where(FollowUp.farmer_id == farmer_id))
            session.execute(
                update(Consent)
                .where(
                    Consent.farmer_id == farmer_id,
                    Consent.scope == scope,
                    Consent.revoked_at.is_(None),
                )
                .values(revoked_at=utc_now())
            )
            if scope == ConsentScope.MEMORY:
                session.execute(
                    update(CycloneDrill)
                    .where(CycloneDrill.farmer_id == farmer_id)
                    .values(state="cancelled", destination=None)
                )
                session.execute(
                    update(Farmer)
                    .where(Farmer.farmer_id == farmer_id)
                    .values(status=OnboardingState.AWAITING_CONSENT)
                )

    def language(self, farmer_id: str) -> str | None:
        with self._sessions() as session:
            return session.scalar(select(Farmer.language).where(Farmer.farmer_id == farmer_id))

    def set_language(self, farmer_id: str, language: str) -> None:
        if language not in ("bn", "en"):
            raise ValueError("Unknown language")
        with self._sessions.begin() as session:
            session.execute(
                update(Farmer).where(Farmer.farmer_id == farmer_id).values(language=language)
            )

    def onboarding_state(self, farmer_id: str) -> OnboardingState | None:
        with self._sessions() as session:
            farmer = session.get(Farmer, farmer_id)
            return farmer.status if farmer is not None else None

    def complete_onboarding(self, farmer_id: str) -> None:
        """Mark onboarding complete after the confirmed plot has been saved."""
        with self._sessions.begin() as session:
            result = session.execute(
                update(Farmer)
                .where(
                    Farmer.farmer_id == farmer_id,
                    Farmer.status.in_([OnboardingState.AWAITING_PLOT, OnboardingState.READY]),
                )
                .values(status=OnboardingState.READY)
            )
            if result.rowcount == 0:
                raise ValueError("Farmer identification and memory consent are required")

    def delete_farmer(self, farmer_id: str) -> None:
        """Remove the local farmer and associated identities and consents."""
        with self._sessions.begin() as session:
            session.execute(delete(Farmer).where(Farmer.farmer_id == farmer_id))

    def begin_diary_deletion(self, farmer_id: str) -> None:
        with self._sessions.begin() as session:
            session.execute(delete(WeatherWatch).where(WeatherWatch.farmer_id == farmer_id))
            session.execute(delete(WarningWatch).where(WarningWatch.farmer_id == farmer_id))
            session.execute(delete(PriceWatch).where(PriceWatch.farmer_id == farmer_id))
            session.execute(
                update(CycloneDrill)
                .where(CycloneDrill.farmer_id == farmer_id)
                .values(state="cancelled", destination=None)
            )
            session.execute(delete(FollowUp).where(FollowUp.farmer_id == farmer_id))
            session.execute(
                self.insert(DiaryDeletion).values(farmer_id=farmer_id).on_conflict_do_nothing()
            )

    def diary_deletion_pending(self, farmer_id: str) -> bool:
        with self._sessions() as session:
            return session.get(DiaryDeletion, farmer_id) is not None
