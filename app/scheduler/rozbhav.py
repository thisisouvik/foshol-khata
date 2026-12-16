"""Keyless backup using public, dated AGMARKNET lot tables on Roz Bhav."""

import html
import logging
import re
from datetime import datetime

import httpx

from app.scheduler.warnings import DISTRICTS

BASE = "https://rozbhav.in/mandi/west-bengal/"
log = logging.getLogger(__name__)


def url(district):
    return BASE + district.lower().replace(" ", "-") + "/"


def text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def district_rows(page, district):
    """Require an explicit market, date, unit and modal column. Ignore aggregates."""
    heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.DOTALL)
    if not heading or not text(heading[1]).casefold().startswith(
        f"mandi rates in {district} —".casefold()
    ):
        return
    for table in re.findall(r"<table\b[^>]*>(.*?)</table>", page, re.DOTALL):
        caption = re.search(r"<caption\b[^>]*>(.*?)</caption>", table, re.DOTALL)
        if not caption:
            continue
        meta = re.match(
            r"(.+?): prices of (\d{1,2} [A-Za-z]{3} \d{4}) in ₹ per quintal\b", text(caption[1])
        )
        if not meta:
            continue
        try:
            day = datetime.strptime(meta[2], "%d %b %Y").strftime("%d/%m/%Y")
        except ValueError:
            continue
        header = re.search(r"<thead\b[^>]*>(.*?)</thead>", table, re.DOTALL)
        if not header or " Min Max Modal " not in " " + text(header[1]) + " ":
            continue
        for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.DOTALL):
            label = re.search(r"<th\b[^>]*>(.*?)</th>", row, re.DOTALL)
            if not label:
                continue
            crop = re.search(r"<a\b[^>]*>(.*?)</a>", label[1], re.DOTALL)
            lot = re.search(r"<span\b[^>]*>(.*?)</span>", label[1], re.DOTALL)
            if not crop or not lot or " · " not in text(lot[1]):
                continue
            variety, grade = text(lot[1]).rsplit(" · ", 1)
            cells = [text(s) for s in re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.DOTALL)[:3]]
            if len(cells) != 3 or not all(re.fullmatch(r"₹[\d,]+(?:\.\d{1,2})?", v) for v in cells):
                continue
            low, high, modal = [v[1:].replace(",", "") for v in cells]
            yield dict_from_lot(
                district, meta[1], day, text(crop[1]), variety, grade, low, high, modal
            )


def dict_from_lot(district, market, day, crop, variety, grade, low, high, modal):
    return {
        "state": "West Bengal",
        "district": district,
        "market": market,
        "arrival_date": day,
        "commodity": crop,
        "variety": variety,
        "grade": grade,
        "min_price": low,
        "max_price": high,
        "modal_price": modal,
    }


def fetch():
    rows = []
    with httpx.Client(timeout=8) as client:
        index = client.get(BASE)
        index.raise_for_status()
        for _, district in DISTRICTS.values():
            link = url(district)
            if httpx.URL(link).path not in index.text:
                continue
            try:
                response = client.get(link)
                response.raise_for_status()
                rows.extend(district_rows(response.text, district))
            except httpx.HTTPError as exc:
                log.warning("Price backup failed for %s (%s)", district, type(exc).__name__)
    return rows
