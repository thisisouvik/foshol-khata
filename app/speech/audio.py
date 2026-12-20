"""Bounded, in-memory Ogg Opus processing for private Telegram chats."""

import io
import re
import subprocess
import wave
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import httpx
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / ".voices" / "bn_BD-google-medium.onnx"
MAX_BYTES = 1_000_000
MAX_SECONDS = 30


class SpeechError(Exception):
    pass


@dataclass(frozen=True)
class Transcript:
    text: str
    uncertain: bool


def _convert(data: bytes, *options: str) -> bytes:
    try:
        return subprocess.run(  # noqa: S603 - fixed FFmpeg arguments, audio only on stdin
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-nostdin",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "pipe",
                *options,
                "pipe:1",
            ],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=7,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.SubprocessError, RuntimeError):
        raise SpeechError("Audio conversion failed") from None


def prepare(data: bytes) -> bytes:
    if len(data) > MAX_BYTES or not data.startswith(b"OggS") or b"OpusHead" not in data[:128]:
        raise SpeechError("Expected a Telegram voice note")
    raw = _convert(
        data,
        "-f",
        "ogg",
        "-i",
        "pipe:0",
        "-map",
        "0:a:0",
        "-t",
        "31",
        "-ar",
        "16000",
        "-ac",
        "1",
        "-f",
        "s16le",
    )
    if len(raw) > MAX_SECONDS * 32000:
        raise SpeechError("Note too long")
    # Keep 150 ms around the first and last audible 20 ms frames.
    samples = memoryview(raw).cast("h")
    audible = [i for i in range(0, len(samples), 320) if max(map(abs, samples[i : i + 320])) > 300]
    if len(audible) < 6:
        raise SpeechError("No clear speech")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(samples[max(0, audible[0] - 2400) : audible[-1] + 2720].tobytes())
    return buf.getvalue()


def transcribe(data: bytes, key: str) -> Transcript:
    if not key:
        raise SpeechError("Recognition unavailable")
    wav = prepare(data)
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {key}"},
            files={"file": ("note.wav", wav, "audio/wav")},
            data={
                "model": "whisper-large-v3",
                "language": "bn",
                "response_format": "verbose_json",
                "prompt": "পশ্চিমবঙ্গের চাষির বাংলা কথোপকথন। জমি, ফসল, আমন ধান, বোরো ধান, আলু, সেচ।",
                "temperature": "0",
            },
            timeout=12,
        )
        response.raise_for_status()
        result = response.json()
        text = " ".join(result["text"].split())
        segments = result.get("segments") or []
        uncertain = not segments
        for segment in segments:
            score = segment.get("avg_logprob")
            silence = segment.get("no_speech_prob")
            if (
                type(score) not in (int, float)
                or type(silence) not in (int, float)
                or not -0.65 <= score <= 0
                or not 0 <= silence <= 0.4
            ):
                uncertain = True
        if not 1 <= len(text) <= 220 or not re.search("[ঀ-৿0-9]", text):
            raise SpeechError("No Bengali transcript")
        return Transcript(text, uncertain)
    except httpx.HTTPStatusError as error:
        raise SpeechError(f"Recognition unavailable (HTTP {error.response.status_code})") from None
    except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError):
        raise SpeechError("Recognition unavailable") from None


@lru_cache(maxsize=1)
def _voice():
    from piper_tts import PiperVoice

    return PiperVoice.load(MODEL)


def encode(pcm: bytes) -> bytes:
    if not pcm or len(pcm) > 24.8 * 44100:
        raise SpeechError("Voice duration outside budget")
    ogg = _convert(
        pcm,
        "-f",
        "s16le",
        "-ar",
        "22050",
        "-ac",
        "1",
        "-i",
        "pipe:0",
        "-c:a",
        "libopus",
        "-application",
        "voip",
        "-b:a",
        "14k",
        "-vbr",
        "off",
        "-f",
        "ogg",
    )
    if not ogg.startswith(b"OggS") or len(ogg) > 50000:
        raise SpeechError("Voice size outside budget")
    return ogg


FIXED_PROMPTS = frozenset(
    (
        "আপনার গ্রামের নাম কী?",
        "এই জমিকে কী নামে ডাকেন?",
        "এই জমিতে কোন ফসল লাগিয়েছেন?",
        "আপনার ফসল খাতায় কী করতে চান?",
        "জমির তথ্য খাতায় রাখা হয়েছে।",
    )
)


def speak(text: str) -> bytes:
    # Never cache a farmer's words or a read-back.
    return _fixed(text) if text in FIXED_PROMPTS else _synthesize(text)


@lru_cache(maxsize=len(FIXED_PROMPTS))
def _fixed(text: str) -> bytes:
    return _synthesize(text)


def _synthesize(text: str) -> bytes:
    if not text or len(text) > 220:
        raise SpeechError("Reply too long")
    try:
        from piper_tts import SynthesisConfig

        chunks = _voice().synthesize(text, SynthesisConfig(speaker_id=15))
        return encode(b"".join(chunk.audio_int16_bytes for chunk in chunks))
    except Exception:  # noqa: BLE001 - isolate native backend failures at this boundary
        # Piper and ONNX raise several native exceptions. Never log the text.
        raise SpeechError("Local voice unavailable") from None
