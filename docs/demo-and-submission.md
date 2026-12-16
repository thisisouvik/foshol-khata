# Demo, Submission and Judging Plan

[Editable slides](../output/Foshol-Khata-Buildathon-2026.pptx) · [Three-minute replay](../output/diary-replay.mp4) · [Transcript](../eval_runs/rehearsal.json) · [Test results](../eval_runs/2026-12-14.md)

The silent replay shows actual responses from a disposable Geniffy diary. The Bengali panels are typeset excerpts. Telegram delivery and elapsed time are simulated. Record the live phone journey separately.

## 1. Mapping to the Judging Rubric

| Criterion (weight) | How we earn it | Evidence in the demo |
| --- | --- | --- |
| Geniffy depth (30%) | The bot saves confirmed records with stable source IDs. The inspector uses search and briefing. A confirmed deletion clears regular and practice spaces. | Timeline, trace and live tests |
| Technical execution (20%) | Reliable loop, tests, CI, error handling, clean module boundaries | Test run and a live restart |
| Problem and impact (20%) | Cyclone-belt farmers, cited evidence, clear before and after | Opening scene and impact slide |
| Memory moment and demo (15%) | App restarted, then the bot recalls the plot and planned work and asks the outcome | Scenes 3 and 4 below |
| UX and creativity (15%) | Voice-first Bengali, visible memory, correct and forget | Scene 6 |

---

## 2. Three-minute walkthrough

### Phase 16 live recording

| Time | Action | What to show |
| --- | --- | --- |
| 0:00–0:20 | [Try the sample diary](https://foshol-khata.vercel.app/?lang=en#diary-example) | Switch from **No change** to **Worse**. Explain that this preview uses fictional data and saves nothing. |
| 0:20–1:00 | Save | Open Telegram on a disposable account. Choose a language, consent and confirm a rice plot named North with a planting date. |
| 1:00–1:35 | Return and retrieve | Save a bund inspection with `/work`. Reopen the chat and show the same plot in `/diary` and the plan in `/history`. |
| 1:35–2:10 | Continue | Confirm completion. Open `/today` and explain which record matters. If offered, ask for a one-time AI review of the available actions. |
| 2:10–2:35 | Check prices | Open `/market`. Read the market, reporting date and unit. If there is no recent price, show that state and skip setting a target. |
| 2:35–3:00 | Give control back | Correct the crop and verify it in the diary. Demonstrate both deletion prompts only on the test account. |

Keep personal chats and tokens off screen. Capture the coding-agent MCP connection separately for the [Buildathon checklist](https://www.buildathon.studio1hq.com/rulebook). Do not wait for scheduled notifications during the recording.

### Existing silent rehearsal

| Time | Scene | What it shows |
| --- | --- | --- |
| 0:00–0:36 | Onboard | Enter from the website, choose Bengali, consent and confirm the fictional plot. |
| 0:36–1:12 | Save | Enable reminders and confirm a dated plan to inspect the field bunds. |
| 1:12–1:30 | Return | Recreate the conversation handler and reopen the database. Read the diary and plan. |
| 1:30–2:06 | Continue | Advance one day. Confirm completion and improvement, then show the outcome and IRRI citation. |
| 2:06–2:33 | Cyclone | Start a private SIMULATED drill, advance 48 hours and confirm a practice report. |
| 2:33–3:00 | Control | Correct the crop, show the changed source and erase the disposable diary. |

### Phone acceptance

1. Follow [local setup](../README.md#run-it-locally). Use one worker, a fresh test chat and a separate test database. Start at the website and verify the Telegram link opens the correct bot.
2. Choose বাংলা, consent, enter গোসাবা, উত্তর, ধান and ০৫/১১/২০২৪. Verify the read-back before confirming. Try `/voice` and say “আজ কী দেখব?” after enabling voice. Check both the transcript and cited reply.
3. Enable `/reminders`, enter `/work আল দেখা`, choose করব and আজ, then confirm. Stop the test worker with Ctrl+C. Restart it, check `/diary` and `/history`, then wait for the scheduled reminder or use the [Telegram demo controls](../README.md#disposable-telegram-test). Announce any time compression. The seeded preview is separate.
4. Confirm completion and report an outcome. Check that the next water question reflects it. Try `/drill`, use the labeled skip and confirm a fictional damage entry. Check `/diary`, correct the crop to আলু and repeat the question. Use both `/forget` confirmations only on the disposable account.
5. Record 30 voice uploads through receipt of the read-back. Separately track human confirmation time and failed replies. Sort durations and report the 27th with failures disclosed. Test on the venue network. Obtain independent Bengali and agricultural review before claiming field readiness.

## 3. Live-Final Checklist (26 December)

- Stable rig, charged devices, tested venue network, local fallback ready.
- Rehearsed restart and a rehearsed "add a new memory live".
- Test farmers pre-created; demo controls tested; backup video on hand (allowed only if the venue's internet fails).
- Every disclosure ready: simulated alert, any time compression, any seeded history.

---

## 4. Submission Checklist

- Working demo, public repository, README with where Geniffy is used and links to the files.
- Three-minute video of save, return, retrieve and continue.
- Developer feedback form submitted.
- `GENIFFY_API_KEY` only on the server and in the terminal; `.env` ignored; `.env.example` included.
- Screenshot or clip of the coding agent connected to Geniffy over MCP, plus a README note.
- Test or consented data only; pre-existing work disclosed (none planned).
- Bonus items done: correct memory and forget me.

---

## 5. README Outline

- Problem and users
- What it does
- Demo link and video
- Architecture picture
- Where Geniffy is used (a table of calls and files)
- How to run
- Configuration
- Tests
- Limits and disclosures
- Licence and credits (including Open-Meteo attribution)
