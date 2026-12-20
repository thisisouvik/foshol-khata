import asyncio
import io
import json
import os
import random
import wave
from pathlib import Path
from time import perf_counter, sleep
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app import memory
from app.channels import telegram
from app.config import get_settings
from app.db.models import Base
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator, Reply
from app.speech import audio
from app.speech.bengali import clean, normalize, spoken_reply


@pytest.fixture
def diary(tmp_path, monkeypatch):
    monkeypatch.setattr("app.memory.recall", lambda *_: "")
    engine = operational_engine(f"sqlite:///{(tmp_path / 'speech.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "speech-test-identity-hash-secret")
    bot = DiaryOrchestrator(store)
    plots = []
    monkeypatch.setattr(memory, "list_plots", lambda _: plots)
    monkeypatch.setattr(memory, "list_work", lambda *_: [])
    monkeypatch.setattr(memory, "save_plot", lambda _, p: plots.append(p))
    try:
        yield bot, plots
    finally:
        engine.dispose()


def tap(bot, reply, label):
    callback = next(b.callback for b in reply.buttons if b.label == label)
    return bot.handle("123", callback=callback)


def start(bot):
    consent = tap(bot, bot.handle("123", text="/start"), "বাংলা")
    first = tap(bot, consent, "হ্যাঁ, রাজি")
    prompt = tap(bot, first, "বাংলায় কথা বলুন")
    assert "Groq" in prompt.text and not bot.voice_enabled("123")
    tap(bot, prompt, "হ্যাঁ, ভয়েস চালু করুন")
    assert bot.voice_enabled("123") and not bot.voice_enabled("999")


def test_voice_consent_readback_and_fallback(diary):
    bot, plots = diary
    start(bot)
    uncertain = bot.hear("123", "ভুল", True)
    assert "/work" in bot.handle("123", text="/help").text
    assert "ঠিক শুনেছি" in uncertain.text
    tap(bot, uncertain, "আবার বলব")
    assert "মেয়াদ" in tap(bot, uncertain, "হ্যাঁ, ব্যবহার করুন").text
    for word in ["গোসাবা", "আমন", "বোরো", "১২ নভেম্বর ২০২৪"]:
        heard = bot.hear("123", word, False)
        reply = tap(bot, heard, "হ্যাঁ, ব্যবহার করুন")
    assert not plots and "বোরো ধান" in reply.text
    assert not bot.hear("123", "/forget", False).text.startswith("আপনি কি")
    tap(bot, reply, "হ্যাঁ, খাতায় রাখুন")
    assert len(plots) == 1 and plots[0].name == "আমন" and plots[0].sowing_date == "2024-11-12"
    ask = tap(bot, bot.hear("123", "আজ কি দেখবো?", True), "হ্যাঁ, ব্যবহার করুন")
    assert "IRRI" in ask.text and "https" not in spoken_reply(ask.text)
    bot.handle("123", text="/text")
    assert not bot.voice_enabled("123")
    assert "IRRI" in bot.handle("123", text="আজ কী দেখব?").text
    assert normalize("আমন", "crop") == "আমন ধান"
    assert normalize("আমন", "name") == "আমন"


def test_voice_plot_today_button_keeps_draft_until_confirmed(diary):
    bot, plots = diary
    start(bot)
    for word in ["গোসাবা", "উত্তর", "ধান"]:
        reply = tap(bot, bot.hear("123", word, False), "হ্যাঁ, ব্যবহার করুন")
    review = tap(bot, reply, "আজ")
    assert "উত্তর" in review.text and "গোসাবা" in review.text and not plots
    saved = tap(bot, review, "হ্যাঁ, খাতায় রাখুন")
    assert len(plots) == 1 and plots[0].sowing_date
    advice = tap(bot, saved, "আজকের পরামর্শ")
    assert advice.next_step and "সব ঠিক আছে?" not in advice.text


@pytest.mark.parametrize("command", ["/diary", "/today", "/ask", "/history", "/work", "/treatment"])
def test_empty_diary_resumes_voice_setup(diary, command):
    bot, plots = diary
    start(bot)
    bot.handle("123", text="/cancel")
    prompt = bot.handle("123", text=command)
    assert "গ্রামের নাম" in prompt.text
    next_prompt = tap(bot, bot.hear("123", "গোসাবা", False), "হ্যাঁ, ব্যবহার করুন")
    assert "কী নামে" in next_prompt.text and not plots
    assert "কী নামে" in bot.handle("123", text=command).text


def test_audio_failures_and_silence(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(audio.SpeechError):
        audio.prepare(b"bad")
    with pytest.raises(audio.SpeechError):
        audio.prepare(audio.encode(bytes(44100)))
    with pytest.raises(audio.SpeechError):
        audio.encode(bytes(25 * 44100))
    noisy = audio.encode(random.Random(42).randbytes(44100))

    def fail(*args, **kwargs):
        raise httpx.ReadTimeout("synthetic")

    monkeypatch.setattr(httpx, "post", fail)
    with pytest.raises(audio.SpeechError):
        audio.transcribe(noisy, "test")

    def response(*args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", "https://test.invalid"),
            json={"text": "ধান", "segments": [{"avg_logprob": -1, "no_speech_prob": 0.1}]},
        )

    monkeypatch.setattr(httpx, "post", response)
    assert audio.transcribe(noisy, "test").uncertain
    assert not list(tmp_path.iterdir())


def test_long_reply_speaks_the_selected_step_and_preserves_text(monkeypatch):
    step = "02/01/2027 সকালে একই গাছের অবস্থা জানান।"
    text = "পরের ধাপ · অন্য কিছু করুন।\n" + "জমির কাজ " * 40 + "\nপরের ধাপ · " + step
    reply = Reply(text, next_step=step)
    message = SimpleNamespace(answer_voice=AsyncMock(), answer=AsyncMock())
    heard = []
    monkeypatch.setattr(telegram, "get_settings", lambda: SimpleNamespace(tts_backend="piper"))
    monkeypatch.setattr(audio, "speak", lambda words: heard.append(words) or b"synthetic")
    asyncio.run(telegram.send_reply(message, reply, voice=True))
    assert heard == ["দুই জানুয়ারি ২০২৭ সকালে একই গাছের অবস্থা জানান।"]
    message.answer_voice.assert_awaited_once()
    assert message.answer.await_args.args[0] == text

    def offline(_):
        raise audio.SpeechError()

    monkeypatch.setattr(audio, "speak", offline)
    asyncio.run(telegram.send_reply(message, reply, voice=True))
    assert message.answer.await_count == 2 and message.answer.await_args.args[0] == text
    message.answer_voice.assert_awaited_once()


def test_low_data_preserves_consent_and_readback(diary):
    bot, plots = diary
    start(bot)
    bot.handle("123", text="/lowdata")
    heard = bot.hear("123", "গোসাবা", False)
    assert bot.voice_enabled("123") and not bot.voice_enabled("123", reply=heard)
    token = next(b.callback for b in heard.buttons if b.label == "🔊 শুনুন")
    assert "গোসাবা" not in token
    assert "expired" in bot.handle("999", callback=token).text
    playback = bot.handle("123", callback=token)
    assert "গোসাবা" in playback.text and bot.voice_enabled("123", reply=playback)
    assert "expired" in bot.handle("123", callback=token).text
    assert not plots
    assert "জমি" in tap(bot, heard, "হ্যাঁ, ব্যবহার করুন").text
    heard = bot.hear("123", "উত্তর", False)
    bot.handle("123", text="/text")
    assert not bot.voice_enabled("123")
    assert "expired" in tap(bot, heard, "🔊 শুনুন").text
    assert not plots


def test_low_data_telegram_router(diary, monkeypatch):
    from aiogram import Bot, Dispatcher
    from aiogram.methods import SendMessage, SendVoice
    from aiogram.types import Update

    bot, plots = diary
    start(bot)
    for word in ("গোসাবা", "উত্তর", "ধান", "01/01/2024"):
        preview = bot.handle("123", text=word)
    tap(bot, preview, "হ্যাঁ, খাতায় রাখুন")
    assert len(plots) == 1
    sent, spoken = [], []

    async def capture(self, method, **kwargs):
        if isinstance(method, (SendMessage, SendVoice)):
            sent.append(method)

    async def download(self, file, destination, timeout):
        destination.write(b"test")

    monkeypatch.setattr(Bot, "__call__", capture)
    monkeypatch.setattr(Bot, "download", download)
    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: SimpleNamespace(asr_backend="groq", tts_backend="piper", groq_api_key="dummy"),
    )
    monkeypatch.setattr(audio, "transcribe", lambda *_: audio.Transcript("আজ কী দেখব", False))
    monkeypatch.setattr(audio, "speak", lambda s: spoken.append(s) or b"voice")

    async def run():
        async with Bot("123456:dummy").context() as client:
            dispatcher = Dispatcher()
            dispatcher.include_router(telegram.diary_router(bot))

            async def feed(*, text=None, button=None):
                user = {"id": 123, "is_bot": False, "first_name": "Test"}
                message = {
                    "message_id": 1,
                    "date": 1700000000,
                    "from": user,
                    "chat": {"id": 123, "type": "private"},
                }
                payload = {"update_id": 1, "message": message}
                if button:
                    payload = {
                        "update_id": 1,
                        "callback_query": {
                            "id": "a",
                            "from": user,
                            "chat_instance": "b",
                            "message": message,
                            "data": button.callback_data,
                        },
                    }
                elif text:
                    message["text"] = text
                else:
                    message["voice"] = {"file_id": "v", "file_unique_id": "one", "duration": 1}
                await dispatcher.feed_update(
                    client, Update.model_validate(payload, context={"bot": client})
                )
                return sent[-1]

            await feed(text="/lowdata")
            heard = await feed()
            assert isinstance(heard, SendMessage) and "আমি শুনেছি" in heard.text
            confirm = next(
                row[0] for row in heard.reply_markup.inline_keyboard if row[0].text.startswith("হ্যাঁ")
            )
            advice = await feed(button=confirm)
            assert "IRRI" in advice.text and not spoken
            listen = next(
                row[0] for row in advice.reply_markup.inline_keyboard if "শুনুন" in row[0].text
            )
            assert isinstance(await feed(button=listen), SendVoice)
            assert len(spoken) == 1 and "আজ" in spoken[0] and "https" not in spoken[0]
            await feed(button=listen)
            assert "expired" in sent[-1].text and len(spoken) == 1
            await feed(text="/today")
            assert "বিস্তারিত" in str(sent[-1].reply_markup) and len(spoken) == 1
            await feed(text="/lowdata off")
            await feed(text="/today")
            assert "https" in sent[-1].text and len(spoken) > 1

    asyncio.run(run())


def test_telegram_voice_transport(diary, monkeypatch):
    from aiogram import Bot, Dispatcher
    from aiogram.types import Update

    bot, _ = diary
    start(bot)
    sent = []
    buffers = []

    async def download(self, file, destination, timeout):
        buffers.append(destination)
        destination.write(b"synthetic")
        if len(buffers) == 3:
            raise TimeoutError()

    async def capture(self, method, **kwargs):
        sent.append(method)

    async def feed():
        async with Bot("123456:dummy").context() as client:
            dispatcher = Dispatcher()
            dispatcher.include_router(telegram.diary_router(bot))
            update = Update.model_validate(
                {
                    "update_id": 1,
                    "message": {
                        "message_id": 5,
                        "date": 1700000000,
                        "from": {"id": 123, "is_bot": False, "first_name": "Test"},
                        "chat": {"id": 123, "type": "private"},
                        "voice": {"file_id": "v", "file_unique_id": "one", "duration": 1},
                    },
                },
                context={"bot": client},
            )
            await dispatcher.feed_update(client, update)

    monkeypatch.setattr(Bot, "download", download)
    monkeypatch.setattr(Bot, "__call__", capture)
    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: SimpleNamespace(asr_backend="groq", tts_backend="piper", groq_api_key="dummy"),
    )
    monkeypatch.setattr(audio, "transcribe", lambda *_: audio.Transcript("গোসাবা", True))
    monkeypatch.setattr(audio, "speak", lambda _: b"audio")
    asyncio.run(feed())
    assert buffers[-1].closed and "গোসাবা" in sent[-1].caption and sent[-1].reply_markup

    def fail(*args):
        raise audio.SpeechError()

    monkeypatch.setattr(audio, "transcribe", fail)
    asyncio.run(feed())
    assert buffers[-1].closed and "আবার" in sent[-1].text
    asyncio.run(feed())
    assert buffers[-1].closed and "লিখুন" in sent[-1].text
    bot.handle("123", text="/text")
    asyncio.run(feed())
    assert len(buffers) == 3 and "/voice" in sent[-1].text


def test_reply_budget_and_text_fallback(monkeypatch):
    msg = SimpleNamespace(answer=AsyncMock(), answer_voice=AsyncMock())
    monkeypatch.setattr(telegram, "get_settings", lambda: SimpleNamespace(tts_backend="piper"))
    monkeypatch.setattr(audio, "speak", lambda text: b"ogg")
    asyncio.run(telegram.send_reply(msg, Reply("এক\nদুই\nতিন"), voice=True))
    assert len(msg.answer_voice.await_args.kwargs["caption"].splitlines()) <= 2
    msg.answer.assert_awaited_once()

    def fail(text):
        raise audio.SpeechError()

    monkeypatch.setattr(audio, "speak", fail)
    asyncio.run(telegram.send_reply(msg, Reply("প্রশ্ন"), voice=True))
    assert msg.answer.await_args.args[0] == "প্রশ্ন"


@pytest.mark.skipif(os.getenv("RUN_SPEECH_LIVE") != "1", reason="Synthetic Groq test is opt-in")
def test_synthetic_voice_round_trip(diary):
    bot, plots = diary
    start(bot)
    for name in ("village", "plot", "crop", "day", "question"):
        clip = (Path(__file__).parent / "fixtures" / "bengali" / f"{name}.ogg").read_bytes()
        result = audio.transcribe(clip, get_settings().groq_api_key)
        preview = bot.hear("123", result.text, result.uncertain)
        print(name, result.text)
        reply = tap(bot, preview, "হ্যাঁ, ব্যবহার করুন")
        if name == "day":
            assert not plots
            tap(bot, reply, "হ্যাঁ, খাতায় রাখুন")
            assert plots[0].village == clean("গোসাবা") and plots[0].name == "উত্তরের জমি"
            assert plots[0].crop == "আমন ধান"
        if name == "question":
            assert "IRRI" in reply.text
        voice = audio.speak(spoken_reply(reply.text, step=reply.next_step))
        with wave.open(io.BytesIO(audio.prepare(voice))) as wav:
            assert wav.getframerate() == 16000 and wav.getnchannels() == 1
            print(len(voice), wav.getnframes() / 16000)
            assert len(voice) <= 50000 and wav.getnframes() <= 25 * 16000


@pytest.mark.skipif(os.getenv("RUN_SPEECH_LIVE") != "1", reason="Local Piper model required")
def test_spoken_review_date_fits_voice_budget():
    step = "23/12/2026 সকালে একই গাছের অবস্থা জানান।"
    words = spoken_reply("দীর্ঘ বিবরণ" * 50, step=step)
    assert words.startswith("তেইশ ডিসেম্বর ২০২৬")
    voice = audio.speak(words)
    with wave.open(io.BytesIO(audio.prepare(voice))) as wav:
        assert 0 < len(voice) <= 50000
        assert 0 < wav.getnframes() <= 25 * wav.getframerate()


@pytest.mark.skipif(os.getenv("RUN_VOICE_BENCHMARK") != "1", reason="30 live synthetic turns")
def test_demo_voice_latency(tmp_path):
    """Measure both voice replies per note without a real Telegram recipient."""
    fixture = Path(__file__).parent / "fixtures" / "bengali"
    times = []
    engine = operational_engine(f"sqlite:///{(tmp_path / 'voice.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "synthetic-benchmark-identity-secret")
    try:
        for i in range(6):
            bot = DiaryOrchestrator(store, channel="benchmark")
            start(bot)
            farmer = store.find_farmer("benchmark", "123")
            try:
                for name in ("village", "plot", "crop", "day", "question"):
                    clip = (fixture / f"{name}.ogg").read_bytes()
                    # Leave space between requests. Waiting between notes isn't reply latency.
                    if times:
                        sleep(3.2)
                    begin = perf_counter()
                    result = audio.transcribe(clip, get_settings().groq_api_key)
                    prompt = bot.hear("123", result.text, result.uncertain)
                    readback = audio.speak(spoken_reply(prompt.text))
                    middle = perf_counter()
                    reply = tap(bot, prompt, "হ্যাঁ, ব্যবহার করুন")
                    voice = audio.speak(spoken_reply(reply.text, step=reply.next_step))
                    end = perf_counter()
                    assert readback and voice
                    if name == "day":
                        assert "খাতায় রাখা" in tap(bot, reply, "হ্যাঁ, খাতায় রাখুন").text
                    if name == "question":
                        assert "IRRI" in reply.text and "উত্তরের জমি" in reply.text
                    times.append([round(middle - begin, 3), round(end - middle, 3)])
                print("Completed synthetic sequence", i + 1, flush=True)
            finally:
                memory.forget(farmer)
                store.delete_farmer(farmer)
    finally:
        engine.dispose()
    assert len(times) == 30
    p90 = sorted(sum(pair) for pair in times)[26]
    print(json.dumps({"seconds": times, "p90": round(p90, 3)}))
    assert p90 <= 20


@pytest.mark.parametrize(
    "segment",
    [
        {"avg_logprob": -0.1, "no_speech_prob": -1},
        {"avg_logprob": True, "no_speech_prob": False},
        {"avg_logprob": -0.1, "no_speech_prob": 10**400},
        {"avg_logprob": float("nan"), "no_speech_prob": 0},
    ],
)
def test_malformed_confidence_requires_review(monkeypatch, segment):
    monkeypatch.setattr(audio, "prepare", lambda data: b"wav")
    result = {"text": "গোসাবা", "segments": [segment]}
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **kw: SimpleNamespace(raise_for_status=lambda: None, json=lambda: result),
    )
    assert audio.transcribe(b"ogg", "fake").uncertain


def test_voice_preview_is_private_and_expires_on_opt_out(diary):
    bot, plots = diary
    start(bot)
    heard = bot.hear("123", "গোসাবা", False)
    assert "expired" in bot.handle("456", callback=heard.buttons[0].callback).text
    bot.handle("123", text="/text")
    assert "expired" in tap(bot, heard, "হ্যাঁ, ব্যবহার করুন").text
    assert not bot.voice_enabled("123") and not plots


def test_long_treatment_readback_preserves_bengali_action():
    step = "আজই এই নথি স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রে দেখান।"
    text = "ধান · লক্ষণ · " + "পাতায় দাগ " * 20 + "\n" + step
    assert spoken_reply(text) == step
