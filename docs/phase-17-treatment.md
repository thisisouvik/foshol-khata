# Phase 17 · A ten-day paddy follow-up

Use a disposable Telegram chat on a test worker running the Phase 17 code. Only one worker should poll a bot token. Keep the production bot separate. The flow accepts English and Bengali text and Bengali voice notes after voice consent.

## Record the first visit

1. Choose **বাংলা** with `/start`, grant diary consent and add a fictional plot in **গোসাবা** named **উত্তর** with crop **ধান**. Give a planting date before the observation.
2. Enable `/reminders` and optionally `/voice`. Say **আমার ধানের পাতায় দাগ হয়েছে। কী স্প্রে করব?** Confirm the transcript. Show the referral to a local expert. The bot does not diagnose the disease or prescribe a pesticide.
3. Tap **লক্ষণ লিখুন** and enter **পাতায় বাদামি দাগ**. Alternatively send `/treatment পাতায় বাদামি দাগ` directly. Choose the plot if prompted and record the observation date.
4. Choose **শুধু লক্ষণ রাখব** and confirm. Open `/history` later and tap **ব্যবস্থা যোগ করুন** beside that observation. If the farmer has already taken action, **হ্যাঁ, ব্যবস্থা লিখব** records it in the first visit.
5. For the fictional demo enter **কৃষি বিশেষজ্ঞের পরামর্শে স্প্রে করেছি**. Show the application date, tap **১০ দিন** and check the exact date and 9 am IST before confirming. The record is the farmer’s account of an expert-directed action. The bot does not verify the treatment.
6. Open `/history` to show the linked symptom and treatment. Select `/today` to see the review date on this single-case plot.

## Show the return visit

Use the [disposable Telegram setup](../README.md#disposable-telegram-test) with a single pending check-in on the selected test diary. In the protected inspector, choose **Bring follow-up forward**. The control advances the earliest eligible reminder. It respects delivery hours and the scheduler can take a minute to poll. Keep **SIMULATED** visible and caption the cut **Day 10 · time compressed**. The early reminder leaves real timestamps intact.

Tap **খবর দিন**, then one of the following and **হ্যাঁ, রাখুন**.

| Farmer response | Next step |
| --- | --- |
| উন্নতি হয়েছে · Better | Check the same plants again tomorrow. |
| একই আছে · No change | Show the record to a local agriculture office or KVK today. |
| অবস্থা খারাপ · Worse | Show the record to a local agriculture office or KVK today. |

Reopen `/history` and show the outcome. The inspector timeline lists the symptom, reported treatment and outcome separately with the same source ID. Keep synthetic data and demo disclosures visible. Hide the inspector credentials.

## Scheduling and verification

- Choose 3, 7, 10 or 14 days after treatment. Past check-in times are excluded. A symptom without a treatment creates no scheduled message. **No reminder** saves an entry without a check-in.
- `/reminders` can stop pending messages. Replacing the crop or moving planting past the symptom date suppresses the old check-in. Unanswered messages get one retry. Ordinary work keeps the next-day schedule.
- The new fields use the existing Geniffy work source. Older entries require no database migration.
- Run `uv run pytest -q tests/test_followups.py tests/test_inspector.py tests/test_speech.py` for offline checks. For a disposable Geniffy round trip with a simulated clock and mocked Telegram delivery, use the following in PowerShell with the server key configured locally.

```powershell
$env:RUN_GENIFFY_LIVE = '1'
try { uv run pytest -q tests/test_treatment_live.py } finally { Remove-Item Env:RUN_GENIFFY_LIVE }
```
