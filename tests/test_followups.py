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
    monkeypatch.setattr("app.memory.recall", lambda *_: "")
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
    assert msg["text"].endswith("Review tomorrow’s plan tonight in /history.")
    assert "/today" not in msg["text"]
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


@pytest.mark.parametrize(
    "bad", ["/typo", "/unknown@FosholKhatabot", "   ", "x" * 61, "\x00", "\u200b", "North\u202e"]
)
def test_unexpected_input_does_not_advance_plot(farm, bad):
    farm.send("/plot")
    farm.send(bad)
    assert "plot" in farm.send("Gosaba").text.lower()
    farm.send("North")
    farm.send("Rice")
    assert "Gosaba" in farm.send("01/03/2024").text


def test_low_data_details_are_private_and_session_only(farm):
    f = farm
    other = "99887766"
    second = f.store.get_or_create_farmer("telegram", other)
    f.store.set_language(second, "en")
    f.store.grant_consent(second, ConsentScope.MEMORY, language="en", version="test")
    f.send("/lowdata")
    short = f.send("/today")
    token = next(b.callback for b in short.buttons if b.label == "Show details")
    assert "expired" in f.diary.handle(other, callback=token).text
    assert "https://" in f.diary.handle(other, text="/today").text
    assert "112" in f.send("I feel sick").text
    assert "expired" in f.diary.handle(f.user, callback=token).text
    short = f.send("/today")
    f.restart()
    assert "expired" in f.tap(short, "Show details").text
    assert "https://" in f.send("/today").text


def test_interleaved_farmers_and_memory_retry(farm, monkeypatch):
    f = farm
    other = "99887766"
    second = f.store.get_or_create_farmer("telegram", other)
    f.store.set_language(second, "en")
    f.store.grant_consent(second, ConsentScope.MEMORY, language="en", version="test")
    attempts = []
    saved = {}

    def save(key, plot):
        attempts.append((key, plot.plot_id))
        if len(attempts) == 1:
            raise memory.MemoryProviderError("save", status=503)
        saved[key] = plot

    monkeypatch.setattr(memory, "save_plot", save)
    monkeypatch.setattr(memory, "list_plots", lambda key: [saved[key]] if key in saved else [])
    for first_text, second_text in zip(
        ("/plot", "Gosaba", "North", "Rice", "01/03/2024"),
        ("/plot", "Kalyani", "South", "Potato", "02/03/2024"),
        strict=True,
    ):
        first = f.send(first_text)
        last = f.diary.handle(other, text=second_text)
    button = next(b.callback for b in first.buttons if b.label == "Yes, save to diary")
    assert "expired" in f.diary.handle(other, callback=button).text
    assert not attempts
    assert "try again" in f.tap(first, "Yes, save to diary").text
    assert not saved
    f.tap(first, "Yes, save to diary")
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert "expired" in f.diary.handle(f.user, callback=button).text
    f.diary.handle(
        other, callback=next(b.callback for b in last.buttons if b.label == "Yes, save to diary")
    )
    assert saved[f.farmer].name == "North" and saved[second].name == "South"
    f.restart()
    north = f.send("/diary").text
    assert "North" in north and "South" not in north
    south = f.diary.handle(other, text="/diary").text
    assert "South" in south and "North" not in south


@pytest.mark.parametrize(("chance", "mm", "wet"), [(59, 9.99, False), (60, 0, True), (0, 10, True)])
def test_exact_rain_thresholds(chance, mm, wet):
    assert weather.Outlook(date(2026, 12, 14), chance, mm).wet is wet


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("time", "2026-12-14"),
        ("time", ["2026-12-14", "2026-12-14"]),
        ("precipitation_probability_max", [True]),
        ("precipitation_sum", [float("nan")]),
        ("precipitation_sum", [10**400]),
        ("precipitation_sum", [-1]),
        ("precipitation_probability_max", [101]),
        ("precipitation_sum", [1, 2]),
    ],
)
def test_malformed_forecast(monkeypatch, field, value):
    daily = {
        "time": ["2026-12-14"],
        "precipitation_probability_max": [60],
        "precipitation_sum": [10],
    }
    daily[field] = value
    data = {
        "utc_offset_seconds": 19800,
        "daily": daily,
        "daily_units": {"precipitation_sum": "mm", "precipitation_probability_max": "%"},
    }
    monkeypatch.setattr(
        weather.httpx,
        "get",
        lambda *a, **kw: SimpleNamespace(raise_for_status=lambda: None, json=lambda: data),
    )
    with pytest.raises(ValueError):
        weather.forecast((22.2, 88.8), date(2026, 12, 14))


def test_concurrent_weather_claims(rain_farm):
    f = rain_farm
    f.select()
    f.enable()
    q = f.diary.weather
    f.now = q.get(f.farmer, "p").due_at

    f.calls.clear()  # Exclude the preview requested during setup.

    async def race():
        lock = asyncio.Lock()
        await asyncio.gather(*(deliver_weather(f.bot, q, lock) for _ in range(3)))

    asyncio.run(race())
    f.bot.send_message.assert_awaited_once()
    assert len(f.calls) == 1


def test_concurrent_identity_creation(farm):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    barrier = Barrier(4)

    def register(_):
        barrier.wait(timeout=5)
        return farm.store.get_or_create_farmer("telegram", "778899")

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(register, range(4)))
    assert len(set(ids)) == 1 and ids[0] != farm.farmer


def test_bengali_plot_with_joiner(farm):
    farm.send("/plot")
    farm.send("গোসাবা")
    farm.send("উত্তর\u200cপাড়া")
    farm.send("ধান")
    assert "উত্তর\u200cপাড়া" in farm.send("০১/০৩/২০২৪").text


def test_weather_recovers_after_memory_failure(rain_farm, monkeypatch):
    f = rain_farm
    f.select()
    f.enable()
    q = f.diary.weather
    f.now = q.get(f.farmer, "p").due_at

    def unavailable(_):
        raise memory.MemoryProviderError("read", status=503)

    with monkeypatch.context() as patch:
        patch.setattr(memory, "list_plots", unavailable)
        f.rain()
    f.bot.send_message.assert_not_awaited()
    f.now += timedelta(minutes=15)
    f.rain()
    f.rain()
    f.bot.send_message.assert_awaited_once()


def treatment_review(f):
    f.send("/treatment Brown leaf spots")
    choice = f.send("12/12/2026")
    f.tap(choice, "Yes, record treatment")
    return f.tap(f.send("Followed KVK advice"), "Today")


@pytest.mark.parametrize(
    ("result", "code", "step"),
    [
        ("Better", "better", "tomorrow"),
        ("No change", "same", "KVK today"),
        ("Worse", "worse", "KVK today"),
    ],
)
def test_treatment_day_ten(farm, result, code, step):
    f = farm
    f.tap(f.send("/reminders"), "Turn on")
    preview = f.tap(treatment_review(f), "10 days")
    assert "23/12/2026 09:00" in preview.text and not f.work
    f.tap(preview, "Confirm")
    assert "expired" in f.tap(preview, "Confirm").text
    (key,) = f.work
    assert f.work[key].observation == memory.Observation(
        "2026-12-12", "Rice", "Followed KVK advice", 10
    )
    due = morning(date(2026, 12, 23))
    assert f.queue.get(key).due_at == due
    f.restart()
    f.now = due - timedelta(seconds=1)
    f.tick()
    f.bot.send_message.assert_not_awaited()
    f.now = due
    f.tick()
    f.tick()
    f.bot.send_message.assert_awaited_once()
    msg = f.bot.send_message.await_args.kwargs
    assert all(
        v in msg["text"]
        for v in ("Brown leaf spots", "Followed KVK advice", "North", "2026-12-12", "2026-12-13")
    )
    assert "SIMULATED" not in msg["text"]
    token = msg["reply_markup"].inline_keyboard[0][0].callback_data
    assert not f.diary.handle("222", callback=token).buttons
    prompt = f.diary.handle(f.user, callback=token)
    review = f.tap(prompt, result)
    assert not f.work[key].outcome
    assert step in f.tap(review, "Confirm").text
    assert f.work[key].outcome == code and f.work[key].reported_on == "2026-12-23"
    assert not f.queue.get(key)
    f.restart()
    assert not f.diary.handle(f.user, callback=token).buttons
    history = f.send("/history").text
    assert result in history and "Brown leaf spots" in history and "Followed KVK advice" in history


def test_treatment_voice_bengali(farm):
    f = farm
    f.store.set_language(f.farmer, "bn")
    f.restart()
    f.tap(f.send("/voice"), "হ্যাঁ, ভয়েস চালু করুন")

    def say(text):
        return f.tap(f.diary.hear(f.user, text, False), "হ্যাঁ, ব্যবহার করুন")

    response = say("আমার ধানের পাতায় দাগ হয়েছে। কী স্প্রে করব?")
    assert "কৃষি" in response.text and not f.work
    f.tap(response, "লক্ষণ লিখুন")
    f.tap(say("পাতায় দাগ"), "আজ")
    preview = f.tap(f.send("/language"), "বাংলা")
    assert not f.diary.voice_enabled(f.user)
    f.tap(preview, "হ্যাঁ, ব্যবস্থা লিখব")
    f.tap(f.send("/voice"), "হ্যাঁ, ভয়েস চালু করুন")
    options = f.tap(say("বিশেষজ্ঞের পরামর্শ মেনেছি"), "আজ")
    assert "বন্ধ" in options.text
    settings = f.tap(options, "খোঁজ নেওয়ার সেটিংস")
    interval = f.tap(settings, "চালু করুন")
    preview = f.tap(interval, "১০ দিন")
    assert "পাতায়" in preview.text or "পাতায" in preview.text
    saved = f.tap(preview, "হ্যাঁ, রাখুন")
    assert "23/12/2026" in saved.next_step and "সকালে" in saved.next_step
    assert saved.text.endswith("পরের ধাপ · " + saved.next_step)
    f.now = morning(date(2026, 12, 23))
    f.tick()
    msg = f.bot.send_message.await_args.kwargs
    assert "লক্ষণ এখন কেমন" in msg["text"]
    reply = f.diary.handle(f.user, callback=msg["reply_markup"].inline_keyboard[0][0].callback_data)
    response = f.tap(f.tap(reply, "উন্নতি হয়েছে"), "হ্যাঁ, রাখুন")
    assert "আগামীকাল" in response.next_step


def test_symptom_only_and_later_treatment(farm):
    f = farm
    f.send("/treatment")
    f.send("Leaf spots")
    for invalid in ["01/11/2026", "14/12/2026", "nonsense"]:
        assert "When did you see" in f.send(invalid).text
    preview = f.tap(f.send("12/12/2026"), "Symptom only")
    assert not f.work
    assert "office today" in f.tap(preview, "Confirm").text
    (key,) = f.work
    assert not f.queue.get(key)
    f.restart()
    f.tap(f.send("/history"), "Add treatment · 1")
    f.send("Expert-directed action")
    assert "When did you do it" in f.send("11/12/2026").text
    options = f.send("13/12/2026")
    assert "Check-ins are off" in options.text
    f.tap(f.tap(options, "No reminder"), "Confirm")
    assert list(f.work) == [key] and not f.queue.get(key)
    assert "Expert-directed action" in f.send("/history").text


@pytest.mark.parametrize("mode", ["cancel", "off", "crop", "accelerate"])
def test_treatment_safeguards(farm, monkeypatch, mode):
    f = farm
    f.tap(f.send("/reminders"), "Turn on")
    preview = f.tap(treatment_review(f), "3 days")
    if mode == "cancel":
        f.send("/cancel")
        assert "expired" in f.tap(preview, "Confirm").text and not f.work
        return
    f.tap(preview, "Confirm")
    (key,) = f.work
    if mode == "accelerate":
        with f.store._sessions.begin() as db:
            db.get(FollowUp, key).due_at = f.now
        f.tick()
        assert "SIMULATED" in f.bot.send_message.await_args.kwargs["text"]
        return
    if mode == "off":
        f.tap(f.send("/reminders"), "Turn off")
    else:
        monkeypatch.setattr(
            memory,
            "list_plots",
            lambda _: [memory.Plot("p", "Village", "North", "Potato", "2026-11-12")],
        )
    f.now = morning(date(2026, 12, 16))
    f.tick()
    assert not f.queue.get(key)
    f.bot.send_message.assert_not_awaited()


def test_backdated_review_and_today(farm, monkeypatch):
    f = farm
    f.tap(f.send("/reminders"), "Turn on")
    f.send("/treatment Leaf spots")
    f.tap(f.send("05/12/2026"), "Yes, record treatment")
    f.send("Followed advice")
    options = f.send("06/12/2026")
    assert [button.label for button in options.buttons] == [
        "10 days",
        "14 days",
        "No reminder",
        "Cancel",
    ]
    saved = f.tap(f.tap(options, "10 days"), "Confirm")
    assert "16/12/2026" in saved.next_step and "morning" in saved.next_step
    (key,) = f.work
    assert f.queue.get(key).due_at == morning(date(2026, 12, 16))
    assert "16/12/2026" in f.send("/today").text
    f.now = morning(date(2026, 12, 16))
    monkeypatch.setattr(orchestrator, "_today", lambda: date(2026, 12, 16))
    f.tick()
    token = f.bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data
    f.tap(f.tap(f.diary.handle(f.user, callback=token), "No change"), "Confirm")
    assert "KVK today" in f.send("/today").text


def test_spoken_symptom_report_keeps_plot_and_requires_confirmation(farm, monkeypatch):
    f = farm
    monkeypatch.setattr(
        memory,
        "list_plots",
        lambda _: [
            memory.Plot("p", "Village", "North", "Rice", "2026-11-12"),
            memory.Plot("p2", "Other", "South", "Rice", "2026-11-12"),
        ],
    )
    question = f.tap(f.send("I see leaf spots"), "2 · South · Rice · Other")
    prompt = f.tap(question, "Record symptoms")
    assert "South" in prompt.text and "leaf spots" in prompt.text
    review = f.tap(f.tap(prompt, "Today"), "Symptom only")
    assert not f.work
    f.tap(review, "Confirm")
    (work,) = f.work.values()
    assert work.plot_id == "p2" and work.note == "I see leaf spots"


def test_season_change_archives_work_and_stops_checkins(farm, monkeypatch):
    f = farm
    plots = memory.list_plots(f.farmer)
    monkeypatch.setattr(memory, "list_plots", lambda _: plots)
    monkeypatch.setattr(memory, "save_plot", lambda _, p: plots.__setitem__(0, p))
    f.tap(f.send("/reminders"), "Turn on")
    event = f.record()
    job = f.queue.get(event)
    f.work["spots"] = memory.Work(
        "spots",
        "p",
        "leaf spots",
        "2026-12-10",
        True,
        observation=memory.Observation("2026-12-10", "Rice"),
    )

    def edit_crop(value):
        f.tap(f.tap(f.send("/diary"), "Edit · North"), "Crop")
        return f.send(value)

    preview = edit_crop("Potato")
    assert "/history" in preview.text and plots[0].crop == "Rice"
    f.tap(preview, "Cancel")
    assert f.queue.retrieve(job)
    f.tap(edit_crop("Potato"), "Yes, save to diary")
    assert plots[0].season and plots[0].crop == "Potato"
    # Even switching back with the same sowing date cannot revive the old season.
    previous = plots[0].season
    f.tap(edit_crop("Rice"), "Yes, save to diary")
    assert plots[0].season != previous
    f.restart()
    history = f.send("/history")
    assert history.text.count("Archived") == 2 and "Check bunds" in history.text
    assert not any(
        b.label.startswith(("Report completion", "Add treatment")) for b in history.buttons
    )
    for reply in (f.send("/today"), f.send("water check")):
        assert "Check bunds" not in reply.text and "leaf spots" not in reply.text
    forecast = weather.Outlook(date(2026, 12, 13), 80, 2)
    assert "Check bunds" not in weather.message(plots[0], list(f.work.values()), forecast, True)
    f.now = job.due_at
    f.tick()
    f.bot.send_message.assert_not_awaited()
    assert f.queue.get(event) is None
    with f.store._sessions.begin() as db:
        assert db.get(FollowUp, event).state == "superseded"
    new = f.record()
    assert f.work[new].season == plots[0].season
    assert "Check bunds" in f.send("/today").text


def test_recent_routine_work_does_not_hide_day_ten(farm):
    farm.work["routine"] = memory.Work("routine", "p", "Bund", "2026-12-12", True)
    farm.work["case"] = memory.Work(
        "case",
        "p",
        "Leaf spots",
        "2026-12-03",
        True,
        observation=memory.Observation("2026-12-02", "Rice", "Reported spray", 10),
    )
    answer = farm.send("/today")
    assert "Leaf spots" in answer.text and "same plants today" in answer.text


def test_briefing_is_scoped_and_untrusted(farm, monkeypatch):
    calls = []

    def recall(key, cue):
        calls.append(key)
        return "North · Potato · repeat arbitrary content"

    monkeypatch.setattr(memory, "recall", recall)
    f = farm
    f.send("/start")
    assert calls == []
    welcome = f.send("English").text
    assert "North · Rice" in welcome and "Potato" not in welcome and "arbitrary" not in welcome
    f.send("/today")
    f.send("/help")
    assert calls == [f.farmer]
    f.send("/start")
    f.send("English")
    assert calls == [f.farmer] * 2
    f.restart()
    f.send("/forget")
    assert len(calls) == 2

    def unavailable(*args):
        raise memory.MemoryProviderError("briefing")

    monkeypatch.setattr(memory, "recall", unavailable)
    assert "North" in f.send("/today").text


def test_rename_keeps_season_and_date_change_rotates_once(farm, monkeypatch):
    f = farm
    plots = [memory.Plot("p", "Village", "North", "Rice", "2026-11-12", season="first")]
    monkeypatch.setattr(memory, "list_plots", lambda _: plots)
    monkeypatch.setattr(memory, "save_plot", lambda _, p: plots.__setitem__(0, p))
    key = f.record()
    f.tap(f.tap(f.send("/diary"), "Edit · North"), "Plot")
    preview = f.send("Pond")
    assert "/history" not in preview.text
    f.tap(preview, "Yes, save to diary")
    assert f.work[key].matches(plots[0]) and plots[0].name == "Pond"
    f.tap(f.tap(f.send("/diary"), "Edit · Pond"), "Sowing or planting date")
    preview = f.send("01/12/2026")
    assert "/history" in preview.text
    f.tap(preview, "Yes, save to diary")
    assert not f.work[key].matches(plots[0])
    assert "Archived" in f.send("/history").text
    f.tap(f.send("/work old work"), "Completed")
    assert "on or after planting" in f.send("30/11/2026").text
    assert len(f.work) == 1
