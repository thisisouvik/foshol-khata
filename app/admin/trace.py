"""Only operational metadata. Never record prompts, replies or Telegram identifiers."""

import json
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError

from app.db.models import ConsentScope, TurnTrace
from app.db.store import OperationalStore

_current: ContextVar[dict | None] = ContextVar("turn", default=None)


def flag(name: str) -> None:
    if trace := _current.get():
        trace["flags"].append(name)


def source(reference: str) -> None:
    if (trace := _current.get()) and reference not in trace["sources"]:
        trace["sources"].append(reference)


@contextmanager
def stage(name: str):
    trace = _current.get()
    if trace is None:
        yield
        return
    start = perf_counter()
    try:
        yield
    finally:
        trace["stages"].append({"name": name, "ms": round((perf_counter() - start) * 1000, 2)})


@contextmanager
def capture(store: OperationalStore, farmer: str, kind: str):
    if _current.get() is not None:
        yield
        return
    trace = {"kind": kind, "flags": [], "sources": [], "stages": []}
    token = _current.set(trace)
    start = perf_counter()
    try:
        yield
    finally:
        _current.reset(token)
        elapsed = (perf_counter() - start) * 1000
        trace["ms"] = round(elapsed, 2)
        other = elapsed - sum(s["ms"] for s in trace["stages"])
        trace["stages"].append({"name": "Conversation", "ms": round(max(0, other), 2)})
        try:
            if store.has_consent(farmer, ConsentScope.MEMORY) and not store.diary_deletion_pending(
                farmer
            ):
                with store._sessions.begin() as db:
                    db.add(TurnTrace(farmer_id=farmer, details=json.dumps(trace)))
                    db.flush()
                    own = TurnTrace.farmer_id == farmer
                    recent = select(TurnTrace.id).where(own).order_by(TurnTrace.id.desc()).limit(50)
                    db.execute(delete(TurnTrace).where(own, TurnTrace.id.not_in(recent)))
        except SQLAlchemyError:
            logging.getLogger(__name__).warning("Could not save demo trace")
