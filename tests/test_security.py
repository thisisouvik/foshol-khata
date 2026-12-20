"""Local-only endpoint checks. No provider, database or Telegram traffic."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, Mock

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import Update
from fastapi.testclient import TestClient

from app.admin import inspector
from app.channels.telegram import diary_router
from app.config import Settings, get_settings
from app.db.models import Base
from app.db.store import operational_engine
from app.main import create_app
from app.rate_limit import MinuteLimit


def test_concurrent_limit_and_expiry():
    now = 0.0
    limit = MinuteLimit(5, clock=lambda: now, capacity=2)
    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(limit.take, ["a"] * 32))
    assert results.count(0) == 5
    assert results.count(60) == 27
    now = 59.9
    assert limit.take("a") == 1
    assert limit.take("b") == 0
    assert limit.take("c") == 1
    now = 60
    assert limit.take("c") == 0
    assert limit.take("b") == 0


@pytest.fixture
def guarded(tmp_path):
    app = create_app()
    cfg = Settings(identity_hash_secret="x" * 32, demo_mode=True, admin_token="local-test-only")
    cfg.database_url = f"sqlite:///{(tmp_path / 'security.db').as_posix()}"
    engine = operational_engine(cfg.database_url)
    Base.metadata.create_all(engine)
    engine.dispose()
    app.dependency_overrides[get_settings] = lambda: cfg
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("route", inspector.router.routes, ids=lambda r: r.name)
def test_every_admin_route_requires_auth_and_throttles(guarded, route):
    path = route.path.replace("{farmer_id}", "sample")
    method = next(iter(route.methods))
    for attempt in range(6):
        resp = guarded.request(method, path, headers={"X-Forwarded-For": f"192.0.2.{attempt}"})
        assert resp.status_code == (401 if attempt < 5 else 429)
        assert "no-store" in resp.headers["Cache-Control"]
    assert 1 <= int(resp.headers["Retry-After"]) <= 60
    assert guarded.get("/admin/farmers/other/trace").status_code == 429
    assert guarded.get("/healthz").status_code == 200


def test_control_quota_only_applies_to_demo_writes(guarded):
    # Invalid region causes an early return before any drill can be sent.
    guarded.headers["X-Admin-Token"] = "local-test-only"
    for _ in range(10):
        assert guarded.post("/admin/demo/alert?region=invalid").status_code == 422
    assert guarded.post("/admin/demo/reset").status_code == 429
    assert guarded.post("/admin/demo/followup-now").status_code == 429
    assert guarded.get("/admin/farmers").status_code == 200


def test_public_limits_and_request_size(guarded):
    assert guarded.post("/admin/farmers/a/search", content=b"x" * 4097).status_code == 413
    for _ in range(120):
        assert guarded.get("/healthz").status_code == 200
    assert guarded.get("/healthz").status_code == 429
    assert guarded.get("/admin/farmers").status_code == 401


def test_admin_read_quota_and_no_store(guarded):
    guarded.headers["X-Admin-Token"] = "local-test-only"
    for _ in range(90):
        # Unknown routes still consume the shared admin request allowance.
        assert guarded.get("/admin/unknown").status_code == 404
    assert guarded.get("/admin/farmers").status_code == 429
    assert guarded.get("/healthz").status_code == 200


def test_private_telegram_limits(monkeypatch):
    diary = Mock()
    diary.voice_enabled.return_value = False
    send = AsyncMock()
    monkeypatch.setattr("app.channels.telegram.send_reply", send)
    monkeypatch.setattr(Bot, "__call__", AsyncMock())

    async def run():
        async with Bot("123456:dummy").context() as bot:
            dispatcher = Dispatcher()
            dispatcher.include_router(diary_router(diary))

            async def feed(user, kind):
                sender = {"id": user, "is_bot": False, "first_name": "Demo"}
                message = {
                    "message_id": 1,
                    "date": 1700000000,
                    "from": sender,
                    "chat": {"id": user, "type": "private"},
                }
                data = {"update_id": 1, "message": message}
                if kind == "callback":
                    data = {
                        "update_id": 1,
                        "callback_query": {
                            "id": "a",
                            "from": sender,
                            "chat_instance": "b",
                            "message": message,
                            "data": "fk:test",
                        },
                    }
                elif kind == "voice":
                    message["voice"] = {"file_id": "v", "file_unique_id": "one", "duration": 1}
                else:
                    message["text"] = "/help"
                await dispatcher.feed_update(bot, Update.model_validate(data, context={"bot": bot}))

            for _ in range(40):
                await feed(123, "text")
            await feed(123, "callback")
            assert diary.handle.call_count == 40
            await feed(456, "callback")
            assert diary.handle.call_count == 41
            diary.voice_enabled.reset_mock()
            for _ in range(9):
                await feed(789, "voice")
            assert diary.voice_enabled.call_count == 8
            await feed(789, "text")
            assert diary.handle.call_count == 42

    asyncio.run(run())
