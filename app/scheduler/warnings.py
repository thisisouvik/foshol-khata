"""Relay public NDMA Sachet CAP notices for an explicitly chosen West Bengal district."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from xml.etree import ElementTree as ET

import httpx
from cryptography.fernet import InvalidToken
from sqlalchemy import delete, select, update

from app.db.models import ConsentScope, WarningWatch
from app.scheduler.followups import IST

PORTAL = "https://sachet.ndma.gov.in/"
BASE = PORTAL + "cap_public_website/"
INDEX = BASE + "rss/rss_west.xml"
DETAIL = BASE + "FetchXMLFile?identifier="
NS = "{urn:oasis:names:tc:emergency:cap:1.2}"
DISTRICTS = {
    "664": ("আলিপুরদুয়ার", "Alipurduar"),
    "305": ("বাঁকুড়া", "Bankura"),
    "307": ("বীরভূম", "Birbhum"),
    "308": ("কোচবিহার", "Cooch Behar"),
    "310": ("দক্ষিণ দিনাজপুর", "Dakshin Dinajpur"),
    "309": ("দার্জিলিং", "Darjeeling"),
    "312": ("হুগলি", "Hooghly"),
    "313": ("হাওড়া", "Howrah"),
    "314": ("জলপাইগুড়ি", "Jalpaiguri"),
    "703": ("ঝাড়গ্রাম", "Jhargram"),
    "702": ("কালিম্পং", "Kalimpong"),
    "315": ("কলকাতা", "Kolkata"),
    "316": ("মালদা", "Malda"),
    "319": ("মুর্শিদাবাদ", "Murshidabad"),
    "320": ("নদিয়া", "Nadia"),
    "303": ("উত্তর ২৪ পরগনা", "North 24 Parganas"),
    "704": ("পশ্চিম বর্ধমান", "Paschim Bardhaman"),
    "318": ("পশ্চিম মেদিনীপুর", "Paschim Medinipur"),
    "306": ("পূর্ব বর্ধমান", "Purba Bardhaman"),
    "317": ("পূর্ব মেদিনীপুর", "Purba Medinipur"),
    "321": ("পুরুলিয়া", "Purulia"),
    "304": ("দক্ষিণ ২৪ পরগনা", "South 24 Parganas"),
    "311": ("উত্তর দিনাজপুর", "Uttar Dinajpur"),
}


def field(node, name):
    return (node.findtext(NS + name) or "").strip()


def instant(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("CAP time has no offset")
    return stamp.astimezone(UTC)


@dataclass(frozen=True)
class Notice:
    identifier: str
    url: str
    sent: datetime
    start: datetime
    end: datetime
    districts: frozenset[str]
    language: str
    kind: str
    body: str

    def active(self, now):
        return self.sent <= now and self.start <= now < self.end

    def render(self, english):
        title = "Official district notice" if english else "জেলার সরকারি সতর্কবার্তা"
        dates = ("Issued", "Expires") if english else ("প্রকাশ", "মেয়াদ শেষ")
        return (
            f"⚠️ {title} · NDMA Sachet · {self.kind}\n{self.body}\n"
            f"{dates[0]} {self.sent.astimezone(IST):%d/%m/%Y %H:%M} IST\n"
            f"{dates[1]} {self.end.astimezone(IST):%d/%m/%Y %H:%M} IST\n"
            f"{self.url}\n{PORTAL} · /alerts off"
        )


def parse(xml, url, now):
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", xml, re.IGNORECASE):
        raise ValueError("Unexpected XML declaration")
    root = ET.fromstring(xml)  # noqa: S314
    if root.tag != NS + "alert":
        raise ValueError("Unexpected CAP format")
    kind = field(root, "msgType")
    if (
        field(root, "status") != "Actual"
        or field(root, "scope") != "Public"
        or kind not in ("Alert", "Update", "Cancel")
    ):
        return [], set()
    sent = instant(field(root, "sent"))
    identifier = field(root, "identifier")
    if sent > now or not identifier:
        return [], set()
    refs = {v.split(",")[1] for v in field(root, "references").split() if v.count(",") == 2}
    notices = []
    if kind == "Cancel":
        return [], refs
    for info in root.findall(NS + "info"):
        lang = field(info, "language").lower().split("-")[0]
        if lang not in ("en", "bn") or not field(info, "expires"):
            continue
        start = instant(field(info, "effective")) if field(info, "effective") else sent
        end = instant(field(info, "expires"))
        codes = frozenset(
            field(g, "value")
            for g in info.iter(NS + "geocode")
            if field(g, "valueName").casefold() == "lgd district code"
        )
        headline = field(info, "headline") or field(info, "description")
        if not codes or not headline:
            continue
        area = ", ".join(field(a, "areaDesc") for a in info.findall(NS + "area"))
        body = "\n".join(
            filter(
                None,
                [
                    field(root, "sender"),
                    field(info, "event") + " · " + field(info, "severity"),
                    area,
                    headline,
                    field(info, "instruction"),
                ],
            )
        )
        if len(body) > 3000:
            body = (
                field(info, "event")
                + " · "
                + area[:250]
                + "\n"
                + (
                    "See full official bulletin below."
                    if lang == "en"
                    else "নিচের লিঙ্কে সম্পূর্ণ বিজ্ঞপ্তি পড়ুন।"
                )
            )
        notices.append(Notice(identifier, url, sent, start, end, codes, lang, kind, body))
    return notices, refs


class Sachet:
    def __init__(self):
        self.cache = {}

    def read(self, client, url):
        tag, data = self.cache.get(url, (None, None))
        with client.stream("GET", url, headers={"If-None-Match": tag} if tag else {}) as r:
            if r.status_code == 304 and data is not None:
                return data
            r.raise_for_status()
            raw = bytearray()
            for part in r.iter_bytes():
                raw.extend(part)
                if len(raw) > 1_000_000:
                    raise ValueError("Oversized bulletin")
            data = raw.decode("utf-8-sig")
            self.cache[url] = (r.headers.get("etag"), data)
            return data

    def refresh(self, now):
        notices = []
        replaced = set()
        with httpx.Client(timeout=6) as client:
            index = self.read(client, INDEX)
            if "West Bengal" not in index:
                raise ValueError("Unexpected state feed")
            ids = dict.fromkeys(re.findall(re.escape(DETAIL) + r"([0-9]{1,32})(?![0-9])", index))
            urls = [DETAIL + i for i in list(ids)[:30]]
            self.cache = {k: v for k, v in self.cache.items() if k in [INDEX, *urls]}
            for url in urls:
                entries, refs = parse(self.read(client, url), url, now)
                notices.extend(entries)
                replaced.update(refs)
        return [n for n in notices if n.identifier not in replaced and n.active(now)]


class Warnings:
    def __init__(self, store):
        self.store = store
        self.feed = Sachet()

    def get(self, farmer):
        with self.store._sessions() as db:
            return db.get(WarningWatch, farmer)

    def stop(self, farmer):
        with self.store._sessions.begin() as db:
            db.execute(delete(WarningWatch).where(WarningWatch.farmer_id == farmer))

    def allowed(self, farmer):
        return self.store.has_consent(
            farmer, ConsentScope.MEMORY
        ) and not self.store.diary_deletion_pending(farmer)

    def enable(self, farmer, user, code):
        if (
            code not in DISTRICTS
            or not self.allowed(farmer)
            or self.store.find_farmer("telegram", user) != farmer
        ):
            raise ValueError("Invalid district subscription")
        token = self.store.delivery_cipher.encrypt(user.encode()).decode()
        with self.store._sessions.begin() as db:
            db.merge(WarningWatch(farmer_id=farmer, district=code, destination=token))

    def pending(self):
        with self.store._sessions() as db:
            rows = list(db.scalars(select(WarningWatch)))
        if not rows:
            return []
        entries = self.feed.refresh(datetime.now(UTC))
        if not entries:
            return []
        jobs = []
        for row in rows:
            lang = self.store.language(row.farmer_id) or "bn"
            chosen = {}
            for entry in entries:
                if row.district in entry.districts and (
                    entry.identifier not in chosen or entry.language == lang
                ):
                    chosen[entry.identifier] = entry
            jobs.extend((row, n, lang == "en") for n in chosen.values())
        return jobs

    def claim(self, row, notice):
        if (
            not self.allowed(row.farmer_id)
            or not notice.active(datetime.now(UTC))
            or row.district not in notice.districts
        ):
            return None
        try:
            user = self.store.delivery_cipher.decrypt(row.destination.encode()).decode()
        except (InvalidToken, UnicodeError):
            return None
        if not user.isdecimal() or self.store.find_farmer("telegram", user) != row.farmer_id:
            return None
        with self.store._sessions.begin() as db:
            current = db.get(WarningWatch, row.farmer_id)
            if not current or current.destination != row.destination:
                return None
            seen = json.loads(current.delivered)
            key = notice.identifier + "@" + notice.sent.isoformat()
            if key in seen:
                return None
            changed = db.execute(
                update(WarningWatch)
                .where(
                    WarningWatch.farmer_id == row.farmer_id,
                    WarningWatch.destination == row.destination,
                    WarningWatch.delivered == current.delivered,
                )
                .values(delivered=json.dumps([*seen[-63:], key]))
            )
            return int(user) if changed.rowcount else None
