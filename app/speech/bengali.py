"""Normalize only in the relevant conversational context."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml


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
        months = [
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
        ]
        match = re.fullmatch(r"(\d{1,2}) (\S+) (\d{4})", value)
        if match and match[2] in list(map(clean, months)):
            month = list(map(clean, months)).index(match[2]) + 1
            return f"{match[1]}/{month:02}/{match[3]}"
    return value


def spoken_reply(text: str) -> str:
    """Keep the cited step audible. Leave links and the full record in chat."""
    if "https://" in text:
        text = text.splitlines()[-1]
        text = re.sub(r"^\d{4}-\d{2}-\d{2} · ", "আজ ", text)
    if len(text) > 200 or text.count("\n") > 6:
        return "বিস্তারিত তথ্য বার্তায় দেখুন। ঠিক আছে কি না মিলিয়ে নিন।"
    return "। ".join(part for part in text.splitlines() if part).replace(" · ", " ")
