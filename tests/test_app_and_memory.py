"""Baseline tests for FastAPI health, admin gating, and the memory module boundary."""

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from app.memory import space_for


def test_local_env_overrides_base_env_without_overriding_shell(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GENIFFY_API_KEY", raising=False)
    (tmp_path / ".env").write_text(
        "GENIFFY_API_KEY=base-test-value\nIDENTITY_HASH_SECRET=local-test-secret\n",
        encoding="utf-8",
    )
    (tmp_path / ".env.local").write_text("GENIFFY_API_KEY=override-test-value\n", encoding="utf-8")

    settings = Settings()
    assert settings.geniffy_api_key.get_secret_value() == "override-test-value"
    assert settings.identity_hash_secret.get_secret_value() == "local-test-secret"

    monkeypatch.setenv("GENIFFY_API_KEY", "shell-test-value")
    assert Settings().geniffy_api_key.get_secret_value() == "shell-test-value"


def test_space_for_uses_pseudonymous_prefix() -> None:
    assert space_for("550e8400-e29b-41d4-a716-446655440000") == (
        "user_550e8400-e29b-41d4-a716-446655440000"
    )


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


def test_admin_requires_valid_token_in_demo_mode(tmp_path) -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        demo_mode=True,
        admin_token="secret",
        identity_hash_secret="x" * 32,
        database_url=f"sqlite:///{tmp_path.as_posix()}/admin.db",
    )
    client = TestClient(app)
    unauthorized = client.get("/admin/farmers/f1/memories")
    assert unauthorized.status_code == 401

    assert client.get("/admin/farmers", headers={"X-Admin-Token": "wrong"}).status_code == 401
