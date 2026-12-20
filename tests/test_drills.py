"""Phase 7 synthetic private chats and a fake Telegram transport."""

import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import memory
from app.channels.telegram import deliver_drills
from app.config import Settings, get_settings
from app.db.models import Base, ConsentScope
from app.db.store import OperationalStore, operational_engine
from app.main import create_app
from app.orchestrator import DiaryOrchestrator
from app.scheduler.drills import Drills


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr("app.memory.recall", lambda *_: "")
    url = f"sqlite:///{(tmp_path / 'drills.db').as_posix()}"
    secret = "synthetic-diary-testing-identity-secret"
    engine = operational_engine(url)
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, secret)
    f = SimpleNamespace(
        now=datetime(2026, 12, 14, 6),
        bot=SimpleNamespace(send_message=AsyncMock()),
        store=store,
        plots={},
        reports={},
        ids={},
    )
    f.settings = Settings(
        database_url=url, identity_hash_secret=secret, admin_token="test", demo_mode=True
    )
    monkeypatch.setattr("app.orchestrator.get_settings", lambda: f.settings)
    # The admin endpoint must check the 24-hour enrolment window on the diary's clock.
    monkeypatch.setattr("app.admin.inspector.Drills", lambda store: Drills(store, lambda: f.now))
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: f.settings
    f.client = TestClient(app)
    p = memory.Plot("a", "Gosaba", "North", "Rice", "2026-11-12")
    q = memory.Plot("b", "গোসাবা", "South", "আলু", "2026-11-14")
    outside = memory.Plot("c", "Gosaba East", "West", "Rice", None)
    for user, language, plots in (
        ("111", "en", [p, q, outside]),
        ("222", "bn", [q]),
        ("333", "en", [outside]),
        ("444", "en", [p]),
    ):
        farmer = store.get_or_create_farmer("telegram", user)
        store.grant_consent(farmer, ConsentScope.MEMORY, language=language, version="test")
        store.set_language(farmer, language)
        store.complete_onboarding(farmer)
        f.ids[user] = farmer
        f.plots[farmer] = plots
    monkeypatch.setattr(memory, "list_plots", lambda farmer: f.plots[farmer])
    monkeypatch.setattr(memory, "list_damage", lambda farmer: f.reports.get(farmer, []))
    monkeypatch.setattr(
        memory, "save_damage", lambda farmer, r: f.reports.setdefault(farmer, []).append(r)
    )

    def restart():
        f.diary = DiaryOrchestrator(store)
        f.diary.drills = Drills(store, lambda: f.now)
        f.queue = f.diary.drills

    f.restart = restart
    restart()
    f.send = lambda u, text="/drill": f.diary.handle(u, text=text)

    def tap(u, reply, label):
        assert "SIMULATED" in reply.text
        token = next(b.callback for b in reply.buttons if b.label.startswith(label))
        return f.diary.handle(u, callback=token)

    f.tap = tap
    f.tick = lambda: asyncio.run(deliver_drills(f.bot, f.queue, asyncio.Lock(), hosted=True))
    try:
        yield f
    finally:
        f.client.close()
        engine.dispose()


def test_hosted_duplicate_replay_and_dated_report(demo):
    f = demo
    for user, label in (("111", "Join hosted"), ("222", "আয়োজকের"), ("333", "Join hosted")):
        result = f.tap(user, f.send(user), label)
        assert "SIMULATED" in result.text
    assert "No matching" in result.text
    endpoint = "/admin/demo/alert?region=Gosaba&event_id=trial-1"
    headers = {"X-Admin-Token": "test"}
    assert f.client.post(endpoint).status_code == 401
    assert f.client.post("/admin/demo/alert?region=Nadia", headers=headers).status_code == 422
    assert f.client.post(endpoint, headers=headers).json()["queued"] == 2
    assert f.client.post(endpoint, headers=headers).json()["queued"] == 0
    f.tick()
    f.restart()
    f.tick()
    sent = [call.kwargs for call in f.bot.send_message.await_args_list]
    assert sorted(msg["chat_id"] for msg in sent) == [111, 222]
    assert all("SIMULATED" in m["text"] and "sachet.ndma.gov.in" in m["text"] for m in sent)
    english = next(m for m in sent if m["chat_id"] == 111)
    assert (
        "North" in english["text"]
        and "South" in english["text"]
        and "West · Rice" not in english["text"]
    )
    assert "bunds" in english["text"] and "standing water" in english["text"]
    f.now += timedelta(hours=47)
    f.tick()
    assert f.bot.send_message.await_count == 2
    f.now += timedelta(hours=1)
    f.tick()
    f.tick()
    assert f.bot.send_message.await_count == 4
    check = next(
        c.kwargs for c in f.bot.send_message.await_args_list[2:] if c.kwargs["chat_id"] == 111
    )
    assert "SIMULATED" in check["text"] and "2026-12-14" in check["text"]
    token = check["reply_markup"].inline_keyboard[0][0].callback_data
    assert not f.diary.handle("222", callback=token).buttons
    choose = f.diary.handle("111", callback=token)
    assert len(choose.buttons) == 3
    options = f.tap("111", choose, "2 · South")
    review = f.tap("111", options, "Severe")
    assert not f.reports
    review = f.tap("111", f.tap("111", review, "Change"), "Some")
    saved = f.tap("111", review, "Confirm")
    assert "SIMULATED" in saved.text
    f.tap("111", review, "Confirm")
    assert f.reports[f.ids["111"]] == [
        memory.DamageReport(token.split(":")[-1], "b", "South", "আলু", "2026-12-14", "some")
    ]
    f.restart()
    diary = f.send("111", "/diary").text
    assert "SIMULATED" in diary and "2026-12-14 · আলু · Some damage" in diary
    assert "SIMULATED" not in f.send("222", "/diary").text


def test_private_fast_forward_and_cancellation(demo):
    f = demo
    f.settings.demo_mode = False
    assert (
        f.client.post(
            "/admin/demo/alert?region=Gosaba", headers={"X-Admin-Token": "test"}
        ).status_code
        == 404
    )
    start = f.send("222")
    assert len(start.buttons) == 2
    alert = f.tap("222", start, "এখন")
    assert "মহড়া" in alert.text
    choose = f.tap("222", alert, "মহড়ায় ৪৮")
    assert "৪৮" in choose.text
    review = f.tap("222", f.tap("222", choose, "1 · South"), "ক্ষতি নেই")
    saved = f.tap("222", review, "হ্যাঁ")
    assert "SIMULATED" in saved.text and "ক্ষতি নেই" in saved.text
    assert f.reports[f.ids["222"]][0].level == "none"
    alert = f.tap("111", f.send("111"), "Start private")
    f.tap("111", alert, "Stop")
    f.now += timedelta(days=2)
    f.tick()
    f.bot.send_message.assert_not_awaited()


def test_changed_plot_and_deletion_block_delivery(demo):
    f = demo
    for u in ("111", "444"):
        f.tap(u, f.send(u), "Join hosted")
    f.queue.inject("repeat")
    f.plots[f.ids["111"]] = []
    f.store.begin_diary_deletion(f.ids["444"])
    f.tick()
    f.bot.send_message.assert_not_awaited()
    assert f.queue.active(f.ids["444"]) is None


def test_quiet_hours_and_no_delayed_duplicate(demo):
    f = demo
    f.now = datetime(2026, 12, 14, 17)
    f.tap("111", f.send("111"), "Join hosted")
    assert f.queue.inject("night") == 1
    f.tick()
    f.bot.send_message.assert_not_awaited()
    f.now = datetime(2026, 12, 15, 2, 30)
    f.tick()
    f.bot.send_message.assert_awaited_once()
    assert "2026-12-17 08:00 IST" in f.bot.send_message.await_args.kwargs["text"]
    f.now += timedelta(hours=48)
    f.tick()
    f.restart()
    f.tick()
    assert f.bot.send_message.await_count == 2


def test_forget_clears_both_spaces_and_private_timer(demo, monkeypatch):
    f = demo
    alert = f.tap("111", f.send("111"), "Start private")
    assert "SIMULATED" in alert.text
    erased = []
    monkeypatch.setattr(memory, "forget", erased.append)
    # /forget is a real account action, even when invoked from a drill.
    prompt = f.send("111", "/forget")
    for label in ("Continue", "Yes, erase everything"):
        assert "SIMULATED" not in prompt.text
        token = next(b.callback for b in prompt.buttons if b.label == label)
        prompt = f.diary.handle("111", callback=token)
    farmer = f.ids["111"]
    assert erased == ["drill_" + farmer, farmer]
    assert not f.queue.has_records(farmer)
    f.now += timedelta(hours=48)
    f.tick()
    f.bot.send_message.assert_not_awaited()
