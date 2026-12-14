"""Fresh Telegram-style exercise. Only the Geniffy transport is live."""

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import memory, orchestrator
from app.channels.telegram import deliver_due
from app.db.models import Base
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator


@pytest.mark.skipif(
    os.environ.get("RUN_GENIFFY_LIVE") != "1", reason="Disposable Geniffy rehearsal"
)
def test_rehearsal(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'demo.db').as_posix()}"
    secret = "local-rehearsal-only-test-identity-secret"
    engine = operational_engine(url)
    Base.metadata.create_all(engine)
    user = "111"
    store = OperationalStore(engine, secret)
    diary = DiaryOrchestrator(store)
    # A single simulated clock keeps advice, work and the drill in chronological order.
    clock = datetime(2026, 12, 13, 6)
    monkeypatch.setattr(orchestrator, "_today", lambda: clock.date())
    diary.followups.clock = lambda: clock
    transcript = []

    def record(action, reply):
        transcript.append([action, reply.text])
        return reply

    def send(text):
        return record(text, diary.handle(user, text=text))

    def tap(reply, label):
        button = next(b for b in reply.buttons if b.label.startswith(label))
        return record(button.label, diary.handle(user, callback=button.callback))

    prompt = tap(send("/start website"), "বাংলা")
    key = store.find_farmer("telegram", user)
    erased = False
    drill = False
    try:
        tap(prompt, "হ্যাঁ, রাজি")
        for field in ("গোসাবা", "উত্তর", "ধান"):
            send(field)
        tap(send("০৫/১১/২০২৪"), "হ্যাঁ, খাতায়")
        tap(send("/reminders"), "চালু করুন")
        review = tap(tap(send("/work আল দেখা"), "করব"), "আজ")
        tap(review, "হ্যাঁ, রাখুন")
        engine.dispose()
        engine = operational_engine(url)
        store = OperationalStore(engine, secret)
        diary = DiaryOrchestrator(store)
        assert "উত্তর" in send("/diary").text
        assert "আল দেখা" in send("/history").text
        (plot,) = memory.list_plots(key)
        (work,) = memory.list_work(key, plot.plot_id)
        due = diary.followups.get(work.event_id).due_at
        clock = due
        diary.followups.clock = lambda: clock
        diary.drills.clock = lambda: clock
        transport = SimpleNamespace(send_message=AsyncMock())
        asyncio.run(deliver_due(transport, diary.followups, asyncio.Lock()))
        sent = transport.send_message.await_args.kwargs
        transcript.append(["Reminder", sent["text"]])
        assert work.day in sent["text"] and "আল দেখা" in sent["text"]
        prompt = diary.handle(
            user, callback=sent["reply_markup"].inline_keyboard[0][0].callback_data
        )
        review = tap(tap(prompt, "হ্যাঁ"), "উন্নতি")
        tap(review, "হ্যাঁ, রাখুন")
        assert "উন্নতি" in send("আজ কী দেখব?").text
        alert = tap(send("/drill"), "এখন মহড়া")
        assert "SIMULATED" in alert.text
        choose = tap(alert, "মহড়ায় ৪৮")
        review = tap(tap(choose, "1 · উত্তর"), "কিছু ক্ষতি")
        drill = True
        tap(review, "হ্যাঁ, রাখুন")
        book = send("/diary")
        assert "SIMULATED" in book.text and "কিছু ক্ষতি" in book.text
        tap(tap(book, "সংশোধন · উত্তর"), "ফসল")
        tap(send("আলু"), "হ্যাঁ, খাতায়")
        assert "wbiwd.gov.in" in send("আজ কী দেখব?").text
        assert "মুছে গেছে" in tap(tap(send("/forget"), "এগিয়ে যান"), "হ্যাঁ, সব মুছুন").text
        erased = True
        assert store.find_farmer("telegram", user) is None
        assert not memory.list_damage(key) and not memory.list_plots(key)
        if os.getenv("EXPORT_DEMO_TRANSCRIPT") == "1":
            path = Path("eval_runs/rehearsal.json")
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf8")
    finally:
        engine.dispose()
        if not erased:
            try:
                if drill:
                    memory.forget("drill_" + key)
            finally:
                memory.forget(key)
