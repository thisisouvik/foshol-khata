"""Publish the approved profile separately from routine polling restarts."""

import asyncio

from aiogram import Bot

from app.config import get_settings

PROFILES = {
    "bn": (
        "ফসল খাতা 🌱 বাজারদর দেখুন, পছন্দের দরে খবর পান। জমির কাজ বাংলায় বলুন বা লিখুন।",
        (
            "📈 আপনার বাজারে আলুর দর কত?\n"
            "/market থেকে পশ্চিমবঙ্গের বাজারে ধান, চাল ও আলুর দর তুলনা করুন। প্রতি কুইন্টালে কত টাকা চান লিখুন। বাজারদর সেই দামে পৌঁছালে খবর পাবেন।\n\n"
            "🌱 জমি, ফসল, রোপণের তারিখ ও কাজের হিসাব রাখুন।\n"
            "🌦️ বৃষ্টির পূর্বাভাস ও জেলার সতর্কবার্তা পান।\n"
            "📋 /today থেকে আজ কী দেখবেন জানুন।\n\n"
            "বাংলায় বলুন বা লিখুন। ইংরেজিতেও লিখতে পারেন। তথ্য রাখার আগে আপনার অনুমতি নেওয়া হবে।\n\n"
            "শুরু করতে Start চাপুন। সব সুবিধা দেখতে /help লিখুন।"
        ),
    ),
    "en": (
        "Compare West Bengal mandi prices, set price alerts and track farm work in Bengali or English.",
        (
            "📈 What are potatoes selling for at your mandi?\n"
            "Use /market to compare West Bengal prices for paddy, rice and potatoes. Set a target per quintal and get a message when the reported price reaches it.\n\n"
            "🌱 Track plots, planting dates and tasks.\n"
            "🌦️ Get rain forecasts and district alerts.\n"
            "📋 Use /today for a suggested next step.\n\n"
            "Type in Bengali or English, or send Bengali voice notes. You review entries before saving.\n\n"
            "Tap Start to choose your language. Type /help anytime for the guide."
        ),
    ),
    "": (
        "ফসল খাতা · বাজারদর ও চাষের খাতা। Compare mandi prices, set alerts and track farm work.",
        (
            "🌾 ফসল খাতা · Foshol Khata\n\n"
            "📈 /market · ধান, চাল ও আলুর বাজারদর দেখুন। পছন্দের দামে পৌঁছালে খবর পান।\n"
            "Compare West Bengal mandi prices for paddy, rice and potatoes. Set a price alert per quintal.\n\n"
            "জমির কাজ বাংলায় বলুন বা লিখুন। বৃষ্টির খবর পান।\n"
            "Track farm work and rain forecasts. Type in Bengali or English, or send Bengali voice notes.\n\n"
            "Start চাপুন ও ভাষা বেছে নিন। Tap Start to choose a language.\n"
            "/help · ব্যবহার নির্দেশিকা · Feature guide"
        ),
    ),
}


async def publish() -> None:
    async with Bot(get_settings().telegram_bot_token.get_secret_value().strip()).context() as bot:
        if (await bot.get_me()).username != "FosholKhatabot":
            raise SystemExit("Unexpected Telegram account")
        for language, (short, description) in PROFILES.items():
            await bot.set_my_description(description=description, language_code=language)
            await bot.set_my_short_description(short_description=short, language_code=language)
            full = await bot.get_my_description(language_code=language)
            bio = await bot.get_my_short_description(language_code=language)
            if full.description != description or bio.short_description != short:
                raise SystemExit("Telegram profile verification failed")
            print("Verified", language or "default")


if __name__ == "__main__":
    asyncio.run(publish())
