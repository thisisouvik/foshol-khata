import asyncio
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import memory, orchestrator
from app.channels.telegram import deliver_due, deliver_weather
from app.db.models import Base, ConsentScope, FollowUp
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator
from app.scheduler import weather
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
    f.rain = lambda: asyncio.run(deliver_weather(f.bot, f.diary.weather, asyncio.Lock()))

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


def request_revisit(f, result):
    f.tap(f.send("/reminders"), "Turn on")
    key = f.record("Planned" if result == "Not yet" else "Completed")
    f.now = f.queue.get(key).due_at
    f.tick()
    original = (
        f.bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data
    )
    preview = f.tap(f.diary.handle(f.user, callback=original), result)
    choice = next(b.label for b in preview.buttons if b.label.startswith("Save and ask again"))
    assert "09:00 IST" in choice
    assert "One more check-in" in f.tap(preview, choice).text
    assert "expired" in f.tap(preview, choice).text
    return key, original


@pytest.mark.parametrize(
    ("first", "days", "second"),
    [("Not yet", 2, "Better"), ("No change", 7, "No change"), ("No change", 7, "Worse")],
)
def test_requested_revisit(farm, monkeypatch, first, days, second):
    f = farm
    monkeypatch.setattr(orchestrator, "_today", lambda: f.now.date())
    key, original = request_revisit(f, first)
    job = f.queue.get(key)
    assert job.due_at == morning(date(2026, 12, 14) + timedelta(days=days))
    assert ("unfinished" if first == "Not yet" else "Compare") in f.send("/today").text
    f.restart()
    f.now = job.due_at - timedelta(minutes=1)
    f.tick()
    f.bot.send_message.assert_awaited_once()
    f.now = job.due_at
    f.tick()
    f.restart()
    f.tick()
    assert f.bot.send_message.await_count == 2
    sent = f.bot.send_message.await_args.kwargs
    assert "2026-12-14" in sent["text"] and "Check bunds" in sent["text"]
    assert "expired" in f.diary.handle(f.user, callback=original).text
    callback = sent["reply_markup"].inline_keyboard[0][0].callback_data
    choice = f.diary.handle(f.user, callback=callback)
    if first == "Not yet":
        choice = f.tap(choice, "Yes")
    review = f.tap(choice, second)
    assert not any("ask again" in b.label for b in review.buttons)
    f.tap(review, "Confirm")
    assert f.work[key].done and f.queue.get(key) is None
    assert f.work[key].previous_reported_on == "2026-12-14"
    history = f.send("/history").text
    first_label = "Not done yet" if first == "Not yet" else first
    assert f"2026-12-14 · {first_label}" in history
    assert f"{f.now.date().isoformat()} · {second}" in history
    if second == "No change":
        assert "both observations" in f.send("/today").text
    if second == "Worse":
        assert "agriculture office" in f.send("/today").text


@pytest.mark.parametrize("mode", ["disable", "expire", "erase", "complete"])
def test_revisit_stops(farm, mode):
    f = farm
    key, _ = request_revisit(f, "Not yet")
    job = f.queue.get(key)
    if mode == "disable":
        f.tap(f.send("/reminders"), "Turn off")
    elif mode == "erase":
        f.store.begin_diary_deletion(f.farmer)
    elif mode == "complete":
        f.queue.schedule(
            f.farmer,
            job.destination,
            memory.Work("new", "p", "Check bunds", "2026-12-15", True, key),
        )
    f.now = job.due_at
    f.tick()
    f.now += timedelta(days=1)
    f.tick()
    assert f.bot.send_message.await_count == (2 if mode == "expire" else 1)
    assert not f.queue.get(key)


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


@pytest.fixture
def rain_farm(farm, monkeypatch):
    f = farm
    f.diary.weather.clock = lambda: f.now
    f.calls = []

    def forecast(point, day):
        f.calls.append(point)
        return weather.Outlook(day, 65, 8)

    monkeypatch.setattr(weather, "forecast", forecast)
    f.select = lambda: f.tap(f.send("/weather"), "North · Rice · Village")
    f.pin = lambda: f.diary.weather_pin(f.user, 22.221, 88.784)
    f.enable = lambda: f.tap(f.pin(), "Enable rain alerts")
    return f


def test_rain_opt_in_and_restart(rain_farm):
    f = rain_farm
    assert "first" in f.pin().text
    assert "Open-Meteo" in f.select().text
    assert "West Bengal" in f.diary.weather_pin(f.user, 0, 0).text
    f.tap(f.pin(), "Forecast only")
    assert f.calls == [(22.2, 88.8)]
    assert not f.diary.weather.get(f.farmer, "p")
    f.select()
    assert "enabled" in f.enable().text
    row = f.diary.weather.get(f.farmer, "p")
    assert f.user not in row.encrypted and "22.2" not in row.encrypted
    f.work["tomorrow"] = memory.Work("tomorrow", "p", "Check bunds", "2026-12-14", False)
    f.rain()
    f.bot.send_message.assert_not_awaited()
    f.now = row.due_at
    f.restart()
    f.diary.weather.clock = lambda: f.now
    f.rain()
    f.rain()
    f.bot.send_message.assert_awaited_once()
    msg = f.bot.send_message.await_args.kwargs
    assert msg["chat_id"] == int(f.user)
    assert all(s in msg["text"] for s in ["North", "65%", "Check bunds", "14/12/2026"])
    assert "65%" in f.tap(f.select(), "Check saved location").text
    f.select()
    f.enable()
    f.rain()
    f.bot.send_message.assert_awaited_once()
    f.tap(f.select(), "Stop alerts for this plot")
    assert not f.diary.weather.get(f.farmer, "p")


@pytest.mark.parametrize("mode", ["off", "delete", "dry", "error", "language"])
def test_rain_delivery_boundaries(rain_farm, monkeypatch, mode):
    f = rain_farm
    f.select()
    f.enable()
    q = f.diary.weather
    f.now = q.get(f.farmer, "p").due_at
    if mode in ("off", "delete"):
        job = q.due()[0]
        assert q.reserve(job)
        if mode == "off":
            f.send("/weather off")
        else:
            f.store.begin_diary_deletion(f.farmer)
        assert not q.finish(job, date(2026, 12, 14))
        assert not q.get(f.farmer, "p")
    elif mode == "dry":
        monkeypatch.setattr(weather, "forecast", lambda p, d: weather.Outlook(d, 59, 9.9))
    elif mode == "error":

        def fail(*args):
            raise ValueError("missing data")

        monkeypatch.setattr(weather, "forecast", fail)
    else:
        f.store.set_language(f.farmer, "bn")
    f.rain()
    if mode == "language":
        assert "আগামীকাল" in f.bot.send_message.await_args.kwargs["text"]
    else:
        f.bot.send_message.assert_not_awaited()
    if mode == "error":
        assert q.get(f.farmer, "p").due_at == f.now + timedelta(minutes=15)
    if mode == "dry":
        assert q.get(f.farmer, "p").due_at == f.now + timedelta(days=1)


def test_live_forecast_contract(monkeypatch):
    payload = {
        "utc_offset_seconds": 19800,
        "daily_units": {"precipitation_probability_max": "%", "precipitation_sum": "mm"},
        "daily": {
            "time": ["2026-12-13", "2026-12-14"],
            "precipitation_probability_max": [0, 21],
            "precipitation_sum": [0, 10],
        },
    }
    monkeypatch.setattr(
        weather.httpx,
        "get",
        lambda *a, **k: SimpleNamespace(raise_for_status=lambda: None, json=lambda: payload),
    )
    point = (22.2, 88.8)
    assert weather.forecast(point, date(2026, 12, 14)).wet
    with pytest.raises(ValueError):
        weather.forecast(point, date(2026, 12, 15))
    payload["daily"]["precipitation_sum"][1] = None
    with pytest.raises(ValueError):
        weather.forecast(point, date(2026, 12, 14))
