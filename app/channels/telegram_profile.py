"""Publish the approved profile separately from routine polling restarts."""

import asyncio

from aiogram import Bot

from app.config import get_settings

PROFILES = {
    "bn": (
        "ফসল খাতা 🌱 জমি, ফসল আর চাষের কাজের হিসাব রাখুন। বাংলায় বলুন বা লিখুন। ইংরেজিতেও লিখতে পারেন।",
        (
            "🌾 কোন জমিতে কবে ধান লাগিয়েছিলেন? ফসল খাতায় লিখে রাখলে পরে সহজেই খুঁজে পাবেন।\n\n"
            "• জমি, ফসল ও রোপণের তারিখ লিখুন বা সংশোধন করুন।\n"
            "• আজ কী করলেন আর পরের কাজ কবে, তার হিসাব রাখুন।\n"
            "• ধান ও আলুর জমিতে জল নিয়ে কী দেখবেন, তথ্যসূত্রসহ জানুন।\n\n"
            "বাংলায় বলুন বা লিখুন। ইংরেজিতেও লিখতে পারেন। তথ্য রাখার আগে আপনার অনুমতি নেওয়া হবে।\n\n"
            "শুরু করতে Start চাপুন। সব সুবিধা দেখতে /help লিখুন।"
        ),
    ),
    "en": (
        "Your farm diary for plots, crops and daily work. Type in Bengali or English, or send Bengali voice notes.",
        (
            "🌾 When did you plant rice in the north plot? Keep a record in Foshol Khata and find it later.\n\n"
            "• Save and correct plot names, crops and planting dates.\n"
            "• Log completed work and keep track of plans.\n"
            "• Get water checks for rice and potatoes with links to sources.\n\n"
            "Type in Bengali or English, or send Bengali voice notes. You review entries before saving.\n\n"
            "Tap Start to choose your language. Type /help anytime for the guide."
        ),
    ),
    "": (
        "ফসল খাতা · Your farm diary. বাংলা ও ইংরেজিতে লিখুন। Bengali voice notes supported.",
        (
            "🌾 ফসল খাতা · Foshol Khata\n\n"
            "জমি, ফসল, রোপণের তারিখ আর চাষের কাজের হিসাব রাখুন। ধান ও আলুর জমিতে জল নিয়ে কী দেখবেন জানুন। "
            "বাংলায় বলুন বা লিখুন।\n\n"
            "Track plots, planting dates, completed work and plans. Get water checks for rice and potatoes. "
            "Type in Bengali or English, or send Bengali voice notes.\n\n"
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
