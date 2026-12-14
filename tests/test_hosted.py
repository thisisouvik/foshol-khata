"""Deployment safeguards and a disposable PostgreSQL integration check."""

import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete

from app import memory
from app.config import get_settings
from app.db.models import ConsentScope, DrillEvent
from app.db.store import OperationalStore, operational_engine
from app.hosted_worker import acquire
from app.scheduler.drills import Drills
from app.scheduler.followups import FollowUps


def test_hosted_db_config(monkeypatch):
    monkeypatch.setenv("FOSHOL_HOSTED", "1")
    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./local.db")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="PostgreSQL"):
            get_settings()
        monkeypatch.setenv("DATABASE_URL", "postgresql://ep-test-pooler.example.com/db")
        with pytest.raises(RuntimeError, match="direct"):
            get_settings()
        direct = "postgresql://ep-test.example.com/db?sslmode=require"
        monkeypatch.setenv("DATABASE_URL_UNPOOLED", direct)
        assert get_settings().database_url == direct
    finally:
        get_settings.cache_clear()


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="Needs an isolated PostgreSQL DB")
def test_postgres_worker(monkeypatch):
    url = os.environ["TEST_POSTGRES_URL"]
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)
    get_settings.cache_clear()
    engine = operational_engine(url)
    store = OperationalStore(engine, "temporary-postgres-identity-secret")
    user = uuid4().hex
    event = uuid4().hex
    farmer = None
    try:
        config = Config("alembic.ini")
        command.upgrade(config, "head")
        command.upgrade(config, "head")
        command.check(config)
        with engine.connect() as owner, engine.connect() as contender:
            assert acquire(owner)
            assert not acquire(contender)
            owner.invalidate()
            assert acquire(contender)
            contender.invalidate()
        farmer = store.get_or_create_farmer("telegram", user)
        for scope in (ConsentScope.MEMORY, ConsentScope.REMINDERS):
            for _ in range(2):
                store.grant_consent(farmer, scope, version="test", language="bn")
        store.complete_onboarding(farmer)
        plot = memory.Plot("one", "গোসাবা", "উত্তর", "ধান", "2026-10-01")
        monkeypatch.setattr(memory, "list_plots", lambda _: [plot])
        work = memory.Work(event, plot.plot_id, "আল দেখা", "2026-12-13", True)
        queue = FollowUps(store)
        due = queue.schedule(farmer, "test", work)
        assert due and queue.schedule(farmer, "test", work) == due
        drills = Drills(store)
        assert drills.enroll(farmer, user, True)
        assert drills.inject(event, farmer) == 1
        assert drills.inject(event, farmer) == 0
        engine.dispose()
        assert store.find_farmer("telegram", user) == farmer
        assert queue.get(event).due_at == due
        store.begin_diary_deletion(farmer)
        store.begin_diary_deletion(farmer)
        assert not queue.get(event) and not drills.active(farmer)
    finally:
        if farmer:
            store.delete_farmer(farmer)
            with store._sessions.begin() as db:
                db.execute(delete(DrillEvent).where(DrillEvent.event_id == "host:" + event))
        engine.dispose()
        get_settings.cache_clear()
