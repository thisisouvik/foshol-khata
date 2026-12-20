"""Restart-safe Telegram check-ins. SQLite timestamps are naive UTC."""

from datetime import UTC, date, datetime, time, timedelta, timezone

from cryptography.fernet import InvalidToken
from sqlalchemy import case, select, update

from app import memory
from app.db.models import ConsentScope, FollowUp, utc_now
from app.db.store import OperationalStore

IST = timezone(timedelta(hours=5, minutes=30))
DAY = timedelta(days=1)
ACTIVE = ("pending", "revisit")
REVISIT_DAYS = {"same": 7, "notyet": 2}


def has_attempts_left():
    return FollowUp.attempts < case((FollowUp.state == "revisit", 1), else_=2)


def morning(day: date, hour: int = 9) -> datetime:
    return datetime.combine(day, time(hour), IST).astimezone(UTC).replace(tzinfo=None)


def local(now: datetime) -> datetime:
    return now.replace(tzinfo=UTC).astimezone(IST)


def daytime(now: datetime) -> datetime:
    clock = local(now)
    if clock.hour < 8:
        return morning(clock.date(), 8)
    if clock.hour >= 20:
        return morning(clock.date() + DAY, 8)
    return now


class FollowUps:
    def __init__(self, store: OperationalStore, clock=utc_now):
        self.store = store
        self.clock = clock
        self.sessions = store._sessions

    def allowed(self, farmer: str) -> bool:
        return (
            self.store.has_consent(farmer, ConsentScope.REMINDERS)
            and self.store.has_consent(farmer, ConsentScope.MEMORY)
            and not self.store.diary_deletion_pending(farmer)
        )

    def schedule(self, farmer: str, destination: str, work: memory.Work) -> datetime | None:
        if not destination or not self.allowed(farmer):
            return None
        day = max(local(self.clock()).date(), date.fromisoformat(work.day))
        if day == date.max:
            return None
        if obs := work.observation:
            if not obs.treatment or not obs.review_days:
                return None
            due = morning(date.fromisoformat(work.day) + obs.review_days * DAY)
            if due <= self.clock():
                return None
        else:
            due = morning(day + DAY)
        with self.sessions.begin() as db:
            if work.plan_id:
                db.execute(
                    update(FollowUp)
                    .where(FollowUp.farmer_id == farmer, FollowUp.event_id == work.plan_id)
                    .values(state="superseded", destination=None)
                )
            db.execute(
                self.store.insert(FollowUp)
                .values(
                    event_id=work.event_id,
                    farmer_id=farmer,
                    destination=destination,
                    plot_id=work.plot_id,
                    due_at=due,
                )
                .on_conflict_do_nothing()
            )
            return db.get(FollowUp, work.event_id).due_at

    def due(self) -> list[str]:
        now = self.clock()
        with self.sessions.begin() as db:
            ready = (FollowUp.state.in_(ACTIVE), FollowUp.due_at <= now)
            db.execute(
                update(FollowUp)
                .where(*ready, ~has_attempts_left())
                .values(state="unknown", destination=None)
            )
            if daytime(now) != now:
                db.execute(update(FollowUp).where(*ready).values(due_at=daytime(now)))
                return []
            return list(
                db.scalars(
                    select(FollowUp.event_id).where(*ready).order_by(FollowUp.due_at).limit(20)
                )
            )

    def get(self, event_id: str, farmer: str | None = None) -> FollowUp | None:
        with self.sessions() as db:
            job = db.get(FollowUp, event_id)
            if not job or job.state not in ACTIVE or (farmer and job.farmer_id != farmer):
                return None
        return job if self.allowed(job.farmer_id) else None

    def revisit(self, job: FollowUp, result: str) -> datetime | None:
        """Replace the unanswered reminder with a single explicitly requested check."""
        if job.state != "pending" or result not in REVISIT_DAYS or not self.allowed(job.farmer_id):
            return None
        due = morning(local(self.clock()).date() + REVISIT_DAYS[result] * DAY)
        with self.sessions.begin() as db:
            changed = db.execute(
                update(FollowUp)
                .where(
                    FollowUp.event_id == job.event_id,
                    FollowUp.state == "pending",
                    FollowUp.farmer_id == job.farmer_id,
                    FollowUp.attempts > 0,
                )
                .values(state="revisit", due_at=due, attempts=0)
            )
            return due if changed.rowcount == 1 else None

    def finish(self, job: FollowUp, state: str) -> None:
        with self.sessions.begin() as db:
            db.execute(
                update(FollowUp)
                .where(FollowUp.event_id == job.event_id, FollowUp.state == job.state)
                .values(state=state, destination=None)
            )

    def retrieve(self, job: FollowUp) -> tuple[memory.Plot, memory.Work] | None:
        plots = memory.list_plots(job.farmer_id)
        plot = next((p for p in plots if p.plot_id == job.plot_id), None)
        if not plot:
            return None
        records = memory.list_work(job.farmer_id, job.plot_id)
        work = next((w for w in records if w.event_id == job.event_id), None)
        if work and not work.matches(plot):
            self.finish(job, "superseded")
            return None
        if (
            job.state == "revisit"
            and work
            and work.outcome in REVISIT_DAYS
            and not work.previous_outcome
        ):
            return plot, work
        if not work or work.outcome or job.state == "revisit":
            self.finish(job, "answered" if work else "superseded")
            return None
        return plot, work

    def claim(self, job: FollowUp) -> int | None:
        """Reserve each send before I/O so an ambiguous timeout cannot replay it."""
        now = self.clock()
        if daytime(now) != now or not self.allowed(job.farmer_id) or job.state not in ACTIVE:
            return None
        try:
            user = self.store.delivery_cipher.decrypt(job.destination.encode()).decode()
            if not user.isdecimal() or self.store.find_farmer("telegram", user) != job.farmer_id:
                return None
        except (InvalidToken, UnicodeError, AttributeError):
            return None
        with self.sessions.begin() as db:
            changed = db.execute(
                update(FollowUp)
                .where(
                    FollowUp.event_id == job.event_id,
                    FollowUp.attempts == job.attempts,
                    has_attempts_left(),
                    FollowUp.state == job.state,
                    FollowUp.due_at <= now,
                )
                .values(attempts=job.attempts + 1, due_at=daytime(now + DAY))
            )
            return int(user) if changed.rowcount == 1 else None
