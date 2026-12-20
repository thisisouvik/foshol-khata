"""Exercise actual demo controls without contacting any farmer."""

from datetime import timedelta
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import memory
from app.config import Settings, get_settings
from app.db.models import Base, ConsentScope, utc_now
from app.db.store import OperationalStore, operational_engine
from app.main import create_app
from app.orchestrator import DiaryOrchestrator
from app.scheduler.drills import Drills
from app.scheduler.followups import FollowUps, daytime


@pytest.fixture
def demo(tmp_path, monkeypatch):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path.as_posix()}/demo.db",
        demo_mode=True,
        admin_token="test",
        identity_hash_secret="x" * 32,
        demo_farmer_ids=[],
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    monkeypatch.setattr("app.orchestrator.get_settings", lambda: settings)
    engine = operational_engine(settings.database_url)
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "x" * 32)
    plots = {}
    for user in ("111", "222", "333"):
        key = store.get_or_create_farmer("telegram", user)
        for scope in (ConsentScope.MEMORY, ConsentScope.REMINDERS):
            store.grant_consent(key, scope, language="en", version="test")
        store.set_language(key, "en")
        store.complete_onboarding(key)
        plots[key] = memory.Plot(user, "Gosaba", "Field " + user, "Rice", "2026-11-01")
    a, b, c = plots
    settings.demo_farmer_ids = [a, b]
    monkeypatch.setattr(memory, "list_plots", lambda key: [plots[key]])
    monkeypatch.setattr(memory, "list_work", lambda key, plot: [])
    monkeypatch.setattr(memory, "recall", lambda key, cue: plots[key].name)
    monkeypatch.setattr(
        memory, "search", lambda key, q: [memory.MemoryRecord("1", plots[key].name + q)]
    )
    with TestClient(app, headers={"X-Admin-Token": "test"}) as client:
        yield client, store, settings, a, b, c
    engine.dispose()


def test_isolation(demo):
    client, store, settings, a, b, c = demo
    assert [r["id"] for r in client.get("/admin/farmers").json()] == [a, b]
    diary = DiaryOrchestrator(store)
    for user, key, other in [("111", a, "222"), ("222", b, "111")]:
        diary.handle(user, text="water check")
        base = f"/admin/farmers/{key}/"
        for response in (
            client.get(base + "memories"),
            client.get(base + "briefing"),
            client.post(base + "search", json={"query": "rice"}),
        ):
            assert response.status_code == 200
            assert "Field " + user in response.text and "Field " + other not in response.text
        trace = client.get(base + "trace").json()["traces"][0]
        stages = [s["name"] for s in trace["stages"]]
        assert trace["ms"] >= 0 and stages.index("Geniffy briefing") < stages.index("Field guide")
        assert any(s.startswith("https://") for s in trace["sources"]) and "water check" not in str(
            trace
        )
    assert client.get(f"/admin/farmers/{c}/memories").status_code == 404
    assert client.post(f"/admin/demo/reset?farmer_id={c}&confirm={c}").status_code == 404
    settings.demo_mode = False
    assert client.post(f"/admin/demo/followup-now?farmer_id={a}").status_code == 404
    assert client.get("/admin/farmers").status_code == 404


def test_target_controls(demo, monkeypatch):
    client, store, _settings, a, b, _c = demo
    drills = Drills(store)
    queue = FollowUps(store)
    for user, key in [("111", a), ("222", b)]:
        assert drills.enroll(key, user, True)
        queue.schedule(
            key,
            store.delivery_cipher.encrypt(user.encode()).decode(),
            memory.Work(user, user, "test", "2030-01-01", True),
        )
    endpoint = f"/admin/demo/alert?region=Gosaba&farmer_id={a}&event_id=trial"
    assert client.post(endpoint).json()["queued"] == 1
    assert client.post(endpoint).json()["queued"] == 0
    assert drills.active(b).state == "waiting" and drills.active(a).state == "queued"
    assert client.post(f"/admin/demo/followup-now?farmer_id={a}").status_code == 200
    assert queue.get("111").due_at <= daytime(utc_now()) + timedelta(seconds=1)
    assert queue.get("222").due_at.year == 2030
    forget = Mock(side_effect=[memory.MemoryProviderError("erase"), None])
    monkeypatch.setattr(memory, "forget", forget)
    reset = f"/admin/demo/reset?farmer_id={a}&confirm="
    assert client.post(reset + b).status_code == 409
    assert client.post(reset + a).status_code == 503
    assert client.get(f"/admin/farmers/{a}/memories").status_code == 409
    assert client.post(reset + a).status_code == 200
    forget.assert_called_with(a)
    assert store.find_farmer("telegram", "111") is None
    assert store.find_farmer("telegram", "222") == b and queue.get("222")


def test_treatment_timeline(demo, monkeypatch):
    client, _, _, farmer, other, _ = demo
    work = memory.Work(
        "w",
        "111",
        "Leaf spots",
        "2026-11-08",
        True,
        outcome="better",
        reported_on="2026-11-18",
        observation=memory.Observation("2026-11-06", "Rice", "Followed expert advice", 10),
    )
    monkeypatch.setattr(
        memory, "list_work", lambda fid, pid: [work] if fid == farmer and pid == "111" else []
    )
    rows = client.get(f"/admin/farmers/{farmer}/memories").json()["memories"]
    assert [(r["kind"], r["day"]) for r in rows if r["source"] == "work:w"] == [
        ("Outcome", "2026-11-18"),
        ("Reported treatment", "2026-11-08"),
        ("Symptom", "2026-11-06"),
    ]
    assert "Leaf spots" not in client.get(f"/admin/farmers/{other}/memories").text


def test_archived_work_and_plot_edit_trace(demo, monkeypatch):
    client, store, _, a, *_ = demo
    diary = DiaryOrchestrator(store)
    plots = memory.list_plots(a)
    monkeypatch.setattr(memory, "list_plots", lambda key: plots)
    monkeypatch.setattr(memory, "save_plot", lambda key, p: plots.__setitem__(0, p))
    monkeypatch.setattr(
        memory, "list_work", lambda *_: [memory.Work("e", "111", "old task", "2026-11-20", False)]
    )

    def tap(reply, label):
        return diary.handle(
            "111", callback=next(b.callback for b in reply.buttons if b.label == label)
        )

    tap(tap(diary.handle("111", text="/diary"), "Edit · Field 111"), "Crop")
    tap(diary.handle("111", text="Potato"), "Yes, save to diary")
    base = f"/admin/farmers/{a}/"
    trace = client.get(base + "trace").json()["traces"][0]
    assert "Plot source updated without a learned match" in trace["flags"]
    assert "Field 111" not in str(trace) and "Potato" not in str(trace)
    assert any(
        row["kind"] == "Archived · Planned"
        for row in client.get(base + "memories").json()["memories"]
    )
