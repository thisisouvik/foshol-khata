"""Exercise the first migration and the onboarding repository on a disposable database."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Consent, ConsentScope, Farmer, Identity, OnboardingState
from app.db.store import OperationalStore, operational_engine


@pytest.fixture
def migrated_database(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'ops.sqlite').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        command.upgrade(config, "head")
        command.check(config)
        yield url, config
    finally:
        get_settings.cache_clear()


def test_onboarding_persists_and_forgetting_removes_only_target(migrated_database) -> None:
    url, _ = migrated_database
    engine = operational_engine(url)
    secret = "local-test-key-never-used-outside-this-test"
    store = OperationalStore(engine, secret)
    farmer = store.get_or_create_farmer("telegram", "123456789")
    other = store.get_or_create_farmer("telegram", "234567890")
    assert UUID(farmer).version == 4
    assert farmer != other
    assert store.onboarding_state(farmer) == OnboardingState.AWAITING_CONSENT
    with pytest.raises(ValueError, match="memory consent"):
        store.complete_onboarding(farmer)
    store.grant_consent(farmer, ConsentScope.MEMORY, version="v1", language="bn")
    assert store.onboarding_state(farmer) == OnboardingState.AWAITING_PLOT
    store.complete_onboarding(farmer)
    assert store.has_consent(farmer, ConsentScope.MEMORY)
    assert not store.has_consent(farmer, ConsentScope.REMINDERS)
    engine.dispose()

    engine = operational_engine(url)
    try:
        restarted = OperationalStore(engine, secret)
        assert restarted.get_or_create_farmer("Telegram", "123456789") == farmer
        assert restarted.onboarding_state(farmer) == OnboardingState.READY
        with Session(engine) as session:
            digest = session.scalar(
                select(Identity.channel_user_hash).where(
                    Identity.farmer_id == farmer,
                )
            )
            assert len(digest) == 64 and "123456789" not in digest
            granted_at = session.get(Consent, (farmer, ConsentScope.MEMORY)).granted_at
        restarted.grant_consent(farmer, ConsentScope.MEMORY, version="v1", language="bn")
        with Session(engine) as session:
            assert session.get(Consent, (farmer, ConsentScope.MEMORY)).granted_at == granted_at
        restarted.revoke_consent(farmer, ConsentScope.MEMORY)
        assert restarted.onboarding_state(farmer) == OnboardingState.AWAITING_CONSENT
        assert not restarted.has_consent(farmer, ConsentScope.MEMORY)
        restarted.grant_consent(farmer, ConsentScope.MEMORY, version="v2", language="bn")
        assert restarted.has_consent(farmer, ConsentScope.MEMORY)
        assert restarted.onboarding_state(farmer) == OnboardingState.AWAITING_PLOT
        restarted.delete_farmer(farmer)
        restarted.delete_farmer(farmer)
        assert restarted.onboarding_state(farmer) is None
        assert restarted.get_or_create_farmer("telegram", "234567890") == other
        assert restarted.get_or_create_farmer("telegram", "123456789") != farmer
        with Session(engine) as session:
            assert session.get(Consent, (farmer, ConsentScope.MEMORY)) is None
    finally:
        engine.dispose()


def test_concurrent_first_messages_share_an_identity(migrated_database) -> None:
    url, _ = migrated_database
    engine = operational_engine(url)
    try:
        store = OperationalStore(engine, "local-test-key-never-used-outside-this-test")
        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(lambda _: store.get_or_create_farmer("telegram", "99"), range(16)))
        assert len(set(ids)) == 1
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(Farmer)) == 1
    finally:
        engine.dispose()


def test_first_migration_can_be_reapplied(migrated_database) -> None:
    url, config = migrated_database
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    engine = operational_engine(url)
    try:
        assert {"farmers", "identities", "consents"}.issubset(inspect(engine).get_table_names())
    finally:
        engine.dispose()
