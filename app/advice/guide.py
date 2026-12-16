"""Small bilingual West Bengal field guide. Only approved question forms match."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from app.admin import trace
from app.memory import Plot, Work


@dataclass(frozen=True)
class Passage:
    crops: tuple[str, ...]
    publisher: str
    url: str
    bn: str
    en: str


GUIDE = (
    Passage(
        (
            "rice",
            "paddy",
            "aman rice",
            "boro rice",
            "aus rice",
            "ধান",
            "আমন ধান",
            "বোরো ধান",
            "আউশ ধান",
        ),
        "IRRI · Rice Knowledge Bank",
        "https://rkb-odisha.in/wp-content/uploads/2024/09/good-water-management-practices-english.pdf",
        "জল বেরিয়ে যাওয়ার পথ খুঁজতে ধানজমির আলে ফাটল বা গর্ত আছে কি না দেখুন।",
        "Check the paddy bunds for cracks or holes where water could escape.",
    ),
    Passage(
        ("আলু", "potato", "potatoes"),
        "West Bengal IWD · p. 184",
        "https://www.wbiwd.gov.in/uploads/Final_ESMF_WBMIFMP.pdf#page=197",
        "জল জমে থাকা এড়াতে আলুর জমিতে কোথাও জল দাঁড়িয়ে আছে কি না দেখুন।",
        "Check the potato plot for standing water to spot waterlogging.",
    ),
)


def normalized(value: str) -> str:
    return unicodedata.normalize("NFC", " ".join(value.casefold().split()).strip(" ?।.!"))


def intent(text: str) -> str:
    """Identify clear reports but always collect the status by explicit choice."""
    value = normalized(text)
    if value in QUESTIONS or re.match(r"^আমি কি .*?(দেবো?|করবো?|দেখবো?)$", value):
        return "ask"
    if value.startswith(("did i ", "have i ", "আমি কি ", "কাজটা হয়েছে", "কাজ কি")):
        return "history"
    if (
        "?" not in text
        and re.search(
            r"^(?:i (?:plan to|will|checked|watered|irrigated|finished|completed) |i['’]ll )"
            r"|(?:করেছি|করব|করবো|দিয়েছি|দিয়েছিলাম|দেব|দেবো|দেখেছি|দেখব|দেখবো)$",
            value,
        )
        and not re.search(r"কী|কি |কত|কখন|কেন|কেমন|কোন", value)
    ):
        return "work"
    return "ask"


QUESTIONS = {
    normalized(q)
    for q in (
        "জল",
        "সেচ",
        "পানি",
        "জল দেব কি",
        "সেচ দেব কি",
        "আমি কি সেচ দেব",
        "আমি কি আজ সেচ দেব",
        "আমি কি জল দেব",
        "আমি কি আজ জল দেব",
        "আজ কী দেখব",
        "আজ কি দেখব",
        "আজ কী করব",
        "এখন কী করব",
        "জল নিয়ে কী দেখব",
        "জমিতে জল দেব কি",
        "water",
        "irrigation",
        "water check",
        "should i irrigate",
        "should i water today",
        "what should i check today",
        "what should i do today",
        "what should i check",
    )
}


def emergency(text: str) -> bool:
    return bool(
        re.search(
            r"poison|swallowed|dizz|vomit|faint|breathless|trouble breathing|feel sick|unconscious|"
            r"বিষ খে|বিষক্রিয়া|বমি|মাথা ঘুর|শ্বাসকষ্ট|অজ্ঞান|অসুস্থ",
            normalized(text),
        )
    )


def outcome_label(value: str, t) -> str:
    return {
        "better": t("উন্নতি হয়েছে", "Better"),
        "same": t("একই আছে", "No change"),
        "worse": t("অবস্থা খারাপ", "Worse"),
        "notyet": t("এখনও হয়নি", "Not done yet"),
    }[value]


def line(work: Work, t) -> str:
    state = t("হয়েছে", "Completed") if work.done else t("পরিকল্পনা", "Planned")
    if work.planned and work.done:
        state = t("পরিকল্পিত কাজ হয়েছে", "Planned task completed")
    result = f"{work.day} · {state} · {work.note}"
    if work.previous_outcome:
        result += f"\n{work.previous_reported_on} · {outcome_label(work.previous_outcome, t)}"
    if work.outcome:
        result += f"\n{work.reported_on} · {outcome_label(work.outcome, t)}"
    return result


def answer(plot: Plot, records: list[Work], question: str, today: date, t) -> str:
    passage = next((p for p in GUIDE if normalized(plot.crop) in map(normalized, p.crops)), None)
    heading = f"{plot.name} · {plot.crop} · {plot.village}"
    if not passage or normalized(question) not in QUESTIONS or not plot.sowing_date:
        trace.flag("Insufficient evidence")
        return (
            heading
            + "\n"
            + t(
                "নির্ভরযোগ্য উত্তর দেওয়ার মতো তথ্য নেই। আজ স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রে জিজ্ঞাসা করুন।",
                "I lack enough verified guidance or plot details. Ask your local agriculture office or KVK today.",
            )
        )
    history = [t("বোনা বা রোপণ", "Planted") + " · " + plot.sowing_date]
    latest = max(
        (w for w in records if w.outcome and w.day >= plot.sowing_date),
        key=lambda w: w.reported_on,
        default=None,
    )
    if latest and latest.outcome == "worse":
        trace.flag("Worsening condition referral")
        return "\n".join(
            [
                heading,
                line(latest, t),
                t(
                    "অবস্থা খারাপ হয়েছে বলে জানিয়েছেন। আজই স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রে যোগাযোগ করুন।",
                    "You reported worsening conditions. Contact your local agriculture office or KVK today.",
                ),
            ]
        )
    if latest:
        history.append(line(latest, t))
    trace.source(passage.url)
    for done in (True, False):
        candidates = [w for w in records if w.done == done]
        if candidates and candidates[0 if done else -1] != latest:
            history.append(line(candidates[0 if done else -1], t))
    return "\n".join(
        [
            heading,
            *history,
            "",
            f"{passage.publisher}\n{passage.url}",
            "",
            f"{today.isoformat()} · " + t(passage.bn, passage.en),
        ]
    )
