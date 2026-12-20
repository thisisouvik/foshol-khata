"""Normalize only in the relevant conversational context."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

MONTHS = (
    "জানুয়ারি",
    "ফেব্রুয়ারি",
    "মার্চ",
    "এপ্রিল",
    "মে",
    "জুন",
    "জুলাই",
    "আগস্ট",
    "সেপ্টেম্বর",
    "অক্টোবর",
    "নভেম্বর",
    "ডিসেম্বর",
)
DAYS = (
    "এক",
    "দুই",
    "তিন",
    "চার",
    "পাঁচ",
    "ছয়",
    "সাত",
    "আট",
    "নয়",
    "দশ",
    "এগারো",
    "বারো",
    "তেরো",
    "চোদ্দো",
    "পনেরো",
    "ষোলো",
    "সতেরো",
    "আঠারো",
    "উনিশ",
    "কুড়ি",
    "একুশ",
    "বাইশ",
    "তেইশ",
    "চব্বিশ",
    "পঁচিশ",
    "ছাব্বিশ",
    "সাতাশ",
    "আটাশ",
    "ঊনত্রিশ",
    "তিরিশ",
    "একত্রিশ",
)


def clean(text: str) -> str:
    return unicodedata.normalize("NFC", " ".join(text.split()).strip(" ।.,?!"))


@lru_cache(maxsize=1)
def glossary():
    source = Path(__file__).resolve().parents[2] / "kb" / "glossary_bn.yaml"
    entries = yaml.safe_load(source.read_text(encoding="utf-8"))
    canonical = {v: k for group in ("crops", "symptoms") for k, v in entries[group].items()}
    canonical.update(
        aman_paddy="আমন ধান", boro_paddy="বোরো ধান", water_check="আজ কী দেখব", irrigation="সেচ"
    )
    return {clean(k): canonical[v] for group in entries.values() for k, v in group.items()}


def normalize(text: str, context: str) -> str:
    value = clean(text)
    if context == "crop":
        crop = glossary().get(value, value)
        return crop if crop in ("আমন ধান", "বোরো ধান", "ধান", "আলু") else value
    if context == "question":
        return glossary().get(value, value)
    if context == "date":
        months = list(map(clean, MONTHS))
        match = re.fullmatch(r"(\d{1,2}) (\S+) (\d{4})", value)
        if match and match[2] in months:
            month = months.index(match[2]) + 1
            return f"{match[1]}/{month:02}/{match[3]}"
    return value


def _spoken_date(match: re.Match) -> str:
    day, month, year = match.groups()
    if not 1 <= int(day) <= 31 or not 1 <= int(month) <= 12:
        return match[0]
    digits = year.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    return f"{DAYS[int(day) - 1]} {MONTHS[int(month) - 1]} {digits}"


def spoken_reply(text: str, *, step: str = "") -> str:
    """Keep the cited step audible. Leave links and the full record in chat."""
    if step:
        # Only speak the bot's selected step, never a directive copied from a note.
        text = re.sub(r"(\d{2})/(\d{2})/(\d{4})", _spoken_date, step)
        text = text.replace("/history", "কাজের হিসাব").replace("/diary", "আমার খাতা")
        text = re.sub(r"^\d{4}-\d{2}-\d{2} · ", "আজ ", text)
    if "https://" in text:
        text = text.splitlines()[-1]
        text = re.sub(r"^\d{4}-\d{2}-\d{2} · ", "আজ ", text)
    if " · লক্ষণ · " in text and len(text) > 200:
        # Read the question or timed next step even when the full history is long.
        text = text.splitlines()[-1]
    if len(text) > 200 or text.count("\n") > 6:
        return "বিস্তারিত তথ্য বার্তায় দেখুন। ঠিক আছে কি না মিলিয়ে নিন।"
    return "। ".join(part for part in text.splitlines() if part).replace(" · ", " ")
