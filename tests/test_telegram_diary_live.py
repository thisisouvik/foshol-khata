"""Opt-in Phase 3 acceptance using local synthetic turns and a disposable Geniffy space."""

import os
from dataclasses import replace
from uuid import uuid4

import pytest

from app import memory
from app.db.models import Base
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator


@pytest.mark.skipif(
    os.environ.get("RUN_GENIFFY_LIVE") != "1",
    reason="Live Geniffy test is opt-in",
)
def test_bengali_diary_against_geniffy(tmp_path):
    engine = operational_engine(f"sqlite:///{(tmp_path / 'live.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "temporary-identity-secret-for-the-acceptance-run")
    user = "synthetic-" + uuid4().hex
    diary = DiaryOrchestrator(store, channel="test")
    farmer_id = store.get_or_create_farmer("test", user)
    erased = False

    def choose(reply, label):
        button = next(button for button in reply.buttons if button.label == label)
        return diary.handle(user, callback=button.callback)

    try:
        greeting = choose(diary.handle(user, text="/start"), "বাংলা")
        choose(greeting, "না, এখন নয়")
        assert memory.list_plots(farmer_id) == []
        choose(choose(diary.handle(user, text="/start"), "বাংলা"), "হ্যাঁ, রাজি")
        for field in ("নমুনা গ্রাম", "নমুনা জমি", "ধান"):
            diary.handle(user, text=field)
        preview = diary.handle(user, text="১২/১১/২০২৪")
        assert memory.list_plots(farmer_id) == []
        assert "খাতায় রাখা" in choose(preview, "হ্যাঁ, খাতায় রাখুন").text
        assert "মেয়াদ শেষ" in choose(preview, "হ্যাঁ, খাতায় রাখুন").text

        diary = DiaryOrchestrator(store, channel="test")
        (stored,) = memory.list_plots(farmer_id)
        assert stored.crop == "ধান" and stored.sowing_date == "2024-11-12"
        book = diary.handle(user, text="/diary")
        choose(choose(book, "সংশোধন · নমুনা জমি"), "ফসল")
        preview = diary.handle(user, text="আলু")
        assert "খাতায় রাখা" in choose(preview, "হ্যাঁ, খাতায় রাখুন").text
        (updated,) = memory.list_plots(farmer_id)
        assert updated.plot_id == stored.plot_id and updated.crop == "আলু"
        choose(diary.handle(user, text="/work আল দেখা"), "করব")
        preview = diary.handle(user, text="/cancel")
        assert memory.list_work(farmer_id, stored.plot_id) == []
        date_prompt = choose(diary.handle(user, text="/work আল দেখা"), "করব")
        review = choose(date_prompt, "আজ")
        assert "রাখা হয়েছে" in choose(review, "হ্যাঁ, রাখুন").text
        assert "মেয়াদ শেষ" in choose(review, "হ্যাঁ, রাখুন").text
        diary = DiaryOrchestrator(store, channel="test")
        answer = diary.handle(user, text="আজ কী দেখব?")
        assert "wbiwd.gov.in" in answer.text and "আল দেখা" in answer.text
        history = diary.handle(user, text="/history")
        assert "পরিকল্পনা" in history.text
        review = choose(choose(history, "কাজ শেষ হয়েছে · 1"), "আজ")
        assert "রাখা হয়েছে" in choose(review, "হ্যাঁ, রাখুন").text
        (done,) = memory.list_work(farmer_id, stored.plot_id)
        assert done.done and done.note == "আল দেখা"
        report = replace(done, outcome="better", reported_on=done.day)
        memory.save_work(farmer_id, updated, report)
        memory.save_work(farmer_id, updated, report)
        assert memory.list_work(farmer_id, stored.plot_id) == [report]
        diary = DiaryOrchestrator(store, channel="test")
        assert "উন্নতি" in diary.handle(user, text="/history").text
        first = diary.handle(user, text="/forget")
        last = choose(first, "এগিয়ে যান")
        assert "মুছে গেছে" in choose(last, "হ্যাঁ, সব মুছুন").text
        erased = True
        assert store.find_farmer("test", user) is None
        assert memory.list_plots(farmer_id) == []
        # A retry after a lost deletion response may reach a space already erased.
        memory.forget(farmer_id)
    finally:
        try:
            if not erased:
                memory.forget(farmer_id)
        finally:
            engine.dispose()


@pytest.mark.skipif(os.environ.get("RUN_GENIFFY_LIVE") != "1", reason="Live Geniffy is opt-in")
def test_isolated_simulation_reports():
    farmer = uuid4().hex
    report = memory.DamageReport(uuid4().hex, uuid4().hex, "মাঠ", "ধান", "2026-12-14", "some")
    try:
        assert memory.list_damage(farmer) == []
        memory.save_damage(farmer, report)
        memory.save_damage(farmer, report)
        assert memory.list_damage(farmer) == [report]
        assert memory.list_plots(farmer) == []
    finally:
        memory.forget("drill_" + farmer)
    assert memory.list_damage(farmer) == []
