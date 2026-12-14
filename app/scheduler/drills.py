"""Opt-in Gosaba exercise. This module cannot issue a real warning."""

import json
from datetime import datetime, timedelta
from uuid import uuid4

from cryptography.fernet import InvalidToken
from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert

from app import memory
from app.advice import guide
from app.db.models import ConsentScope, CycloneDrill, DrillEvent, utc_now
from app.db.store import OperationalStore
from app.scheduler.followups import daytime, local

ACTIVE = ("waiting", "queued", "issued", "review")
WINDOW = timedelta(hours=48)
SOURCE = "https://sachet.ndma.gov.in/DosDont"


def gosaba(name: str) -> bool:
    return guide.normalized(name) in ("gosaba", "গোসাবা")


def banner(t) -> str:
    return "SIMULATED · " + t("মহড়া, আসল সতর্কতা নয়", "Drill only, no real warning")


def severity(level: str, t) -> str:
    return {
        "none": t("ক্ষতি নেই", "No damage"),
        "some": t("কিছু ক্ষতি", "Some damage"),
        "severe": t("গুরুতর ক্ষতি", "Severe damage"),
    }[level]


def notice(issued_at: datetime, plots: list[memory.Plot], t) -> str:
    """Use only the curated observation, never an instruction to go outside."""
    lines = [
        banner(t),
        t("গোসাবা · কাল্পনিক ঘূর্ণিঝড়", "Gosaba · Fictional cyclone") + f" · {local(issued_at):%Y-%m-%d}",
        t(
            "এটি শুধু অনুশীলন। জমিতে যাবেন না।",
            "Practice from home. Do not visit a field for this drill.",
        ),
        t(
            "মহড়ায় প্রথমে নিরাপদে থাকুন। প্রশাসনের অনুমতি পাওয়ার আগে বাইরে যাবেন না।",
            "In this exercise, stay sheltered until officials give the all-clear.",
        ),
        "NDMA · " + SOURCE,
    ]
    for plot in plots[:4]:
        source = next(
            (
                p
                for p in guide.GUIDE
                if guide.normalized(plot.crop) in map(guide.normalized, p.crops)
            ),
            None,
        )
        lines.append(f"\n{plot.name} · {plot.crop}")
        if source:
            lines.extend(
                [
                    t("নিরাপদ হলে পরের ধাপ", "Next step only when safe")
                    + " · "
                    + t(source.bn, source.en),
                    source.publisher + " · " + source.url,
                ]
            )
        else:
            lines.append(
                t(
                    "নিরাপদ হলে স্থানীয় কৃষি দপ্তরে পরামর্শ নিন।",
                    "When safe, ask your local agriculture office for crop guidance.",
                )
            )
    if len(plots) > 4:
        lines.append(t("বাকি জমিগুলিও মহড়ায় আছে।", "Other matching plots are included too."))
    lines.append(
        t(
            "৪৮ ঘণ্টা পরের মহড়া · বন্ধ করতে /drill লিখুন।",
            "48-hour practice check · Use /drill to stop.",
        )
        + f"\n{local(daytime(issued_at + WINDOW)):%Y-%m-%d %H:%M} IST"
    )
    return "\n".join(lines)


class Drills:
    def __init__(self, store: OperationalStore, clock=utc_now):
        self.store = store
        self.sessions = store._sessions
        self.clock = clock

    def allowed(self, farmer: str) -> bool:
        return self.store.has_consent(
            farmer, ConsentScope.MEMORY
        ) and not self.store.diary_deletion_pending(farmer)

    def active(self, farmer: str) -> CycloneDrill | None:
        with self.sessions() as db:
            return db.scalar(
                select(CycloneDrill).where(
                    CycloneDrill.farmer_id == farmer, CycloneDrill.state.in_(ACTIVE)
                )
            )

    def has_records(self, farmer: str) -> bool:
        with self.sessions() as db:
            return (
                db.scalar(
                    select(CycloneDrill.id).where(
                        CycloneDrill.farmer_id == farmer, CycloneDrill.issued_at.is_not(None)
                    )
                )
                is not None
            )

    def plots(self, farmer: str, job: CycloneDrill | None = None) -> list[memory.Plot]:
        ids = set(json.loads(job.plots)) if job else None
        return [
            p
            for p in memory.list_plots(farmer)
            if gosaba(p.village) and (ids is None or p.plot_id in ids)
        ]

    def enroll(self, farmer: str, user: str, hosted: bool):
        if (
            not self.allowed(farmer)
            or self.active(farmer)
            or self.store.find_farmer("telegram", user) != farmer
        ):
            return None
        plots = self.plots(farmer)
        if not plots:
            return None
        now = self.clock()
        key = uuid4().hex
        job = CycloneDrill(
            id=key,
            farmer_id=farmer,
            event_id="private:" + key,
            state="waiting" if hosted else "issued",
            issued_at=None if hosted else now,
            due_at=now + timedelta(days=1) if hosted else daytime(now + WINDOW),
            destination=self.store.delivery_cipher.encrypt(user.encode()).decode(),
            plots=json.dumps([p.plot_id for p in plots]),
        )
        with self.sessions.begin() as db:
            db.add(job)
            db.flush()
            db.expunge(job)
        return job, plots

    def inject(self, event_id: str, farmer_id: str | None = None) -> int:
        """A hosted event consumes only existing, one-use Gosaba enrolments."""
        now = self.clock()
        key = "host:" + event_id
        with self.sessions.begin() as db:
            created = db.execute(
                insert(DrillEvent).values(event_id=key, issued_at=now).on_conflict_do_nothing()
            )
            if not created.rowcount:
                return 0
            waiting = update(CycloneDrill).where(
                CycloneDrill.state == "waiting", CycloneDrill.due_at > now
            )
            if farmer_id is not None:
                waiting = waiting.where(CycloneDrill.farmer_id == farmer_id)
            return db.execute(
                waiting.values(event_id=key, state="queued", due_at=daytime(now))
            ).rowcount

    def advance(self, job: CycloneDrill, state: str) -> bool:
        values = {"state": state, "destination": None}
        if state == "issued":
            now = self.clock()
            values.update(issued_at=now, due_at=daytime(now + WINDOW), destination=job.destination)
        with self.sessions.begin() as db:
            return bool(
                db.execute(
                    update(CycloneDrill)
                    .where(CycloneDrill.id == job.id, CycloneDrill.state == job.state)
                    .values(**values)
                ).rowcount
            )

    def due(self, hosted: bool) -> list[CycloneDrill]:
        now = self.clock()
        with self.sessions.begin() as db:
            db.execute(
                update(CycloneDrill)
                .where(CycloneDrill.state == "waiting", CycloneDrill.due_at <= now)
                .values(state="expired", destination=None)
            )
        if daytime(now) != now:
            return []
        with self.sessions() as db:
            query = select(CycloneDrill).where(
                CycloneDrill.state.in_(("queued", "issued")), CycloneDrill.due_at <= now
            )
            if not hosted:
                query = query.where(CycloneDrill.event_id.startswith("private:"))
            return list(db.scalars(query.order_by(CycloneDrill.due_at).limit(20)))

    def claim(self, job: CycloneDrill) -> int | None:
        now = self.clock()
        if (
            job.state not in ("queued", "issued")
            or job.due_at > now
            or daytime(now) != now
            or not self.allowed(job.farmer_id)
            or not job.destination
        ):
            return None
        try:
            user = self.store.delivery_cipher.decrypt(job.destination.encode()).decode()
        except (InvalidToken, UnicodeError):
            return None
        if not user.isdecimal() or self.store.find_farmer("telegram", user) != job.farmer_id:
            return None
        if self.advance(job, "issued" if job.state == "queued" else "review"):
            return int(user)
        return None

    def report(self, job: CycloneDrill, plot: memory.Plot, level: str) -> memory.DamageReport:
        return memory.DamageReport(
            job.id,
            plot.plot_id,
            plot.name,
            plot.crop,
            local(job.issued_at).date().isoformat(),
            level,
        )
