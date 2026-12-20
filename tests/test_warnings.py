"""Synthetic CAP messages only. No live Telegram or government service."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.channels.telegram import deliver_warnings
from app.db.models import Base, ConsentScope
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator
from app.scheduler import warnings as cap


def bulletin(now, kind="Alert", status="Actual", code="320", identifier="first", refs=""):
    def info(lang, title):
        return f"""<info><language>{lang}</language><event>Cyclone</event>
        <severity>Severe</severity><headline>{title}</headline>
        <expires>{(now + timedelta(hours=2)).isoformat()}</expires>
        <area><areaDesc>Example</areaDesc><geocode><valueName>LGD District Code</valueName>
        <value>{code}</value></geocode></area></info>"""

    return f"""<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
    <identifier>{identifier}</identifier><sender>Example</sender><sent>{now.isoformat()}</sent>
    <status>{status}</status><scope>Public</scope><msgType>{kind}</msgType>
    <references>{refs}</references>{info("en-IN", "Example notice")}{info("BN", "নমুনা")}</alert>"""


def test_filters():
    now = datetime.now(UTC)
    for bad in [
        bulletin(now, status="Test"),
        bulletin(now, status="Exercise"),
        bulletin(now).replace("Public", "Restricted"),
        bulletin(now + timedelta(hours=1)),
    ]:
        assert cap.parse(bad, "url", now) == ([], set())
    entries, _ = cap.parse(bulletin(now), "url", now)
    assert len(entries) == 2
    assert not entries[0].active(now + timedelta(hours=2))
    with pytest.raises(ValueError):
        cap.parse("<!DOCTYPE alert>" + bulletin(now), "url", now)


def test_cache_and_cancellation(monkeypatch):
    now = datetime.now(UTC)
    feed = cap.Sachet()
    docs = {cap.INDEX: f"West Bengal {cap.DETAIL}12", cap.DETAIL + "12": bulletin(now)}

    def handle(req):
        url = str(req.url)
        if url == cap.DETAIL + "12" and url in feed.cache:
            assert req.headers["if-none-match"] == '"v1"'
            return httpx.Response(304)
        return httpx.Response(200, text=docs[url], headers={"ETag": '"v1"'})

    client = httpx.Client
    monkeypatch.setattr(
        cap.httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(handle))
    )
    assert len(feed.refresh(now)) == 2
    assert len(feed.refresh(now)) == 2
    docs[cap.INDEX] += f" {cap.DETAIL}13"
    docs[cap.DETAIL + "13"] = bulletin(
        now, kind="Update", identifier="next", refs="agency,first,date"
    )
    assert {n.identifier for n in feed.refresh(now)} == {"next"}
    docs[cap.INDEX] += f" {cap.DETAIL}14"
    docs[cap.DETAIL + "14"] = bulletin(
        now, kind="Cancel", identifier="end", refs="agency,next,date"
    )
    assert not feed.refresh(now)


@pytest.fixture
def farm(tmp_path, monkeypatch):
    monkeypatch.setattr("app.memory.recall", lambda *_: "")
    engine = operational_engine(f"sqlite:///{(tmp_path / 'warnings.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "district-alert-testing-secret-only")
    farmer = store.get_or_create_farmer("telegram", "123456789")
    store.set_language(farmer, "en")
    store.grant_consent(farmer, ConsentScope.MEMORY, language="en", version="test")
    try:
        yield store, farmer
    finally:
        engine.dispose()


@pytest.mark.parametrize("lang", ["en", "bn"])
def test_district_opt_in_restart_and_stop(farm, lang, monkeypatch):
    store, farmer = farm
    bot = SimpleNamespace(send_message=AsyncMock())
    diary = DiaryOrchestrator(store)
    user = "123456789"

    def tap(reply, label):
        return diary.handle(
            user, callback=next(b.callback for b in reply.buttons if b.label == label)
        )

    screen = diary.handle(user, text="/alerts")
    confirm = tap(tap(tap(screen, "Next"), "Next"), "Nadia")
    assert not diary.warnings.get(farmer)
    tap(confirm, "Enable alerts")
    row = diary.warnings.get(farmer)
    assert row.district == "320" and user not in row.destination
    store.set_language(farmer, lang)
    now = datetime.now(UTC)
    data = cap.parse(bulletin(now), cap.DETAIL + "1", now)[0]
    data += cap.parse(bulletin(now, code="308", identifier="other"), "wrong", now)[0]
    monkeypatch.setattr(cap.Sachet, "refresh", lambda *_: data)
    for _ in range(2):
        asyncio.run(deliver_warnings(bot, cap.Warnings(store), asyncio.Lock()))
    bot.send_message.assert_awaited_once()
    sent = bot.send_message.await_args.kwargs
    assert sent["chat_id"] == int(user)
    assert ("নমুনা" if lang == "bn" else "Example notice") in sent["text"]
    assert "IST" in sent["text"] and cap.DETAIL + "1" in sent["text"]
    diary.handle(user, text="/alerts off")
    assert not diary.warnings.get(farmer)
    assert not diary.warnings.claim(row, data[-1])
    diary.warnings.enable(farmer, user, "320")
    store.begin_diary_deletion(farmer)
    assert not diary.warnings.get(farmer)
