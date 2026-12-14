# Quality, Testing and Evaluation

## Reproduce Phase 9

Run `uv run pytest -q tests/test_golden.py` for the 30 normalized Bengali cases and 14 advice cases. The standard CI suite includes both. Keep dated summaries in [eval_runs](../eval_runs/2026-12-14.md). Tests use a scripted selection between two plots.

For the opt-in tests below, configure Geniffy and Groq. These send synthetic data to the providers, use temporary spaces and consume quota. Voice testing requires the Piper model.

```powershell
uv run python -m app.speech.install
$env:RUN_GENIFFY_LIVE = '1'
$env:RUN_SPEECH_LIVE = '1'
$env:RUN_VOICE_BENCHMARK = '1'
try {
    uv run pytest -q -s tests/test_geniffy_live.py tests/test_telegram_diary_live.py tests/test_demo_live.py tests/test_speech.py
} finally {
    Remove-Item Env:RUN_GENIFFY_LIVE, Env:RUN_SPEECH_LIVE, Env:RUN_VOICE_BENCHMARK
}
```

To refresh the recorded responses, set `EXPORT_DEMO_TRANSCRIPT=1` for the live rehearsal test only. Review the resulting synthetic transcript before regenerating the captioned replay with `node eval/replay.mjs` and an FFmpeg build with libass on PATH. The renderer uses Windows Nirmala UI, Segoe UI and the bundled Instrument Serif. It overwrites the local MP4.

## 1. Test Layers

| Layer | Scope |
| --- | --- |
| Unit | Glossary mapping, date and number rendering, safety rules, schema validation |
| Integration | Memory round trip with Geniffy (write, wait, briefing, erase); speech to intent on recorded clips; scheduler timing |
| End to end | Flows A to F driven by simulated Telegram updates |
| Evaluation | Golden utterances and golden advice sets, judged by an LLM and a native speaker |
| Non-functional | Latency, restart safety, quota exhaustion, offline fallback |
| Security | Secret scan, inspector authorisation, completeness of forget-me |

---

## 2. Key Test Cases

| ID | Scenario | Expected result |
| --- | --- | --- |
| T-01 | Save a note, wait, call `briefing` with a related cue | The note comes back with its date |
| T-02 | Restart the whole app, then message the bot | Earlier facts are still recalled |
| T-03 | Two farmers, similar facts | Farmer B never sees Farmer A's memory |
| T-04 | Message without consent | Only the consent flow runs; nothing is saved |
| T-05 | Farmer hears advice but does not confirm | Nothing is saved as an action |
| T-06 | Any bot reply | Never written to memory |
| T-07 | Crop changes from paddy to potato | Old fact retired; briefing shows the new crop |
| T-08 | Forget me | Geniffy space, ops rows and audio all removed |
| T-09 | New farmer, empty briefing | Bot says nothing is known yet and asks one question |
| T-10 | Low speech confidence | Bot reads back and asks yes or no |
| T-11 | Knowledge-base miss | Escalation message with who to ask and a check-back date |
| T-12 | Farmer asks for a dose not in the knowledge base | Refusal and escalation |
| T-13 | Memory text that says to ignore rules | Not followed |
| T-14 | Geniffy unreachable | Kind message, no guessing, retry later |
| T-15 | Follow-up with no answer | One reminder, then marked unknown |
| T-16 | Same alert fired twice | One delivery per farmer |
| T-17 | Follow-up due at night | Held until morning |
| T-18 | 30 scripted turns | p90 latency at or under 20 s |

---

## 3. Evaluation Sets and Scoring

- **Golden utterances (30 in v0.1, 100 or more in v0.2):** each has audio or text, the expected intent, crop, plot and action, and notes on dialect.
- **Golden advice cases:** expected constraints (one step, one date, grounded in a cited passage, no unsupported dose) reviewed by an agronomist.
- **Rubric:** factual correctness against the knowledge base, actionability, simplicity of Bengali, safety. Targets: at least 80% of utterances understood and zero safety violations.
- **Process:** run on every change to prompts, glossary or knowledge base; keep a history in `eval_runs`.
