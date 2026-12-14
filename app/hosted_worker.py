"""Run migrations and exactly one Telegram poller per hosted database."""

import asyncio

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.channels.telegram import run_bot
from app.config import get_settings
from app.db.store import operational_engine


def acquire(connection: Connection) -> bool:
    # Session locks are released when the dedicated database connection closes.
    return bool(connection.scalar(text("SELECT pg_try_advisory_lock(716432081)")))


async def watch(connection: Connection) -> None:
    while True:
        await asyncio.sleep(15)
        # A dropped session means a new worker may now own the lock. Fail closed.
        await asyncio.to_thread(connection.execute, text("SELECT 1"))


async def serve(connection: Connection) -> None:
    async with asyncio.TaskGroup() as tasks:
        guard = tasks.create_task(watch(connection))
        try:
            await run_bot(check_only=False, heartbeat=None)
        finally:
            guard.cancel()


def main() -> None:
    settings = get_settings()
    if len(settings.identity_hash_secret.get_secret_value().encode()) < 32:
        raise SystemExit("Set a stable IDENTITY_HASH_SECRET of at least 32 bytes")
    engine = operational_engine(settings.database_url)
    if engine.dialect.name != "postgresql":
        raise SystemExit("Hosted worker requires PostgreSQL")
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            if not acquire(connection):
                raise SystemExit("Another poller owns the database lock. Waiting for restart.")
            command.upgrade(Config("alembic.ini"), "head")
            asyncio.run(serve(connection))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
