"""Offline AGMARKNET contract and private Telegram flows."""

import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.channels.telegram import deliver_prices
from app.db.models import Base, ConsentScope
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator
from app.scheduler import markets, rozbhav


def test_market_welcome_and_telegram_profile(farm, monkeypatch):
    from app.channels.telegram_profile import PROFILES

    monkeypatch.setattr("app.memory.list_plots", lambda _farmer: [])
    assert set(PROFILES) == {"", "bn", "en"}
    for short, description in PROFILES.values():
        assert len(short.encode("utf-16-le")) <= 120 * 2
        assert len(description.encode("utf-16-le")) <= 512 * 2
        assert "/market" in description and "/help" in description
    welcome = farm.send("/start")
    assert "/market" in welcome.text
    assert {b.label for b in welcome.buttons} == {"বাংলা", "English"}
    for language in ("বাংলা", "English"):
        assert "/market" in farm.tap(farm.send("/start"), language).text


def test_mirror_contract():
    page = """<h1>Mandi Rates in Nadia — prices of 15 Dec 2026</h1>
    <table><caption>Example APMC: prices of 15 Dec 2026 in ₹ per quintal, with change</caption>
    <thead><tr><th>Commodity</th><th>Min</th><th>Max</th><th>Modal</th><th>Change</th></tr></thead>
    <tr><th><a>Potato</a><span>Jyoti · Local</span><span>₹1,200 – ₹1,280</span></th>
    <td>₹1,200</td><td>₹1,280</td><td>₹1,240</td><td>vs 14 Dec 2026</td></tr></table>"""
    (quote,) = rozbhav.district_rows(page, "Nadia")
    assert quote["modal_price"] == "1240" and quote["arrival_date"] == "15/12/2026"
    assert quote["grade"] == "Local" and quote["variety"] == "Jyoti"
    assert not list(rozbhav.district_rows(page, "Kolkata"))
    for broken in ("per quintal", "Modal", " · ", "prices of 15 Dec"):
        assert not list(rozbhav.district_rows(page.replace(broken, "?"), "Nadia"))


@pytest.mark.parametrize("mode", ["no_key", "timeout", "empty", "stale"])
def test_fallback_and_recovery(farm, monkeypatch, mode):
    f = farm
    calls = []

    def primary(key):
        assert mode != "no_key"
        if mode == "timeout":
            raise httpx.ReadTimeout("offline")
        return [] if mode == "empty" else [row(arrival_date="12/12/2026")]

    def backup():
        calls.append(True)
        return [row()]

    monkeypatch.setattr(markets, "fetch", primary)
    monkeypatch.setattr(rozbhav, "fetch", backup)
    key = "" if mode == "no_key" else "fake"
    assert f.queue.refresh(key) == "rozbhav"
    assert f.queue.refresh(key) == "cached"
    assert calls == [True]
    view = f.tap(f.tap(f.send("/market"), "Potato"), "1 ·")
    assert "rozbhav.in/mandi/west-bengal/nadia/" in view.text
    monkeypatch.setattr(markets, "fetch", lambda key: [row(modal_price="1950")])
    assert f.queue.refresh("fake") == "ogd"
    f.queue.ingest([row()], provider="rozbhav")
    (quote,) = f.queue.latest().values()
    assert quote.provider == "ogd" and quote.modal == 195000


def row(**changes):
    return dict(
        {
            "state": "West Bengal",
            "district": "Nadia",
            "market": "Example",
            "commodity": "Potato",
            "variety": "Local",
            "grade": "FAQ",
            "arrival_date": "16/12/2026",
            "min_price": "1800",
            "max_price": "2300",
            "modal_price": "2000",
        },
        **changes,
    )


@pytest.fixture
def farm(tmp_path, monkeypatch):
    monkeypatch.setattr("app.memory.recall", lambda *_: "")
    engine = operational_engine(f"sqlite:///{(tmp_path / 'market.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "local-market-test-identity-secret")
    user = "987654321"
    farmer = store.get_or_create_farmer("telegram", user)
    store.set_language(farmer, "en")
    store.grant_consent(farmer, ConsentScope.MEMORY, language="en", version="test")
    f = SimpleNamespace(
        store=store,
        user=user,
        farmer=farmer,
        now=datetime(2026, 12, 16, 6),
        bot=SimpleNamespace(send_message=AsyncMock()),
    )

    def restart():
        f.diary = DiaryOrchestrator(store)
        f.queue = f.diary.markets
        f.queue.clock = lambda: f.now

    f.restart = restart
    restart()
    f.send = lambda text: f.diary.handle(user, text=text)
    f.tap = lambda reply, prefix: f.diary.handle(
        user, callback=next(b.callback for b in reply.buttons if b.label.startswith(prefix))
    )
    f.tick = lambda: asyncio.run(deliver_prices(f.bot, f.queue, asyncio.Lock()))
    try:
        yield f
    finally:
        engine.dispose()


def test_api_pages(monkeypatch):
    calls = []

    def handle(req):
        calls.append(req.url.params)
        return httpx.Response(200, json={"total": "2", "records": [row()]})

    client = httpx.Client
    monkeypatch.setattr(
        markets.httpx, "Client", lambda **kwargs: client(transport=httpx.MockTransport(handle))
    )
    assert len(markets.fetch("fake")) == 2
    assert [p["offset"] for p in calls] == ["0", "1"]
    assert all(p["filters[state]"] == "West Bengal" and p["api-key"] == "fake" for p in calls)


def test_history_matching_and_freshness(farm):
    f = farm
    assert "No quotes" in f.send("/market").text
    data = [
        row(),
        row(arrival_date="15/12/2026", modal_price="1900"),
        row(grade="Other", arrival_date="15/12/2026", modal_price="2200"),
        row(commodity="Paddy(Dhan)(Common)"),
        row(commodity="Rice"),
    ]
    assert f.queue.ingest(data) == 5
    assert f.queue.ingest(data) == 5
    assert len(f.queue.latest()) == 4
    menu = f.send("/market")
    assert {b.label for b in menu.buttons} == {"Paddy", "Potato", "Rice"}
    view = f.tap(f.tap(menu, "Potato"), "1 ·")
    assert "₹2,000" in view.text and "+₹100" in view.text and "₹1,900" in view.text
    assert "₹2,200" not in view.text
    assert "whole rupees" in f.send("-10").text
    confirm = f.send("২০০০")
    assert f.queue.get(f.farmer) is None
    f.now += timedelta(days=2)
    assert "expired" in f.tap(confirm, "Enable").text
    assert not f.queue.latest()


@pytest.mark.parametrize(
    "bad",
    [
        {"state": "Odisha"},
        {"arrival_date": "17/12/2026"},
        {"arrival_date": "31/02/2026"},
        {"modal_price": "NaN"},
        {"min_price": "0"},
        {"modal_price": "2400"},
        {"grade": None},
        {"modal_price": "-1"},
        {"modal_price": "1999.999"},
        {"commodity": "Other"},
    ],
)
def test_invalid_prices(farm, bad):
    assert farm.queue.ingest([row(**bad)]) == 0
    assert not farm.queue.latest()


def test_correction_and_conflicting_duplicates(farm):
    f = farm
    f.queue.ingest([row()])
    quote = next(iter(f.queue.latest().values()))
    f.queue.enable(f.farmer, f.user, quote.series, 200000)
    pending = f.queue.pending()[0]
    f.queue.ingest([row(modal_price="1800")])
    assert f.queue.claim(*pending) is None
    assert not f.queue.pending()
    f.queue.ingest([row(), row(modal_price="2050")])
    assert not f.queue.latest()


def test_price_watch_restart_and_date(farm):
    f = farm
    f.queue.ingest([row()])
    f.tap(f.tap(f.send("/market"), "Potato"), "1 ·")
    preview = f.send("২০০০")
    assert "enabled" in f.tap(preview, "Enable").text
    assert "expired" in f.tap(preview, "Enable").text
    assert f.user not in f.queue.get(f.farmer).destination
    f.now = datetime(2026, 12, 16, 15)
    f.tick()
    f.bot.send_message.assert_not_awaited()
    f.now = datetime(2026, 12, 17, 4)
    f.restart()
    f.tick()
    f.restart()
    f.tick()
    f.bot.send_message.assert_awaited_once()
    assert f.bot.send_message.await_args.kwargs["chat_id"] == int(f.user)
    f.queue.ingest(
        [
            row(arrival_date="17/12/2026", modal_price="1999.99"),
            row(grade="B", arrival_date="17/12/2026"),
        ]
    )
    f.tick()
    f.bot.send_message.assert_awaited_once()
    f.queue.ingest([row(arrival_date="17/12/2026", modal_price="2050")])
    f.store.set_language(f.farmer, "bn")
    f.tick()
    assert f.bot.send_message.await_count == 2
    assert "দর লক্ষ্যে পৌঁছেছে" in f.bot.send_message.await_args.kwargs["text"]


@pytest.mark.parametrize("change", ["disable", "delete", "revoke", "replace", "stale"])
def test_cancel_after_selection(farm, change):
    f = farm
    f.queue.ingest([row()])
    quote = next(iter(f.queue.latest().values()))
    f.queue.enable(f.farmer, f.user, quote.series, 200000)
    watch, q = f.queue.pending()[0]
    if change == "disable":
        f.send("/market off")
    elif change == "delete":
        f.store.begin_diary_deletion(f.farmer)
        assert not f.queue.get(f.farmer)
    elif change == "revoke":
        f.store.revoke_consent(f.farmer, ConsentScope.MEMORY)
    elif change == "replace":
        f.queue.enable(f.farmer, f.user, q.series, 250000)
    else:
        f.now += timedelta(days=2)
    assert f.queue.claim(watch, q) is None
    f.tick()
    f.bot.send_message.assert_not_awaited()


def test_bengali_market_flow(farm, monkeypatch):
    monkeypatch.setattr("app.memory.list_plots", lambda _farmer: [])
    f = farm
    data = {"market": "Kalyani APMC", "variety": "Jyoti"}
    f.queue.ingest(
        [
            row(**data, modal_price="2000.50"),
            row(**data, arrival_date="15/12/2026", modal_price="1900"),
        ],
        provider="rozbhav",
    )
    f.tap(f.send("/language"), "বাংলা")
    listing = f.tap(f.send("/market"), "আলু")
    assert "১. নদিয়া · কল্যাণী এপিএমসি" in listing.text
    assert "আলু · জ্যোতি · এফএকিউ · ₹২,০০০.৫০ (১৬/১২)" in listing.text
    view = f.tap(listing, "১ · কল্যাণী এপিএমসি · ₹২,০০০.৫০")
    assert "১৬/১২/২০২৬" in view.text and "+₹১০০.৫০" in view.text
    assert "₹১,৮০০–₹২,৩০০" in view.text
    assert "রোজ ভাব" in view.text and "rozbhav.in/mandi/west-bengal/nadia/" in view.text
    preview = f.send("১৯৫০")
    assert "₹১,৯৫০" in preview.text
    assert "কল্যাণী এপিএমসি · আলু · ₹১,৯৫০" in f.tap(preview, "চালু করুন").text
    f.restart()
    assert "লক্ষ্য · ₹১,৯৫০ · কল্যাণী এপিএমসি · আলু · জ্যোতি" in f.send("/market").text
    f.tick()
    alert = f.bot.send_message.await_args.kwargs["text"]
    assert "দর লক্ষ্যে পৌঁছেছে · ₹১,৯৫০" in alert
    assert alert.endswith("আজ বাজারে যাওয়ার আগে স্থানীয় দর মিলিয়ে নিন।")
    assert "কল্যাণী এপিএমসি · নদিয়া" in alert and "₹২,০০০.৫০" in alert
    f.tap(f.send("/language"), "English")
    assert "Target · ₹1,950 · Kalyani APMC · Potato · Jyoti · FAQ" in f.send("/market").text


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Rice (Fine/Superfine/Grade A)", "চাল (সরু/অতি সরু/গ্রেড এ)"),
        ("Paddy (common)", "ধান (সাধারণ)"),
        ("Bishnupur(Bankura) APMC", "বিষ্ণুপুর(বাঁকুড়া) এপিএমসি"),
        ("North 24 Parganas", "উত্তর ২৪ পরগনা"),
        ("UnknownPlace APMC", "UnknownPlace এপিএমসি"),
    ],
)
def test_market_label(source, expected):
    assert markets.label(source, lambda bn, en: bn) == expected
    assert markets.label(source, lambda bn, en: en) == source


@pytest.mark.parametrize("value", ["1_900", "2000.00000000000000000000000000001", "1e-9999999"])
def test_malformed_price_does_not_create_a_quote(farm, value):
    assert farm.queue.ingest([row(min_price=value)]) == 0
    assert not farm.queue.latest()


def test_feed_outages_keep_only_fresh_cache(farm, monkeypatch):
    def offline(*args):
        raise httpx.ReadTimeout("offline")

    farm.queue.ingest([row()])
    monkeypatch.setattr(markets, "fetch", offline)
    monkeypatch.setattr(rozbhav, "fetch", offline)
    assert farm.queue.refresh("fake") == "cached"
    assert len(farm.queue.latest()) == 1
    farm.now += timedelta(days=2)
    assert farm.queue.refresh("fake") == "cached"
    assert not farm.queue.latest()


def test_changed_range_before_delivery(farm):
    farm.queue.ingest([row()])
    quote = next(iter(farm.queue.latest().values()))
    farm.queue.enable(farm.farmer, farm.user, quote.series, quote.modal)
    pending = farm.queue.pending()[0]
    farm.queue.ingest([row(max_price="2200")])
    assert farm.queue.claim(*pending) is None
    farm.tick()
    assert "₹2,200" in farm.bot.send_message.await_args.kwargs["text"]
    assert farm.queue.claim(*pending) is None


@pytest.mark.parametrize("remaining", [0, 1])
def test_market_page_disappears_at_midnight(farm, remaining):
    farm.now = datetime(2026, 12, 16, 18, 29)
    farm.queue.ingest([row(market=str(i), arrival_date="15/12/2026") for i in range(6)])
    page = farm.tap(farm.send("/market"), "Potato")
    if remaining:
        farm.queue.ingest([row(market="Kalyani")])
    farm.now += timedelta(minutes=1)
    stale = farm.tap(page, "Next")
    assert "expired" in stale.text
    menu = farm.tap(stale, "Market prices")
    assert bool(menu.buttons) == bool(remaining)


@pytest.mark.parametrize("limit", ["১", "১০০০০০০"])
def test_bengali_target_retry_and_cancel(farm, limit):
    farm.store.set_language(farm.farmer, "bn")
    farm.restart()
    farm.queue.ingest([row()])
    farm.tap(farm.tap(farm.send("/market"), "আলু"), "১ ·")
    for invalid in ("০", "১০০০০০১", "-১", "১.৫", "₹২০০০", "৯" * 100):
        assert "পূর্ণ টাকা" in farm.send(invalid).text
        assert farm.queue.get(farm.farmer) is None
    preview = farm.send(limit)
    assert "বা বেশি হলে" in preview.text
    farm.send("/market বন্ধ")
    assert "expired" in farm.tap(preview, "চালু করুন").text
    assert farm.queue.get(farm.farmer) is None


@pytest.mark.parametrize(
    ("hour", "minute", "expected"), [(2, 29, 0), (2, 30, 1), (14, 29, 1), (14, 30, 0)]
)
def test_alert_window_ist(farm, hour, minute, expected):
    farm.now = datetime(2026, 12, 16, hour, minute)
    farm.queue.ingest([row()])
    quote = next(iter(farm.queue.latest().values()))
    farm.queue.enable(farm.farmer, farm.user, quote.series, quote.modal)
    farm.tick()
    farm.tick()
    assert farm.bot.send_message.await_count == expected
