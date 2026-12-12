"""Baseline tests for FastAPI health, admin gating, and the memory module boundary."""

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from app.memory import context_view, recall, space_for


def test_space_for_uses_pseudonymous_prefix() -> None:
    assert space_for("550e8400-e29b-41d4-a716-446655440000") == (
        "user_550e8400-e29b-41d4-a716-446655440000"
    )


def test_empty_recall_returns_default_note() -> None:
    assert recall("farmer-1", "paddy leaf spots") == "Nothing is known about this user yet."
    assert context_view("farmer-1", "What do you remember?") == "Nothing is known about this user yet."


def test_healthz_endpoint() -> None:
    app = create_app()
    client = TestClient(app)
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_admin_disabled_when_demo_mode_false() -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        demo_mode=False,
        admin_token="secret",
    )
    client = TestClient(app)
    resp = client.get("/admin/farmers/f1/memories", headers={"X-Admin-Token": "secret"})
    assert resp.status_code == 404


def test_admin_requires_valid_token_in_demo_mode() -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        demo_mode=True,
        admin_token="secret",
    )
    client = TestClient(app)
    unauthorized = client.get("/admin/farmers/f1/memories")
    assert unauthorized.status_code == 401

    authorized = client.get("/admin/farmers/f1/memories", headers={"X-Admin-Token": "secret"})
    assert authorized.status_code == 200
    assert authorized.json()["space"] == "user_f1"
