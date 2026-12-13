"""Telegram private-chat adapter and long-polling entry point."""

import argparse
import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    ErrorEvent,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
)
from aiogram.utils.token import TokenValidationError

from app.config import get_settings
from app.db.store import OperationalStore
from app.orchestrator import DiaryOrchestrator, Reply

log = logging.getLogger(__name__)

COMMANDS = [
    BotCommand(command="language", description="ভাষা বদলান · Change language"),
    BotCommand(command="start", description="ফসল খাতা খুলুন · Start"),
    BotCommand(command="diary", description="আমার খাতা দেখুন বা সংশোধন করুন · View or edit diary"),
    BotCommand(command="ask", description="জমির পরামর্শ · Ask about a plot"),
    BotCommand(command="work", description="কাজ লিখুন · Log work or a plan"),
    BotCommand(command="history", description="কাজের হিসাব · Check work and open plans"),
    BotCommand(command="plot", description="নতুন জমি যোগ করুন · Add a plot"),
    BotCommand(command="cancel", description="বর্তমান কাজ বাতিল করুন · Cancel"),
    BotCommand(command="forget", description="খাতা মুছে দিন · Delete diary"),
]


async def send_reply(message: Message, reply: Reply) -> None:
    markup = None
    if reply.buttons:
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=button.label, callback_data=button.callback)]
                for button in reply.buttons
            ],
        )
    await message.answer(
        reply.text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True)
    )


def diary_router(diary: DiaryOrchestrator) -> Router:
    router = Router(name="diary")

    @router.message(F.chat.type == ChatType.PRIVATE, F.from_user, F.text)
    async def text_message(message: Message) -> None:
        assert message.from_user is not None and message.text is not None
        reply = await asyncio.to_thread(
            diary.handle,
            str(message.from_user.id),
            text=message.text,
        )
        await send_reply(message, reply)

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
        await send_reply(query.message, reply)

    @router.error()
    async def report_update_error(event: ErrorEvent) -> None:
        log.error("Telegram update could not be handled (%s)", type(event.exception).__name__)

    return router


async def run_bot(*, check_only: bool) -> None:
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
            dispatcher.include_router(diary_router(diary))
            # Keep each draft and confirmation consistent with one active polling worker.
            await dispatcher.start_polling(
                bot,
                handle_as_tasks=False,
                allowed_updates=dispatcher.resolve_used_update_types(),
            )
    except (TelegramAPIError, TokenValidationError) as error:
        raise SystemExit(f"Telegram could not start ({type(error).__name__}).") from None


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Foshol Khata Telegram diary.")
    parser.add_argument(
        "--check", action="store_true", help="Verify the bot token and print its public username."
    )
    args = parser.parse_args()
    asyncio.run(run_bot(check_only=args.check))


if __name__ == "__main__":
    main()
