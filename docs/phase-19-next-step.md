# Phase 19 · One timed next step

The farmer should be able to answer “What do I do next, and when?” after a diary interaction. The final line gives one action. The rest of the message can include the plot, source, saved record or scheduled reminder.

## Try it in Telegram

Use a disposable test diary on a worker running this version. The changes require a worker restart or a release before they reach an existing bot.

1. Choose **বাংলা** with `/start`, consent and add a rice plot. Open `/today`. Check that **পরের ধাপ** names a task and a time. A missing planting date should prompt a date check. A missing forecast should leave the selected action visible.
2. Enable `/voice` and `/reminders` separately. Use `/treatment` to record **পাতায় দাগ**, an observation date, and a synthetic farmer-reported treatment. Choose **১০ দিন**. Only confirm when the preview matches the test data.
3. The saved entry should give the review date calculated from the treatment date. For example, a 13 December 2026 treatment gives **23/12/2026 সকালে একই গাছের অবস্থা জানান।** Listen for the day and month. The full record stays in chat. If voice synthesis fails, the text and buttons should still work.
4. At check-in, choose the outcome and confirm it. **উন্নতি হয়েছে** asks for another look tomorrow. **একই আছে** or **অবস্থা খারাপ** directs the farmer to local agricultural support today. Use the [treatment rehearsal](phase-17-treatment.md) for a simulated early check-in.
5. Switch to **English** with `/language`. Use `/work` to plan a task for a future date. Confirm that the next step gives that date and asks for a review of the plan. The bot should never turn a farmer’s own note into a prescription.
6. Try `/history` and `/diary`. Check that these views leave saved data unchanged. Use `/forget` and confirm deletion when finished.

## Boundaries

- A reminder time describes when the bot will check in. The next step describes what the farmer should do. Saving a task does not opt the farmer into alerts.
- Confirmation, consent, cancellation and deletion keep their own prompts. Emergency responses retain the immediate referral. Official warning text stays intact and simulated damage reports stay labelled.
- A rain alert ends with one review or local check. A price target alert asks the farmer to confirm the local quote before travelling.

## Local verification

From the project root in PowerShell, run the offline suite with the test environment configured.

```powershell
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\ruff.exe format --check app tests
.\.venv\Scripts\python.exe -m pytest -q
```

The optional speech checks use `RUN_SPEECH_LIVE=1`. They include a local Piper recording of a dated Bengali step with a 25-second, 50,000-byte limit. The opt-in Geniffy tests use `RUN_GENIFFY_LIVE=1` with disposable records. Automated Telegram delivery uses test doubles. Check pronunciation and button behavior on the phone before recording the demo.
