"""Display labels for West Bengal market feeds. Never translate a stored series key."""

import re

from app.scheduler.warnings import DISTRICTS

_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_LABELS = {
    **{en.casefold(): bn for bn, en in DISTRICTS.values()},
    "apmc": "এপিএমসি",
    "market": "বাজার",
    "sadar": "সদর",
    "west": "পশ্চিম",
    "south 24-pgs": "দক্ষিণ ২৪ পরগনা",
    "north 24-pgs": "উত্তর ২৪ পরগনা",
    "medinipur e": "পূর্ব মেদিনীপুর",
    "medinipur": "মেদিনীপুর",
    "burdwan": "বর্ধমান",
    "coochbehar": "কোচবিহার",
    "hoogly": "হুগলি",
    "falakata": "ফালাকাটা",
    "bishnupur": "বিষ্ণুপুর",
    "khatra": "খাতড়া",
    "bolpur": "বোলপুর",
    "rampurhat": "রামপুরহাট",
    "sainthia": "সাঁইথিয়া",
    "baxirhat": "বক্সিরহাট",
    "dinhata": "দিনহাটা",
    "haldibari": "হলদিবাড়ি",
    "mathabhanga": "মাথাভাঙা",
    "mekhliganj": "মেখলিগঞ্জ",
    "toofanganj": "তুফানগঞ্জ",
    "balurghat": "বালুরঘাট",
    "gangarampur": "গঙ্গারামপুর",
    "karsiyang": "কার্শিয়াং",
    "matigara": "মাটিগাড়া",
    "siliguri": "শিলিগুড়ি",
    "champadanga": "চাঁপাডাঙা",
    "kalipur": "কালীপুর",
    "arambagh krishak bazar": "আরামবাগ কৃষক বাজার",
    "sheoraphuly": "শেওড়াফুলি",
    "nimdhighi": "নিমদিঘি",
    "ramkrishanpur": "রামকৃষ্ণপুর",
    "bara bazar": "বড়বাজার",
    "posta bazar": "পোস্তা বাজার",
    "gajol": "গাজোল",
    "samsi": "সামসি",
    "beldanga": "বেলডাঙা",
    "bethuadahari": "বেথুয়াডহরি",
    "chakdah": "চাকদহ",
    "kalyani": "কল্যাণী",
    "karimpur": "করিমপুর",
    "krishnanagar": "কৃষ্ণনগর",
    "ranaghat": "রানাঘাট",
    "barasat": "বারাসত",
    "asansol": "আসানসোল",
    "durgapur": "দুর্গাপুর",
    "ghatal": "ঘাটাল",
    "guskara": "গুসকরা",
    "kalna": "কালনা",
    "katwa": "কাটোয়া",
    "memari": "মেমারি",
    "tamluk": "তমলুক",
    "balarampur": "বলরামপুর",
    "diamond harbour": "ডায়মন্ড হারবার",
    "islampur": "ইসলামপুর",
    "raiganj": "রায়গঞ্জ",
    "baruipur": "বারুইপুর",
    "canning": "ক্যানিং",
    "dhupguri": "ধূপগুড়ি",
    "egra": "এগরা",
    "contai": "কাঁথি",
    "garbeta": "গড়বেতা",
    "indus": "ইন্দাস",
    "jangipur": "জঙ্গিপুর",
    "jiaganj": "জিয়াগঞ্জ",
    "pandua": "পাণ্ডুয়া",
    "pundibari": "পুণ্ডিবাড়ি",
    "paddy": "ধান",
    "dhan": "ধান",
    "rice": "চাল",
    "potato": "আলু",
    "jyoti": "জ্যোতি",
    "common": "সাধারণ",
    "fine": "সরু",
    "superfine": "অতি সরু",
    "super fine": "অতি সরু",
    "swarna masuri": "স্বর্ণ মসুরি",
    "new": "নতুন",
    "other": "অন্যান্য",
    "local": "স্থানীয়",
    "desi": "দেশি",
    "red": "লাল",
    "basmati": "বাসমতী",
    "ratnachudi": "রত্নচুড়ি",
    "sona mansoori non basmati": "সোনা মনসুরি (বাসমতী নয়)",
    "masuri": "মসুরি",
    "sona": "সোনা",
    "co.": "সিও",
    "i.r.": "আইআর",
    "faq": "এফএকিউ",
    "f.a.q.": "এফএকিউ",
    "grade a": "গ্রেড এ",
    "grade b": "গ্রেড বি",
    "grade range": "গ্রেড সীমা",
    "small": "ছোট",
    "medium": "মাঝারি",
    "large": "বড়",
}
# Match whole terms, longest first. Keep unknown names intact for identification.
_TERMS = re.compile(
    r"(?<![a-z])(?:"
    + "|".join(map(re.escape, sorted(_LABELS, key=len, reverse=True)))
    + r")(?![a-z])",
    re.IGNORECASE | re.ASCII,
)


def label(value, t):
    text = " ".join(value.split())
    bn = _TERMS.sub(lambda m: _LABELS[m[0].casefold()], text)
    return t(bn.translate(_DIGITS), value)


def number(value, t):
    text = str(value)
    return t(text.translate(_DIGITS), text)
