"""Opt-in, plot-specific rain outlooks. All persisted timestamps are naive UTC."""

import json
import math
from dataclasses import dataclass
from datetime import date, timedelta

import httpx
from cryptography.fernet import InvalidToken
from sqlalchemy import delete, select, update

from app import memory
from app.db.models import ConsentScope, WeatherWatch, utc_now
from app.db.store import OperationalStore
from app.scheduler.followups import DAY, local, morning

Point = tuple[float, float]


def regional_point(lat: float, lon: float) -> Point:
    # Bounding box for the West Bengal pilot, not a state boundary check.
    if not (21.4 <= lat <= 27.3 and 85.7 <= lon <= 90):
        raise ValueError("Outside pilot area")
    return round(lat, 1), round(lon, 1)


@dataclass(frozen=True)
class Outlook:
    day: date
    chance: int
    mm: float

    @property
    def wet(self):
        return self.chance >= 60 or self.mm >= 10


def forecast(point: Point, day: date) -> Outlook:
    response = httpx.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": point[0],
            "longitude": point[1],
            "timezone": "Asia/Kolkata",
            "daily": "precipitation_probability_max,precipitation_sum",
            "forecast_days": 2,
        },
        timeout=5,
    )
    response.raise_for_status()
    data = response.json()
    try:
        daily = data["daily"]
        units = data["daily_units"]
        if (
            data["utc_offset_seconds"] != 19800
            or units["precipitation_sum"] != "mm"
            or units["precipitation_probability_max"] != "%"
        ):
            raise ValueError("Unexpected forecast units")
        dates = daily["time"]
        if (
            not isinstance(dates, list)
            or dates.count(day.isoformat()) != 1
            or any(
                not isinstance(daily[key], list) or len(daily[key]) != len(dates)
                for key in ("precipitation_probability_max", "precipitation_sum")
            )
        ):
            raise ValueError("Ambiguous forecast dates or values")
        index = dates.index(day.isoformat())
        chance = daily["precipitation_probability_max"][index]
        mm = daily["precipitation_sum"][index]
        if (
            type(chance) is not int
            or not 0 <= chance <= 100
            or type(mm) not in (float, int)
            or not math.isfinite(mm)
            or mm < 0
        ):
            raise ValueError("Incomplete forecast")
        return Outlook(day, chance, mm)
    except (IndexError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Missing forecast") from exc


def message(plot: memory.Plot, records: list[memory.Work], rain: Outlook, english: bool) -> str:
    records = [w for w in records if w.matches(plot)]
    day = rain.day.strftime("%d/%m/%Y")
    plan = next((w for w in records if not w.done and w.day == rain.day.isoformat()), None)
    lines = [
        f"{'🌧️' if rain.wet else '🌦️'} {plot.name} · {plot.crop} · {plot.village}",
        f"Tomorrow ({day} IST) · Peak hourly rain chance {rain.chance}% · Total {rain.mm:.1f} mm"
        if english
        else f"আগামীকাল ({day} IST) · ঘণ্টাভিত্তিক বৃষ্টির সর্বোচ্চ সম্ভাবনা {rain.chance}% · মোট {rain.mm:.1f} মিমি",
    ]
    if plan:
        lines.append(("Planned tomorrow · " if english else "আগামীকালের কাজ · ") + plan.note)
    last = next((w for w in records if w.done and w.day < rain.day.isoformat()), None)
    if last:
        lines.append(("Last completed" if english else "শেষ কাজ") + f" · {last.day} · {last.note}")
    elif not plan and plot.sowing_date:
        lines.append(("Planted · " if english else "রোপণ · ") + plot.sowing_date)
    lines.append(
        "Area forecast only · https://open-meteo.com/ · /weather"
        if english
        else "এলাকার পূর্বাভাস মাত্র · https://open-meteo.com/ · /weather"
    )
    if rain.wet:
        if plan:
            lines.append(
                "Review tomorrow’s plan tonight in /history."
                if english
                else "আজ সন্ধ্যায় /history থেকে আগামীকালের কাজটি দেখে নিন।"
            )
        else:
            lines.append(
                "Check local conditions before starting tomorrow’s work."
                if english
                else "আগামীকাল কাজ শুরুর আগে এলাকার পরিস্থিতি দেখে নিন।"
            )
    return "\n".join(lines)


class Weather:
    def __init__(self, store: OperationalStore, clock=utc_now):
        self.store = store
        self.clock = clock
        self.sessions = store._sessions

    def allowed(self, farmer):
        return self.store.has_consent(
            farmer, ConsentScope.MEMORY
        ) and not self.store.diary_deletion_pending(farmer)

    def enable(self, farmer, user, plot, point):
        if not self.allowed(farmer) or self.store.find_farmer("telegram", user) != farmer:
            raise ValueError("Invalid owner")
        encrypted = self.store.delivery_cipher.encrypt(
            json.dumps([user, regional_point(*point), plot.village]).encode()
        ).decode()
        now = local(self.clock())
        due = morning(now.date() + (DAY if now.hour >= 20 else timedelta()), 16)
        with self.sessions.begin() as db:
            previous = db.get(WeatherWatch, (farmer, plot.plot_id))
            if previous:
                due = max(previous.due_at, due)
            db.merge(
                WeatherWatch(
                    farmer_id=farmer, plot_id=plot.plot_id, encrypted=encrypted, due_at=due
                )
            )

    def stop(self, farmer, plot_id=None):
        stmt = delete(WeatherWatch).where(WeatherWatch.farmer_id == farmer)
        if plot_id is not None:
            stmt = stmt.where(WeatherWatch.plot_id == plot_id)
        with self.sessions.begin() as db:
            db.execute(stmt)

    def get(self, farmer, plot_id):
        with self.sessions() as db:
            return db.get(WeatherWatch, (farmer, plot_id))

    def saved_point(self, job, village):
        try:
            _, point, previous = json.loads(
                self.store.delivery_cipher.decrypt(job.encrypted.encode())
            )
        except (InvalidToken, ValueError):
            return None
        return tuple(point) if village == previous else None

    def due(self):
        now = self.clock()
        if not 16 <= local(now).hour < 20:
            return []
        with self.sessions() as db:
            return list(
                db.scalars(
                    select(WeatherWatch)
                    .where(WeatherWatch.due_at <= now)
                    .order_by(WeatherWatch.due_at)
                    .limit(10)
                )
            )

    def reserve(self, job):
        # Lease before external calls. Replaced or cancelled subscriptions never match.
        now = self.clock()
        if not self.allowed(job.farmer_id) or not 16 <= local(now).hour < 20:
            return None
        retry = now + timedelta(minutes=15)
        if not self.advance(job, retry):
            return None
        job.due_at = retry
        user, point, village = json.loads(
            self.store.delivery_cipher.decrypt(job.encrypted.encode())
        )
        if not user.isdecimal() or self.store.find_farmer("telegram", user) != job.farmer_id:
            return None
        return int(user), tuple(point), village

    def advance(self, job, due):
        with self.sessions.begin() as db:
            return (
                db.execute(
                    update(WeatherWatch)
                    .where(
                        WeatherWatch.farmer_id == job.farmer_id,
                        WeatherWatch.plot_id == job.plot_id,
                        WeatherWatch.encrypted == job.encrypted,
                        WeatherWatch.due_at == job.due_at,
                    )
                    .values(due_at=due)
                ).rowcount
                == 1
            )

    def prepare(self, job, point, village, cache):
        day = local(self.clock()).date() + DAY
        key = (point, day)
        if key not in cache:
            cache[key] = forecast(point, day)
        rain = cache[key]
        if not rain.wet:
            return day, None
        plot = next((p for p in memory.list_plots(job.farmer_id) if p.plot_id == job.plot_id), None)
        if not plot or plot.village != village:
            return day, None
        records = memory.list_work(job.farmer_id, plot.plot_id)
        return day, message(plot, records, rain, self.store.language(job.farmer_id) == "en")

    def finish(self, job, day):
        now = local(self.clock())
        return (
            16 <= now.hour < 20
            and day == now.date() + DAY
            and self.allowed(job.farmer_id)
            and self.advance(job, morning(day, 16))
        )
