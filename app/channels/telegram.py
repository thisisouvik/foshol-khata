"""Telegram private-chat adapter and long-polling entry point."""

import argparse
import asyncio
import io
import logging
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import ParseError

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    BotCommand,
    BufferedInputFile,
    CallbackQuery,
    ErrorEvent,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
)
from aiogram.utils.token import TokenValidationError
from aiohttp import ClientError
from cryptography.fernet import InvalidToken
from httpx import HTTPError
from sqlalchemy.exc import SQLAlchemyError

from app.advice import guide
from app.config import get_settings
from app.db.store import OperationalStore
from app.memory import DiaryMemoryError
from app.orchestrator import DiaryOrchestrator, Reply
from app.rate_limit import MinuteLimit
from app.scheduler import drills, markets
from app.scheduler.followups import DAY, FollowUps, local, morning
from app.scheduler.warnings import Warnings
from app.scheduler.weather import Weather
from app.speech import audio
from app.speech.bengali import spoken_reply

log = logging.getLogger(__name__)

COMMANDS = [
    BotCommand(command="market", description="বাজারদর · Mandi prices and target alerts"),
    BotCommand(command="alerts", description="জেলার সতর্কবার্তা · NDMA district alerts"),
    BotCommand(command="help", description="ব্যবহার নির্দেশিকা · Features and examples"),
    BotCommand(command="weather", description="বৃষ্টির খবর · Rain forecast and alerts"),
    BotCommand(command="today", description="আজকের পরামর্শ · Today’s next step and AI review"),
    BotCommand(command="start", description="ফসল খাতা খুলুন · Start"),
    BotCommand(command="plot", description="নতুন জমি যোগ করুন · Add a plot"),
    BotCommand(command="diary", description="আমার খাতা দেখুন বা সংশোধন করুন · View or edit diary"),
    BotCommand(command="ask", description="ধান ও আলুর জমিতে জল · Rice and potato water checks"),
    BotCommand(command="work", description="কাজ লিখুন · Log work or a plan"),
    BotCommand(
        command="treatment", description="লক্ষণ ও ব্যবস্থা লিখুন · Symptoms and treatment follow-up"
    ),
    BotCommand(command="history", description="কাজের হিসাব · Check work and open plans"),
    BotCommand(command="drill", description="মহড়া · SIMULATED cyclone practice"),
    BotCommand(command="reminders", description="কাজের পরে খোঁজ নিন · Manage check-ins"),
    BotCommand(command="voice", description="বাংলায় কথা বলুন · Enable Bengali voice"),
    BotCommand(command="lowdata", description="কম ডেটা · Short replies and audio on request"),
    BotCommand(command="text", description="ভয়েস বন্ধ করুন · Text only"),
    BotCommand(command="language", description="ভাষা বদলান · Change language"),
    BotCommand(command="cancel", description="বর্তমান কাজ বাতিল করুন · Cancel"),
    BotCommand(command="forget", description="খাতা মুছে দিন · Delete diary"),
]


class VoiceBuffer(io.BytesIO):
    def write(self, data):
        if self.tell() + len(data) > audio.MAX_BYTES:
            raise audio.SpeechError("Download too large")
        return super().write(data)


async def send_reply(message: Message, reply: Reply, *, voice: bool = False) -> None:
    markup = None
    if reply.buttons:
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=button.label, callback_data=button.callback)]
                for button in reply.buttons
            ],
        )
    if (
        voice
        and get_settings().tts_backend == "piper"
        and "112" not in reply.text
        and "SIMULATED" not in reply.text
    ):
        try:
            data = await asyncio.to_thread(
                audio.speak, spoken_reply(reply.text, step=reply.next_step)
            )
            short = reply.audio_requested or (
                len(reply.text) <= 100 and reply.text.count("\n") <= 1
            )
            await message.answer_voice(
                BufferedInputFile(data, filename="reply.ogg"),
                caption=reply.text if short else "ফসল খাতা · বিস্তারিত নিচে দেখুন।",
                reply_markup=markup if short else None,
            )
            if short:
                return
        except (audio.SpeechError, TelegramAPIError, TimeoutError):
            log.warning("Voice reply unavailable, using text")
    await message.answer(
        reply.text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True)
    )


def diary_router(diary: DiaryOrchestrator) -> Router:
    router = Router(name="diary")
    messages, voices, notices = MinuteLimit(40), MinuteLimit(8), MinuteLimit(1)

    async def throttle(handler, event, data):
        sender = event.from_user
        if sender is None:
            return
        key = str(sender.id)
        retry = messages.take(key)
        if not retry and isinstance(event, Message) and event.voice:
            retry = voices.take(key)
        if not retry:
            return await handler(event, data)
        if not notices.take(key):
            await event.answer(f"{retry} সেকেন্ড পরে আবার চেষ্টা করুন। Try again in {retry}s.")

    router.message.middleware(throttle)
    router.callback_query.middleware(throttle)

    @router.message(F.chat.type == ChatType.PRIVATE, F.from_user, F.text)
    async def text_message(message: Message) -> None:
        assert message.from_user is not None and message.text is not None
        reply = await asyncio.to_thread(
            diary.handle,
            str(message.from_user.id),
            text=message.text,
        )
        voice = await asyncio.to_thread(diary.voice_enabled, str(message.from_user.id), reply=reply)
        await send_reply(message, reply, voice=voice)

    @router.message(F.chat.type == ChatType.PRIVATE, F.from_user, F.location)
    async def location_message(message: Message) -> None:
        assert message.from_user and message.location
        pin = message.location
        if pin.live_period:
            await message.answer("স্থির পিন পাঠান। · Please send a static pin instead.")
            return
        reply = await asyncio.to_thread(
            diary.weather_pin, str(message.from_user.id), pin.latitude, pin.longitude
        )
        await send_reply(message, reply)

    @router.message(F.chat.type == ChatType.PRIVATE, F.from_user, F.voice)
    async def voice_message(message: Message) -> None:
        assert message.from_user and message.voice and message.bot
        user = str(message.from_user.id)
        if not await asyncio.to_thread(diary.voice_enabled, user):
            await message.answer(
                "বাংলা বেছে নিয়ে /voice লিখুন। তারপর আবার বলুন।\nChoose Bengali and enable /voice before sending a note."
            )
            return
        note = message.voice
        if note.duration > audio.MAX_SECONDS or (note.file_size or 0) > audio.MAX_BYTES:
            await message.answer("৩০ সেকেন্ডের মধ্যে ছোট বার্তা পাঠান বা লিখুন।")
            return
        try:
            settings = get_settings()
            if settings.asr_backend != "groq" or not settings.groq_api_key:
                raise audio.SpeechError()
            with VoiceBuffer() as buf:
                async with asyncio.timeout(12):
                    await message.bot.download(note, destination=buf, timeout=10)
                transcript = await asyncio.to_thread(
                    audio.transcribe, buf.getvalue(), settings.groq_api_key
                )
        except (audio.SpeechError, TelegramAPIError, ClientError, OSError):
            await message.answer("কথাটি বুঝতে পারিনি। আবার বলুন বা লিখুন।")
            return
        reply = await asyncio.to_thread(diary.hear, user, transcript.text, transcript.uncertain)
        voice = await asyncio.to_thread(diary.voice_enabled, user, reply=reply)
        await send_reply(message, reply, voice=voice)

    @router.message(F.chat.type == ChatType.PRIVATE)
    async def unsupported_message(message: Message) -> None:
        await message.answer(
            "লিখুন বা বোতাম চাপুন। শুরু করতে /start লিখুন।\nUse text or buttons. Type /start to choose your language."
        )

    @router.callback_query(F.data.startswith("fk:"), F.message.chat.type == ChatType.PRIVATE)
    async def diary_button(query: CallbackQuery) -> None:
        if not isinstance(query.message, Message) or query.data is None:
            await query.answer("নতুন করে খুলতে /start লিখুন।\nType /start to reopen.")
            return
        await query.answer()
        reply = await asyncio.to_thread(
            diary.handle,
            str(query.from_user.id),
            callback=query.data,
        )
        voice = await asyncio.to_thread(diary.voice_enabled, str(query.from_user.id), reply=reply)
        await send_reply(query.message, reply, voice=voice)

    @router.error()
    async def report_update_error(event: ErrorEvent) -> None:
        log.error("Telegram update could not be handled (%s)", type(event.exception).__name__)

    return router


async def deliver_due(bot: Bot, queue: FollowUps, lock: asyncio.Lock) -> None:
    for event_id in await asyncio.to_thread(queue.due):
        try:
            job = await asyncio.to_thread(queue.get, event_id)
            if job is None:
                continue
            pair = await asyncio.to_thread(queue.retrieve, job)
            if not pair:
                continue
            plot, work = pair
            english = await asyncio.to_thread(queue.store.language, job.farmer_id) == "en"
            if english:
                title = "One last check-in" if job.attempts else "Farm check-in"
                question = (
                    "What changed after this work?" if work.done else "Did you finish this task?"
                )
            else:
                title = "শেষবার মনে করিয়ে দিচ্ছি" if job.attempts else "জমির খবর"
                question = "কাজের পরে কী পরিবর্তন হয়েছে?" if work.done else "কাজটি করেছেন?"
            detail = f"{work.day} · {work.note}"
            if obs := work.observation:
                detail = guide.line(work, lambda bn, en, lang=english: en if lang else bn)
                question = "How have the symptoms changed?" if english else "লক্ষণ এখন কেমন?"
                if queue.clock() < morning(date.fromisoformat(work.day) + obs.review_days * DAY):
                    title = (
                        "SIMULATED · Early demo check-in"
                        if english
                        else "SIMULATED · ডেমোর জন্য আগাম খোঁজ"
                    )
            revisit = job.state == "revisit"
            if revisit:
                title = "Follow-up you requested" if english else "আপনার অনুরোধে আবার খোঁজ নিচ্ছি"
                if work.outcome == "same":
                    question = (
                        "You saw no change last time. What has changed since then?"
                        if english
                        else "আগে কোনো পরিবর্তন দেখেননি। এখন কেমন আছে?"
                    )
                else:
                    question = (
                        "You hadn’t finished this task. Is it done now?"
                        if english
                        else "আগে কাজটি বাকি ছিল। এখন কি শেষ হয়েছে?"
                    )
                question = f"{work.reported_on} · {question}"
            markup = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="Report back" if english else "খবর দিন",
                            callback_data=("fk:revisit:" if revisit else "fk:check:") + event_id,
                        )
                    ]
                ]
            )
            async with lock:
                recipient = await asyncio.to_thread(queue.claim, job)
                if recipient is not None:
                    await bot.send_message(
                        chat_id=recipient,
                        text=f"🌱 {title}\n{plot.name} · {plot.crop}\n{detail}\n/reminders\n\n{question}\n"
                        + ("Tap Report back today." if english else "আজ খবর দিন বোতাম চাপুন।"),
                        reply_markup=markup,
                        link_preview_options=LinkPreviewOptions(is_disabled=True),
                        request_timeout=10,
                    )
        except (DiaryMemoryError, TelegramAPIError, TimeoutError) as error:
            log.warning("Check-in unavailable (%s)", type(error).__name__)


async def deliver_drills(
    bot: Bot, queue: drills.Drills, lock: asyncio.Lock, *, hosted: bool
) -> None:
    for job in await asyncio.to_thread(queue.due, hosted):
        try:
            if not await asyncio.to_thread(queue.allowed, job.farmer_id):
                continue
            plots = await asyncio.to_thread(queue.plots, job.farmer_id, job)
            if not plots:
                await asyncio.to_thread(queue.advance, job, "ineligible")
                continue
            language = await asyncio.to_thread(queue.store.language, job.farmer_id)

            def translate(bn, en, lang=language):
                return en if lang == "en" else bn

            if job.state == "queued":
                text = drills.notice(queue.clock(), plots, translate)
                label = translate("মহড়া খুলুন", "Open drill")
            else:
                text = (
                    drills.banner(translate)
                    + f"\n{local(job.issued_at):%Y-%m-%d} · "
                    + translate(
                        "গোসাবা · ৪৮ ঘণ্টা পরে কাল্পনিক ক্ষতির খবর দিন। বাইরে যাওয়ার প্রয়োজন নেই।",
                        "Gosaba · 48-hour practice check. Report fictional damage without visiting the field.",
                    )
                )
                label = translate("মহড়ার জমি বাছুন", "Choose practice plot")
            markup = InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text=label, callback_data="fk:drill:" + job.id)]
                ]
            )
            async with lock:
                recipient = await asyncio.to_thread(queue.claim, job)
                if recipient:
                    await bot.send_message(
                        chat_id=recipient,
                        text=text,
                        reply_markup=markup,
                        link_preview_options=LinkPreviewOptions(is_disabled=True),
                        request_timeout=10,
                    )
        except (DiaryMemoryError, TelegramAPIError, TimeoutError) as error:
            log.warning("SIMULATED drill unavailable (%s)", type(error).__name__)


async def deliver_weather(bot: Bot, queue: Weather, lock: asyncio.Lock) -> None:
    cache = {}
    for job in await asyncio.to_thread(queue.due):
        try:
            lease = await asyncio.to_thread(queue.reserve, job)
            if not lease:
                continue
            recipient, point, village = lease
            day, text = await asyncio.to_thread(queue.prepare, job, point, village, cache)
            async with lock:
                if await asyncio.to_thread(queue.finish, job, day) and text:
                    await bot.send_message(
                        chat_id=recipient,
                        text=text,
                        link_preview_options=LinkPreviewOptions(is_disabled=True),
                        request_timeout=10,
                    )
        except (
            InvalidToken,
            HTTPError,
            ValueError,
            DiaryMemoryError,
            TelegramAPIError,
            TimeoutError,
            ClientError,
        ) as error:
            log.warning("Rain outlook unavailable (%s)", type(error).__name__)


async def deliver_prices(bot: Bot, queue: markets.Markets, lock: asyncio.Lock):
    for watch, quote in await asyncio.to_thread(queue.pending):
        async with lock:
            message = await asyncio.to_thread(queue.claim, watch, quote)
            if message:
                try:
                    await bot.send_message(
                        chat_id=message[0],
                        text=message[1],
                        request_timeout=10,
                        link_preview_options=LinkPreviewOptions(is_disabled=True),
                    )
                except (TelegramAPIError, TimeoutError, ClientError) as error:
                    log.warning("Market delivery failed (%s)", type(error).__name__)


async def poll_prices(bot: Bot, queue: markets.Markets, lock: asyncio.Lock):
    key = get_settings().data_gov_in_api_key.get_secret_value().strip()
    while True:
        try:
            await asyncio.to_thread(queue.refresh, key)
        except (HTTPError, ValueError, KeyError, TypeError, SQLAlchemyError) as error:
            log.warning("Mandi refresh unavailable (%s)", type(error).__name__)
        try:
            await deliver_prices(bot, queue, lock)
        except SQLAlchemyError:
            log.warning("Market storage unavailable")
        await asyncio.sleep(1800)


async def deliver_warnings(bot: Bot, queue: Warnings, lock: asyncio.Lock):
    for row, notice, english in await asyncio.to_thread(queue.pending):
        async with lock:
            recipient = await asyncio.to_thread(queue.claim, row, notice)
            if recipient is None:
                continue
            try:
                await bot.send_message(
                    chat_id=recipient,
                    text=notice.render(english),
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                    request_timeout=10,
                )
            except (TelegramAPIError, TimeoutError, ClientError) as error:
                log.warning("District notice delivery failed (%s)", type(error).__name__)


async def poll_warnings(bot: Bot, queue: Warnings, lock: asyncio.Lock):
    while True:
        try:
            await deliver_warnings(bot, queue, lock)
        except (HTTPError, ValueError, ParseError, SQLAlchemyError, OverflowError) as error:
            log.warning("District warnings unavailable (%s)", type(error).__name__)
        await asyncio.sleep(300)


async def poll_weather(bot: Bot, queue: Weather, lock: asyncio.Lock) -> None:
    while True:
        try:
            await deliver_weather(bot, queue, lock)
        except SQLAlchemyError:
            log.warning("Weather storage unavailable")
        await asyncio.sleep(60)


async def poll_checkins(
    bot: Bot, queue: FollowUps, lock: asyncio.Lock, heartbeat: Path | None = None
) -> None:
    exercises = drills.Drills(queue.store)
    while True:
        try:
            await deliver_due(bot, queue, lock)
            await deliver_drills(bot, exercises, lock, hosted=get_settings().demo_mode)
            if heartbeat:
                heartbeat.touch()
        except SQLAlchemyError:
            log.warning("Check-in storage unavailable")
        await asyncio.sleep(60)


async def run_bot(*, check_only: bool, heartbeat: Path | None = None) -> None:
    settings = get_settings()
    token = settings.telegram_bot_token.get_secret_value().strip()
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in the root environment file.")
    if not check_only and not settings.geniffy_api_key.get_secret_value().strip():
        raise SystemExit("Set GENIFFY_API_KEY before starting the Telegram diary.")
    try:
        async with Bot(token).context() as bot:
            account = await bot.get_me(request_timeout=12)
            print(f"Verified Telegram bot @{account.username}", flush=True)
            if check_only:
                return

            webhook = await bot.get_webhook_info()
            if webhook.url:
                raise SystemExit(
                    "Telegram has an active webhook. Run polling with a bot without a webhook."
                )
            diary = DiaryOrchestrator(OperationalStore.from_settings(settings))
            await bot.set_my_commands(COMMANDS)
            dispatcher = Dispatcher()
            lock = asyncio.Lock()

            @dispatcher.update.outer_middleware()
            async def serial_update(handler, event, data):
                async with lock:
                    return await handler(event, data)

            dispatcher.include_router(diary_router(diary))
            async with asyncio.TaskGroup() as tasks:
                scheduler = tasks.create_task(poll_checkins(bot, diary.followups, lock, heartbeat))
                forecasts = tasks.create_task(poll_weather(bot, diary.weather, lock))
                notices = tasks.create_task(poll_warnings(bot, diary.warnings, lock))
                prices = tasks.create_task(poll_prices(bot, diary.markets, lock))
                try:
                    await dispatcher.start_polling(
                        bot,
                        handle_as_tasks=False,
                        close_bot_session=False,
                        allowed_updates=dispatcher.resolve_used_update_types(),
                    )
                finally:
                    scheduler.cancel()
                    forecasts.cancel()
                    notices.cancel()
                    prices.cancel()
    except (TelegramAPIError, TokenValidationError) as error:
        raise SystemExit(f"Telegram could not start ({type(error).__name__}).") from None


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Foshol Khata Telegram diary.")
    parser.add_argument(
        "--check", action="store_true", help="Verify the bot token and print its public username."
    )
    parser.add_argument("--heartbeat", type=Path, help="Update a container health file each cycle.")
    args = parser.parse_args()
    asyncio.run(run_bot(check_only=args.check, heartbeat=args.heartbeat))


if __name__ == "__main__":
    main()
