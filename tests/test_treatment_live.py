"""Disposable paddy case with real Geniffy, simulated dates and no Telegram traffic."""

import asyncio
import os
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app import memory, orchestrator
from app.channels.telegram import deliver_due
from app.db.models import Base, ConsentScope
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator
from app.scheduler.followups import morning


@pytest.mark.skipif(
    os.getenv("RUN_GENIFFY_LIVE") != "1", reason="Disposable Geniffy treatment diary"
)
def test_treatment_rehearsal(tmp_path, monkeypatch):
    engine = operational_engine(f"sqlite:///{(tmp_path / 'treatment.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "temporary-treatment-rehearsal-secret")
    user = "111"
    key = store.get_or_create_farmer("telegram", user)
    store.set_language(key, "bn")
    for scope in (ConsentScope.MEMORY, ConsentScope.REMINDERS):
        store.grant_consent(key, scope, language="bn", version="test")
    store.complete_onboarding(key)
    day = date.today() - timedelta(days=10)
    monkeypatch.setattr(orchestrator, "_today", lambda: day)
    plot = memory.Plot(uuid4().hex, "গোসাবা", "উত্তর", "ধান", (day - timedelta(days=30)).isoformat())

    def restart():
        session = DiaryOrchestrator(store)
        session.followups.clock = lambda: morning(day)
        return session

    def send(text):
        return diary.handle(user, text=text)

    def tap(reply, label):
        return diary.handle(
            user, callback=next(b.callback for b in reply.buttons if b.label == label)
        )

    try:
        memory.save_plot(key, plot)
        diary = restart()
        first = tap(send("/treatment পাতায় দাগ"), "আজ")
        tap(tap(first, "শুধু লক্ষণ রাখব"), "হ্যাঁ, রাখুন")
        diary = restart()
        tap(send("/history"), "ব্যবস্থা যোগ করুন · 1")
        intervals = tap(send("বিশেষজ্ঞের পরামর্শ মেনেছি"), "আজ")
        tap(tap(intervals, "১০ দিন"), "হ্যাঁ, রাখুন")
        (entry,) = memory.list_work(key, plot.plot_id)
        assert entry.observation.review_days == 10 and not entry.outcome
        diary = restart()
        day += timedelta(days=10)
        transport = SimpleNamespace(send_message=AsyncMock())
        asyncio.run(deliver_due(transport, diary.followups, asyncio.Lock()))
        message = transport.send_message.await_args.kwargs
        assert "পাতায় দাগ" in message["text"] and "বিশেষজ্ঞের" in message["text"]
        prompt = diary.handle(
            user, callback=message["reply_markup"].inline_keyboard[0][0].callback_data
        )
        tap(tap(prompt, "উন্নতি হয়েছে"), "হ্যাঁ, রাখুন")
        (entry,) = memory.list_work(key, plot.plot_id)
        assert entry.outcome == "better" and entry.reported_on == day.isoformat()
        assert entry.observation.treatment == "বিশেষজ্ঞের পরামর্শ মেনেছি"
    finally:
        engine.dispose()
        memory.forget(key)
    assert not memory.list_plots(key)
