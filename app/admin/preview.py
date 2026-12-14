"""Local demo backend with two synthetic Geniffy diaries and no delivery worker."""

from pathlib import Path
from secrets import token_hex
from uuid import uuid4

import uvicorn
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv

from app import memory
from app.config import get_settings
from app.db.models import ConsentScope
from app.db.store import OperationalStore
from app.orchestrator import DiaryOrchestrator


def seed(store: OperationalStore) -> None:
    diary = DiaryOrchestrator(store, channel="inspector")
    for name, crop, day, note in [
        ("River bend", "Rice", "2026-11-05", "Checked the bunds"),
        ("Orchard edge", "Potato", "2026-11-12", "Cleared the drainage channel"),
    ]:
        key = store.get_or_create_farmer("inspector", name)
        if store.diary_deletion_pending(key):
            continue
        store.grant_consent(key, ConsentScope.MEMORY, version="synthetic", language="en")
        store.set_language(key, "en")
        plots = memory.list_plots(key)
        plot = plots[0] if plots else memory.Plot(uuid4().hex, "Gosaba", name, crop, day)
        if not plots:
            memory.save_plot(key, plot)
        if not memory.list_work(key, plot.plot_id):
            memory.save_work(
                key, plot, memory.Work(uuid4().hex, plot.plot_id, note, "2026-12-01", True)
            )
        store.complete_onboarding(key)
        diary.handle(name, text="/diary")
        diary.handle(name, text="water check")


def main() -> None:
    path = Path(".env.inspector")
    if not path.exists():
        with path.open("x", encoding="utf8") as file:
            file.write(
                f"ADMIN_TOKEN={token_hex(32)}\nINSPECTOR_PASSWORD={token_hex(12)}\n"
                "INSPECTOR_ORIGIN=http://127.0.0.1:3080\n"
                "INSPECTOR_API_URL=http://127.0.0.1:8088\nDEMO_MODE=true\n"
            )
    load_dotenv(path, override=True)
    settings = get_settings()
    settings.database_url = "sqlite:///./inspector.db"
    settings.demo_farmer_ids = []
    if not settings.demo_mode or not settings.admin_token:
        raise RuntimeError("Check .env.inspector")
    command.upgrade(Config("alembic.ini"), "head")
    seed(OperationalStore.from_settings(settings))
    uvicorn.run("app.main:app", host="127.0.0.1", port=8088, access_log=False)


if __name__ == "__main__":
    main()
