"""West Bengal AGMARKNET quotes. Prices are integer paise per quintal."""

import csv
import hashlib
import json
import logging
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import monotonic

import httpx
from cryptography.fernet import InvalidToken
from sqlalchemy import delete, or_, select, update

from app.db.models import ConsentScope, MarketPrice, PriceWatch, utc_now
from app.scheduler import rozbhav
from app.scheduler.followups import local
from app.scheduler.market_labels import label, number

RESOURCE = "9ef84268-d588-465a-a308-a864a43d0070"
API = "https://api.data.gov.in/resource/" + RESOURCE
SOURCE = "https://data.gov.in/apis/" + RESOURCE
CROPS = {"paddy": ("ধান", "Paddy"), "rice": ("চাল", "Rice"), "potato": ("আলু", "Potato")}


def crop_group(name):
    return name.casefold().split("(")[0].strip()


def price(value):
    # Decimal accepts underscores and exponents. Reject those and fractional
    # paise before arithmetic can round them into an apparently valid amount.
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2}0*)?", str(value)):
        raise ValueError("Unexpected price format")
    amount = Decimal(str(value))
    if not 0 < amount <= 1_000_000:
        raise ValueError("Unexpected price")
    return int(amount * 100)


def money(paise, t):
    return number("₹" + format(Decimal(paise) / 100, ",.2f").removesuffix(".00"), t)


def parse(row, today):
    data = {
        str(k).strip().lower().replace(" ", "_"): str(v).strip()
        for k, v in row.items()
        if v is not None
    }
    if data.get("state", "").casefold() != "west bengal":
        return None
    fields = [data[k] for k in ("district", "market", "commodity", "variety", "grade")]
    if crop_group(fields[2]) not in CROPS or any(
        not x or len(x) > 100 or not x.isprintable() for x in fields
    ):
        return None
    day = datetime.strptime(data["arrival_date"].replace("-", "/"), "%d/%m/%Y").date()
    if not today - timedelta(days=30) <= day <= today:
        return None
    low, high, modal = [price(data[k]) for k in ("min_price", "max_price", "modal_price")]
    if not low <= modal <= high:
        return None
    key = hashlib.sha256(json.dumps([x.casefold() for x in fields]).encode()).hexdigest()
    return {
        "series": key,
        "day": day,
        "district": fields[0],
        "market": fields[1],
        "crop": fields[2],
        "variety": fields[3],
        "grade": fields[4],
        "low": low,
        "high": high,
        "modal": modal,
    }


def fetch(key):
    """Fetch state pages once for all subscribers. Never log the request URL."""
    rows = []
    with httpx.Client(timeout=15) as client:
        for _ in range(20):
            response = client.get(
                API,
                params={
                    "api-key": key,
                    "format": "json",
                    "filters[state]": "West Bengal",
                    "offset": len(rows),
                    "limit": 1000,
                },
            )
            response.raise_for_status()
            data = response.json()
            batch = data["records"]
            if not isinstance(batch, list):
                raise TypeError("Invalid price response")
            rows.extend(batch)
            if len(rows) >= int(data["total"]):
                return rows
            if not batch:
                break
    raise ValueError("Incomplete price response")


def lot(q, t):
    return " · ".join(label(value, t) for value in (q.crop, q.variety, q.grade))


def describe(q, previous, t):
    lines = [
        f"{label(q.market, t)} · {label(q.district, t)}",
        lot(q, t),
        number(q.day.strftime("%d/%m/%Y"), t)
        + " · "
        + t("প্রচলিত দর", "Modal price")
        + f" {money(q.modal, t)}"
        + t("/কুইন্টাল", "/quintal"),
        t("সর্বনিম্ন–সর্বোচ্চ", "Low–high") + f" · {money(q.low, t)}–{money(q.high, t)}",
    ]
    if previous:
        diff = q.modal - previous.modal
        sign = "+" if diff > 0 else "−" if diff < 0 else ""
        lines.append(
            t("আগের দর", "Previous quote")
            + f" ({number(previous.day.strftime('%d/%m'), t)}) · {money(previous.modal, t)} ({sign}{money(abs(diff), t)})"
        )
    if q.provider == "rozbhav":
        lines.append(
            t("অ্যাগমার্কনেট · রোজ ভাব · ", "AGMARKNET · Roz Bhav · ") + rozbhav.url(q.district)
        )
    else:
        lines.append(t("অ্যাগমার্কনেট · ", "AGMARKNET · ") + SOURCE)
    return "\n".join(lines)


class Markets:
    def __init__(self, store, clock=utc_now):
        self.store = store
        self.clock = clock
        self.sessions = store._sessions
        self.next_backup = 0

    def refresh(self, key):
        """Prefer the government feed. Avoid repeatedly fetching daily mirror pages."""
        log = logging.getLogger(__name__)
        if key:
            try:
                rows = fetch(key)
                if self.ingest(rows, fresh_only=True):
                    return "ogd"
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                log.warning("Government price feed unavailable (%s)", type(exc).__name__)
        if monotonic() < self.next_backup:
            return "cached"
        try:
            backup = rozbhav.fetch()
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            log.warning("Backup price feed unavailable (%s)", type(exc).__name__)
            return "cached"
        count = self.ingest(backup, provider="rozbhav", fresh_only=True)
        if count:
            self.next_backup = monotonic() + 6 * 3600
            return "rozbhav"
        log.warning("No usable backup quotes")
        return "cached"

    def today(self):
        return local(self.clock()).date()

    def ingest(self, rows, *, provider="ogd", fresh_only=False):
        today = self.today()
        unique = {}
        for row in rows:
            try:
                q = parse(row, today)
            except (KeyError, ValueError, InvalidOperation, AttributeError, OverflowError):
                continue
            if q:
                q["provider"] = provider
                k = (q["series"], q["day"])
                unique[k] = q if unique.get(k, q) == q else None
        with self.sessions.begin() as db:
            db.execute(delete(MarketPrice).where(MarketPrice.day < today - timedelta(days=30)))
            for (series, day), q in unique.items():
                if provider == "rozbhav":
                    old = db.get(MarketPrice, (series, day))
                    if old and old.provider == "ogd":
                        continue
                if q:
                    db.merge(MarketPrice(**q))
                else:
                    db.execute(
                        delete(MarketPrice).where(
                            MarketPrice.series == series, MarketPrice.day == day
                        )
                    )
        return sum(
            1
            for q in unique.values()
            if q and (not fresh_only or q["day"] >= today - timedelta(days=1))
        )

    def latest(self):
        today = self.today()
        with self.sessions() as db:
            rows = db.scalars(
                select(MarketPrice)
                .where(MarketPrice.day.between(today - timedelta(days=1), today))
                .order_by(MarketPrice.day.desc())
            )
            quotes = {}
            for row in rows:
                quotes.setdefault(row.series, row)
        return quotes

    def previous(self, q):
        with self.sessions() as db:
            return db.scalar(
                select(MarketPrice)
                .where(MarketPrice.series == q.series, MarketPrice.day < q.day)
                .order_by(MarketPrice.day.desc())
                .limit(1)
            )

    def get(self, farmer):
        with self.sessions() as db:
            return db.get(PriceWatch, farmer)

    def allowed(self, farmer):
        return self.store.has_consent(
            farmer, ConsentScope.MEMORY
        ) and not self.store.diary_deletion_pending(farmer)

    def enable(self, farmer, user, series, target):
        if (
            not self.allowed(farmer)
            or self.store.find_farmer("telegram", user) != farmer
            or not 0 < target <= 100_000_000
        ):
            raise ValueError("Invalid price subscription")
        token = self.store.delivery_cipher.encrypt(user.encode()).decode()
        with self.sessions.begin() as db:
            old = db.get(PriceWatch, farmer)
            db.merge(
                PriceWatch(
                    farmer_id=farmer,
                    series=series,
                    target=target,
                    destination=token,
                    last_day=old.last_day if old and old.series == series else None,
                )
            )

    def stop(self, farmer):
        with self.sessions.begin() as db:
            db.execute(delete(PriceWatch).where(PriceWatch.farmer_id == farmer))

    def pending(self):
        if not 8 <= local(self.clock()).hour < 20:
            return []
        quotes = self.latest()
        with self.sessions() as db:
            return [
                (watch, q)
                for watch in db.scalars(select(PriceWatch))
                if (q := quotes.get(watch.series))
                and q.modal >= watch.target
                and (not watch.last_day or q.day > watch.last_day)
            ]

    def claim(self, watch, q):
        now = local(self.clock())
        if (
            not 8 <= now.hour < 20
            or not self.allowed(watch.farmer_id)
            or watch.series != q.series
            or q.modal < watch.target
        ):
            return None
        if not now.date() - timedelta(days=1) <= q.day <= now.date():
            return None
        try:
            user = self.store.delivery_cipher.decrypt(watch.destination.encode()).decode()
        except (InvalidToken, UnicodeError):
            return None
        if not user.isdecimal() or self.store.find_farmer("telegram", user) != watch.farmer_id:
            return None
        english = self.store.language(watch.farmer_id) == "en"

        def t(bn, en):
            return en if english else bn

        text = (
            t("দর লক্ষ্যে পৌঁছেছে", "Price target reached")
            + " · "
            + money(watch.target, t)
            + "\n"
            + describe(q, self.previous(q), t)
            + "\n/market off"
            + t(
                "\nআজ বাজারে যাওয়ার আগে স্থানীয় দর মিলিয়ে নিন।",
                "\nConfirm the local price before travelling to market today.",
            )
        )
        with self.sessions.begin() as db:
            current = db.scalar(
                select(MarketPrice)
                .where(MarketPrice.series == q.series)
                .order_by(MarketPrice.day.desc())
                .limit(1)
            )
            # A correction can change the range or source without moving the modal price.
            if not current or any(
                getattr(current, field) != getattr(q, field)
                for field in ("day", "low", "modal", "high", "provider")
            ):
                return None
            changed = db.execute(
                update(PriceWatch)
                .where(
                    PriceWatch.farmer_id == watch.farmer_id,
                    PriceWatch.destination == watch.destination,
                    PriceWatch.series == q.series,
                    or_(PriceWatch.last_day.is_(None), PriceWatch.last_day < q.day),
                )
                .values(last_day=q.day)
            )
            return (int(user), text) if changed.rowcount == 1 else None


if __name__ == "__main__":
    import argparse

    from app.config import get_settings
    from app.db.store import OperationalStore

    parser = argparse.ArgumentParser(description="Load a trusted data.gov.in daily mandi CSV")
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as src:
        print(
            "Quotes loaded",
            Markets(OperationalStore.from_settings(get_settings())).ingest(csv.DictReader(src)),
        )
