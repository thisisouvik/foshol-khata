# Demo, Submission and Judging Plan

## 1. Mapping to the Judging Rubric

| Criterion (weight) | How we earn it | Evidence in the demo |
| --- | --- | --- |
| Geniffy depth (30%) | One space per farmer; `briefing` with a cue on every turn; `context` for the diary; `ask` for fact checks; `search` for the inspector; `correct` on crop change; `forget_space`; a team space for coding agents; an FPO space in v0.2. Remove Geniffy and follow-ups and recall disappear | Inspector shows memories; code links in the README |
| Technical execution (20%) | Reliable loop, tests, CI, error handling, clean module boundaries | Test run and a live restart |
| Problem and impact (20%) | Cyclone-belt farmers, cited evidence, clear before and after | Opening scene and impact slide |
| Memory moment and demo (15%) | App restarted, then the bot recalls the plot and spray and asks the outcome | Scenes 3 and 4 below |
| UX and creativity (15%) | Voice-first Bengali, visible memory, correct and forget | Scene 6 |

---

## 2. Three-Minute Video Storyboard

| Time | Scene | What it shows |
| --- | --- | --- |
| 0:00–0:20 | Problem | Generic advice, no damage record, who it hurts, one verified statistic |
| 0:20–0:50 | Save | Consent; farmer reports leaf spots; one step and a date; farmer confirms the spray; inspector shows the saved line |
| 0:50–1:10 | Return | App stopped and restarted; time passes (state the real elapsed days) |
| 1:10–1:50 | Retrieve and continue | Bot recalls plot and spray date, asks the outcome; the answer changes the next step |
| 1:50–2:20 | Cyclone | Simulated, labelled alert; plot-specific step; damage check-in saved |
| 2:20–2:45 | Control | What do you remember; crop change and correct; forget me |
| 2:45–3:00 | Built with Geniffy | MCP proof, architecture slide, next steps |

---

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
