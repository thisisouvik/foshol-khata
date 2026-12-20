"""Demo-only inspector. Only explicitly disposable accounts may be inspected."""

import json
from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import select, update

from app import memory
from app.config import Settings, get_settings
from app.db.models import FollowUp, Identity, TurnTrace, utc_now
from app.db.store import OperationalStore, operational_engine
from app.scheduler.drills import Drills, gosaba
from app.scheduler.followups import ACTIVE, FollowUps, daytime, has_attempts_left, local

router = APIRouter(prefix="/admin", tags=["admin"])


async def require_admin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    x_admin_token: Annotated[str | None, Header()] = None,
) -> Settings:
    if not settings.demo_mode:
        raise HTTPException(404)
    peer = request.client.host if request.client else "unknown"
    attempts = request.app.state.invalid_tokens
    retry = attempts.take(peer, consume=False)
    if retry:
        raise HTTPException(429, headers={"Retry-After": str(retry)})
    if not settings.admin_token or not compare_digest(
        (x_admin_token or "").encode(), settings.admin_token.encode()
    ):
        retry = attempts.take(peer)
        if retry:
            raise HTTPException(429, headers={"Retry-After": str(retry)})
        raise HTTPException(401)
    if request.scope["path"].startswith("/admin/demo/"):
        retry = request.app.state.controls.take("inspector")
        if retry:
            raise HTTPException(429, headers={"Retry-After": str(retry)})
    return settings


AdminSettings = Annotated[Settings, Depends(require_admin)]


def connection(settings: AdminSettings):
    engine = operational_engine(settings.database_url)
    try:
        yield OperationalStore(engine, settings.identity_hash_secret.get_secret_value())
    except memory.DiaryMemoryError:
        raise HTTPException(503, "Geniffy unavailable. Retry the operation.") from None
    finally:
        engine.dispose()


Store = Annotated[OperationalStore, Depends(connection)]


def disposable(settings: Settings, store: OperationalStore):
    with store._sessions() as db:
        rows = db.execute(
            select(Identity.farmer_id, Identity.channel)
            .where(
                (Identity.channel == "inspector") | Identity.farmer_id.in_(settings.demo_farmer_ids)
            )
            .order_by(Identity.created_at)
        )
        return {key: channel for key, channel in rows}


def check(farmer_id: str, settings: AdminSettings, store: Store):
    if farmer_id not in disposable(settings, store):
        raise HTTPException(404)
    if not Drills(store).allowed(farmer_id):
        raise HTTPException(409, "Memory disabled or deletion pending.")


@router.get("/farmers")
def farmers(settings: AdminSettings, store: Store):
    return [
        {"id": key, "channel": channel, "pending": store.diary_deletion_pending(key)}
        for key, channel in disposable(settings, store).items()
        if Drills(store).allowed(key) or store.diary_deletion_pending(key)
    ]


@router.get("/farmers/{farmer_id}/memories", dependencies=[Depends(check)])
def get_farmer_memories(farmer_id: str, store: Store):
    rows = []
    for p in memory.list_plots(farmer_id):
        rows.append(
            {
                "day": p.sowing_date,
                "kind": "Plot",
                "title": p.name,
                "content": f"{p.crop} · {p.village}",
                "source": "plot:" + p.plot_id,
            }
        )
        for w in memory.list_work(farmer_id, p.plot_id):
            prefix = "" if w.matches(p) else "Archived · "
            if obs := w.observation:
                rows.append(
                    {
                        "day": obs.observed_on,
                        "kind": prefix + "Symptom",
                        "title": p.name,
                        "content": f"{obs.crop} · {w.note}",
                        "source": "work:" + w.event_id,
                    }
                )
                if not obs.treatment:
                    continue
            rows.append(
                {
                    "day": w.day,
                    "kind": prefix
                    + ("Reported treatment" if obs else "Completed" if w.done else "Planned"),
                    "title": p.name,
                    "content": obs.treatment if obs else w.note,
                    "source": "work:" + w.event_id,
                }
            )
            if w.outcome:
                rows.append(
                    {
                        "day": w.reported_on,
                        "kind": prefix + "Outcome",
                        "title": p.name,
                        "content": w.outcome,
                        "source": "work:" + w.event_id,
                    }
                )
    if Drills(store).has_records(farmer_id):
        for r in memory.list_damage(farmer_id):
            rows.append(
                {
                    "day": r.day,
                    "kind": "SIMULATED",
                    "title": r.plot_name,
                    "content": f"{r.crop} · Damage: {r.level}",
                    "source": f"drill:{r.drill_id}:{r.plot_id}",
                }
            )
    rows.sort(key=lambda r: r["day"] or "", reverse=True)
    return {"farmer_id": farmer_id, "space": memory.space_for(farmer_id), "memories": rows}


@router.post("/farmers/{farmer_id}/search", dependencies=[Depends(check)])
def search(farmer_id: str, body: dict[str, str]):
    query = body.get("query", "").strip()
    if not 1 <= len(query) <= 200:
        raise HTTPException(422)
    return memory.search(farmer_id, query)


@router.get("/farmers/{farmer_id}/briefing", dependencies=[Depends(check)])
def briefing(farmer_id: str):
    return {
        "briefing": memory.recall(
            farmer_id, "Summarize the farmer's plots, crops and recent field work."
        )
    }


@router.get("/farmers/{farmer_id}/trace", dependencies=[Depends(check)])
def get_farmer_trace(farmer_id: str, store: Store):
    with store._sessions() as db:
        rows = db.scalars(
            select(TurnTrace)
            .where(TurnTrace.farmer_id == farmer_id)
            .order_by(TurnTrace.id.desc())
            .limit(50)
        )
        return {
            "farmer_id": farmer_id,
            "traces": [
                {"id": r.id, "at": local(r.created_at), **json.loads(r.details)} for r in rows
            ],
        }


@router.post("/demo/reset")
def demo_reset(farmer_id: str, confirm: str, settings: AdminSettings, store: Store):
    if farmer_id not in disposable(settings, store):
        raise HTTPException(404)
    if confirm != farmer_id:
        raise HTTPException(409, "Confirm the selected test farmer.")
    store.begin_diary_deletion(farmer_id)
    if Drills(store).has_records(farmer_id):
        memory.forget("drill_" + farmer_id)
    memory.forget(farmer_id)
    store.delete_farmer(farmer_id)
    return {"status": "erased", "farmer_id": farmer_id}


@router.post("/demo/followup-now", dependencies=[Depends(check)])
def demo_followup_now(farmer_id: str, store: Store):
    if not FollowUps(store).allowed(farmer_id):
        raise HTTPException(409, "Reminder consent required.")
    now = utc_now()
    with store._sessions.begin() as db:
        eligible = (
            FollowUp.farmer_id == farmer_id,
            FollowUp.state.in_(ACTIVE),
            has_attempts_left(),
            FollowUp.destination.is_not(None),
        )
        job = (
            select(FollowUp.event_id)
            .where(*eligible)
            .order_by(FollowUp.due_at)
            .limit(1)
            .scalar_subquery()
        )
        changed = db.execute(
            update(FollowUp)
            .where(FollowUp.event_id == job)
            .values(due_at=daytime(now))
            .execution_options(synchronize_session=False)
        )
        if not changed.rowcount:
            raise HTTPException(409, "No pending reminder for this farmer.")
    return {"status": "queued", "due": local(daytime(now))}


@router.post("/demo/alert")
def demo_alert(
    region: str,
    settings: AdminSettings,
    store: Store,
    event_id: Annotated[str, Query(pattern=r"^[a-zA-Z0-9_-]{1,48}$")] = "gosaba-practice",
    farmer_id: str | None = None,
):
    """The legacy region-wide endpoint accepts only explicit one-use enrolments."""
    if not gosaba(region):
        raise HTTPException(422, "SIMULATED drills only support Gosaba.")
    if farmer_id is not None:
        check(farmer_id, settings, store)
    count = Drills(store).inject(event_id, farmer_id)
    return {
        "status": "queued" if count else "no_new_deliveries",
        "action": "SIMULATED cyclone",
        "region": "Gosaba",
        "event_id": event_id,
        "simulated": True,
        "queued": count,
    }
