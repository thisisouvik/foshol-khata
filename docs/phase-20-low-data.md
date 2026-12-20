# Phase 20 · Low data mode

For a weak connection, use `/lowdata` to get text first and shorter routine `/today` answers. The farmer can still send Bengali voice notes after accepting the separate `/voice` prompt. The setting is private to the current session. It resets after 30 minutes of inactivity or a worker restart.

## Phone rehearsal

Use a worker running this version, a private Telegram chat and a disposable test diary.

1. Choose **বাংলা** and add a rice plot with a planting date. Enable `/voice` and send `/lowdata`.
2. Send a short voice note saying **আজ কী দেখব?**. The bot should show the transcript as text. Tap **🔊 শুনুন** to hear it once. Listening leaves the transcript unconfirmed. Tap **হ্যাঁ, ব্যবহার করুন** only if it is correct.
3. Open `/today` for a routine water check. Verify the plot, date, source name and timed action. Tap **বিস্তারিত দেখুন** for the full source link and history. The action should stay the same.
4. With a plan for tomorrow, check the corresponding task in the short view. If AI review is available, the full view explains what gets sent. Only the separate review button requests a ranking.
5. Switch to English with `/language`. Check **Show details**. Return to Bengali and enable voice again to test playback. `/text` turns off voice and leaves low data mode on.
6. Start `/work`, reach the preview and send `/lowdata off`. Check the original confirmation buttons. The task should save only when confirmed. Use `/forget` and confirm to remove the test diary.

## What to expect

- Telegram still needs an internet connection. Incoming recordings, Geniffy calls and any configured forecast requests still use data. The main saving is that no voice reply downloads automatically in this mode.
- Audio is optional for short transcript reviews and supported Bengali next steps with Piper enabled. If playback fails, the text remains available. The bot keeps the current buttons in session memory. It does not store an audio recording for replay.
- The full daily view is a snapshot of the same result. Opening it makes no new forecast, diary or AI request. For a fresh recommendation, run `/today` again. A new prompt, a new day or a session reset invalidates the old details button.
- Confirmation screens, emergency responses, symptom follow-ups, official warnings and simulated drill labels retain their full text. Low data mode does not grant memory, voice or alert consent.

## Automated checks

Run from the project root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -k low_data
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\ruff.exe format --check app tests
```

The tests use temporary diaries, mocked Telegram delivery and synthetic speech. Check real phone playback and data use separately before recording a demo.
