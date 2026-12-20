# Phase 18 · Session briefings and plot corrections

## What changes for a farmer

- After language selection and memory consent, the bot requests a Geniffy briefing once per chat session. A new `/start`, a worker restart or 30 minutes of inactivity starts a new session. Emergency referrals and deletion requests bypass the briefing.
- When the briefing mentions exactly one known plot, the bot can show its confirmed name and crop. The farmer still chooses between multiple plots. A missing briefing leaves normal diary commands available.
- The bot saves a plot edit only after confirmation. It corrects learned facts linked to the same farmer, plot and source. If Geniffy has no matching learned fact yet or correction fails, the bot reports that the diary was saved and memory sync could not be verified.
- Changing the crop or sowing date starts a new season, including when correcting a date. The preview warns the farmer before saving. Renaming a plot keeps its history active.
- Earlier work remains readable in `/history` as **Archived** or **আগের মরসুম**. It cannot be completed or treated again from that view. Current advice and rain messages exclude it. The scheduler checks the season before delivery and marks outdated check-ins as superseded.
- A routine task recorded after a symptom no longer hides its open review in `/today`.

## Manual check with a disposable diary

Use synthetic data and an isolated bot or test worker. Avoid running a second polling worker against the hosted bot.

1. Send `/start`, choose Bengali or English, and decline consent. Confirm there is no saved plot. Start again, consent, and add a rice plot called North with a past planting date.
2. Turn on check-ins with `/reminders`. Record a plan with `/work` and a dated observation with `/treatment`. Confirm each entry. Check `/today` and `/history`.
3. Send `/start` again and choose a language. In the authorized demo inspector, look for **Geniffy briefing** under **Turn trace**. Allow time for indexing. An empty briefing may omit the welcome hint.
4. Open `/diary`, edit North, select Crop and enter Potato. Cancel the preview. Confirm rice and its work are still current.
5. Repeat and confirm. Check the trace for **plot memory lookup**, **save** and, when a learned fact matches, **correction**. The **Briefing** tab shows the provider's current view, which can lag behind the saved plot.
6. Check that `/today` uses potato and that the old work appears only as archived history. Check **Timeline** for archived entries. Restart and switch back to rice. Earlier rice tasks must stay archived. Add a new task and check that it appears as current.
7. Use `/forget` and confirm deletion to clean up the disposable diary.

## Automated checks

Run from the repository root in PowerShell with the project virtual environment.

```powershell
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\ruff.exe format --check app tests
.\.venv\Scripts\python.exe -m pytest -q
```

For a real Geniffy round trip, configure the local API key and opt in for the test process. The test creates a synthetic plot in a disposable space, changes its crop, checks the saved source and briefing, and erases the space in cleanup.

```powershell
$env:RUN_GENIFFY_LIVE = '1'
try {
    .\.venv\Scripts\python.exe -m pytest -q tests/test_geniffy_live.py::test_confirmed_plot_correction
} finally {
    Remove-Item Env:RUN_GENIFFY_LIVE
}
```
