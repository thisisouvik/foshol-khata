import asyncio
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import memory, orchestrator
from app.channels.telegram import deliver_due
from app.db.models import Base, ConsentScope, FollowUp
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator
from app.scheduler.followups import morning


@pytest.fixture
def farm(tmp_path, monkeypatch):
    engine = operational_engine(f"sqlite:///{(tmp_path / 'jobs.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "followup-identity-secret-only-for-tests")
    f = SimpleNamespace(
        store=store,
        user="7123456789",
        now=datetime(2026, 12, 13, 6),
        work={},
        bot=SimpleNamespace(send_message=AsyncMock()),
    )
    f.farmer = store.get_or_create_farmer("telegram", f.user)
    store.set_language(f.farmer, "en")
    store.grant_consent(f.farmer, ConsentScope.MEMORY, version="v1", language="en")
    store.complete_onboarding(f.farmer)
    monkeypatch.setattr(orchestrator, "_today", lambda: date(2026, 12, 13))
    monkeypatch.setattr(
        memory, "list_plots", lambda _: [memory.Plot("p", "Village", "North", "Rice", "2026-11-12")]
    )
    monkeypatch.setattr(memory, "list_work", lambda *_: list(f.work.values()))
    monkeypatch.setattr(memory, "save_work", lambda _, p, w: f.work.update({w.event_id: w}))
    monkeypatch.setattr(memory, "forget", lambda _: None)

    def restart():
        f.diary = DiaryOrchestrator(
            OperationalStore(engine, "followup-identity-secret-only-for-tests")
        )
        f.queue = f.diary.followups
        f.queue.clock = lambda: f.now

    f.restart = restart
    restart()
    f.send = lambda text: f.diary.handle(f.user, text=text)
    f.tap = lambda r, label: f.diary.handle(
        f.user, callback=next(b.callback for b in r.buttons if b.label == label)
    )
    f.tick = lambda: asyncio.run(deliver_due(f.bot, f.queue, asyncio.Lock()))

    def record(status="Planned"):
        when = f.tap(f.send("/work Check bunds"), status)
        preview = f.tap(when, "Today")
        f.tap(preview, "Confirm")
        assert "expired" in f.tap(preview, "Confirm").text
        return list(f.work)[-1]

    f.record = record
    try:
        yield f
    finally:
        engine.dispose()


def test_plan_restart_replay_and_outcome(farm):
    f = farm
    assert f.queue.get(f.record()) is None
    f.work.clear()
    f.tap(f.send("/reminders"), "Turn on")
    key = f.record()
    job = f.queue.get(key)
    assert f.user not in job.destination and job.due_at == morning(date(2026, 12, 14))
    f.restart()
    f.tick()
    f.bot.send_message.assert_not_awaited()
    f.now = job.due_at
    f.tick()
    f.restart()
    f.tick()
    assert f.queue.claim(job) is None
    f.bot.send_message.assert_awaited_once()
    sent = f.bot.send_message.await_args.kwargs
    assert "North" in sent["text"] and "2026-12-13" in sent["text"]
    assert sent["chat_id"] == int(f.user)
    callback = sent["reply_markup"].inline_keyboard[0][0].callback_data
    assert not f.diary.handle("93678", callback=callback).buttons
    prompt = f.diary.handle(f.user, callback=callback)
    review = f.tap(f.tap(prompt, "Yes"), "Worse")
    assert not f.work[key].done
    assert "agriculture office" in f.tap(review, "Confirm").text
    assert f.work[key].done and f.work[key].reported_on == "2026-12-14"
    f.restart()
    assert not f.diary.handle(f.user, callback=callback).buttons
    assert "Worse" in f.send("/history").text
    assert "agriculture office" in f.send("water").text
    f.now += timedelta(days=1)
    f.tick()
    f.bot.send_message.assert_awaited_once()


def test_not_yet_is_not_completion(farm):
    f = farm
    f.tap(f.send("/reminders"), "Turn on")
    key = f.record()
    f.now = f.queue.get(key).due_at
    f.tick()
    callback = (
        f.bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data
    )
    review = f.tap(f.diary.handle(f.user, callback=callback), "Not yet")
    assert not f.work[key].outcome
    f.tap(review, "Confirm")
    assert not f.work[key].done and f.work[key].outcome == "notyet"
    assert "Not done yet" in f.send("/history").text
    f.now += timedelta(days=1)
    f.tick()
    f.bot.send_message.assert_awaited_once()


def test_timeout_cannot_duplicate_first_send(farm):
    f = farm
    f.tap(f.send("/reminders"), "Turn on")
    key = f.record("Completed")
    f.now = f.queue.get(key).due_at
    f.bot.send_message.side_effect = TimeoutError
    f.tick()
    f.restart()
    f.tick()
    f.bot.send_message.assert_awaited_once()
    assert f.queue.get(key).attempts == 1


def test_quiet_hours_one_retry_then_unknown(farm):
    f = farm
    f.tap(f.send("/reminders"), "Turn on")
    key = f.record("Completed")
    f.store.set_language(f.farmer, "bn")
    f.now = datetime(2026, 12, 14, 16)
    f.tick()
    f.bot.send_message.assert_not_awaited()
    f.now = morning(date(2026, 12, 15), 8)
    f.tick()
    assert "পরিবর্তন" in f.bot.send_message.await_args.kwargs["text"]
    f.now += timedelta(hours=23)
    f.tick()
    f.bot.send_message.assert_awaited_once()
    f.now += timedelta(hours=1)
    f.tick()
    f.restart()
    f.now += timedelta(days=1)
    f.tick()
    assert f.bot.send_message.await_count == 2 and not f.work[key].outcome
    with f.queue.sessions() as db:
        row = db.get(FollowUp, key)
        assert row.state == "unknown" and row.destination is None


@pytest.mark.parametrize("choice", ["disable", "pending", "erase"])
def test_cancellation_before_delivery(farm, choice):
    f = farm
    f.tap(f.send("/reminders"), "Turn on")
    key = f.record()
    job = f.queue.get(key)
    if choice == "disable":
        f.tap(f.send("/reminders"), "Turn off")
    elif choice == "pending":
        f.store.begin_diary_deletion(f.farmer)
    else:
        f.tap(f.tap(f.send("/forget"), "Continue"), "Yes, erase everything")
    f.now = job.due_at
    f.restart()
    assert f.queue.claim(job) is None
    f.tick()
    f.bot.send_message.assert_not_awaited()
