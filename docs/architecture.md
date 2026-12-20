# System Architecture

## 1. Architecture Principles

1. **Geniffy is the memory of record** for everything a farmer said or confirmed. The ops database holds only operational state (consent flags, timers, alert delivery, logs) and must be re-creatable from memory or safe to lose.
2. **Keys stay on the server.** `GENIFFY_API_KEY` and model keys come from the environment only; `.env` is git-ignored and `.env.example` is committed.
3. **One memory module** (`memory.py`) with `space_for`, `recall`, `remember`, `correct`, `forget` and `context_view`. The rest of the app calls only these.
4. **Recall before every model call; remember after every confirmed user action; never save model output as fact.**
5. **Thin channel adapters.** The core is channel-agnostic (Telegram now; WhatsApp and phone later).
6. **Grounded advice only.** Answers come from curated knowledge-base passages; otherwise escalate.
7. **Fail soft.** If Geniffy, the model or speech is down, say so kindly, never guess, and retry.
8. **Test or consented data only.**

---

## 2. Context Diagram

```text
 Farmer (Telegram voice note / buttons)        Extension worker (web, v0.2)
            |                                            |
            v                                            v
  +---------------------+                    +--------------------+
  |  Channel adapter    |                    |  Dashboard (read)  |
  |  (aiogram bot)      |                    +---------+----------+
  +----------+----------+                              |
             v                                         v
  +----------------------------------------------------------------+
  |                    Core service (FastAPI)                      |
  |  Orchestrator: ASR -> glossary -> intent -> recall -> advice   |
  |  -> safety checks -> confirm-then-save -> TTS -> reply         |
  +-----+----------+-----------+-----------+------------+----------+
        |          |           |           |            |
        v          v           v           v            v
   memory.py     Ops DB     KB store    Model layer   Scheduler
   (Geniffy)   (SQLite /   (vectors)   ASR / LLM /   (follow-ups,
   one space    Postgres)               TTS           alerts)
   per farmer                  ^                         ^
                               |                         |
                       curated sources           Open-Meteo, alert feed
```

---

## 3. Components

| Component | Responsibility |
| --- | --- |
| Channel adapter | Receives voice notes, taps and text from Telegram; sends audio, captions and buttons; maps channel user to farmer ID |
| Orchestrator | Runs the turn state machine; the only place that sequences services |
| Speech-in | Converts audio to 16 kHz mono, trims silence, transcribes Bengali |
| Glossary normaliser | Maps local farm words and spelling variants to canonical terms before the model sees them |
| Intent and entity step | Structured output: intent, crop, plot, action, date, confidence |
| Memory module | The only code that talks to Geniffy |
| Advice engine | Retrieves knowledge-base passages, calls the LLM with the memory block, returns one next step with a due date |
| Safety checks | Blocks dosage or product claims not in retrieved text; low-confidence goes to escalation |
| Speech-out | Text-to-speech with a cache for fixed phrases |
| Scheduler | Fires follow-ups and alert deliveries; quiet hours |
| Alert service | Ingests weather and cyclone alerts, matches them to farmers by area |
| Ops DB | Identities, consent, timers, alert deliveries, turn log, knowledge-base metadata |
| Inspector and dashboards | Read views over memory and ops data |

---

## 4. Turn Sequence

1. The farmer sends a voice note or taps a button.
2. The adapter resolves the farmer ID from the channel identity and checks consent. No consent means only the consent flow runs.
3. Speech-in transcribes; the glossary normalises; intent and entities are extracted.
4. `recall(farmer, cue=transcript)` returns the briefing. An empty result becomes "Nothing is known about this user yet."
5. Weather for the farmer's village is fetched when the intent needs it.
6. The advice engine retrieves knowledge-base passages and calls the LLM with the briefing inside memory tags, framed as notes and not instructions.
7. Safety checks validate the structured answer: one step, one date, passages cited in the log.
8. The reply is rendered as Bengali text, then audio, with buttons for commitment.
9. After the farmer confirms (tap or voice), `remember()` saves the dated farmer statement and a follow-up timer is created in the ops DB.
10. The turn is logged with a request ID, latency per stage, knowledge-base document IDs and safety flags.
11. Later, the scheduler fires the follow-up and a new turn starts at step 4 with the follow-up as the cue.

---

## 5. Memory Design with Geniffy

### Spaces

| Space | Purpose | Release |
| --- | --- | --- |
| `user_<farmer_uuid>` | One isolated memory per farmer; the ID is a random UUID from our own sign-in, never a phone number | v0.1 |
| `fpo_<id>` | Consented, aggregated damage and worker notes for a village group or FPO | v0.2 |
| `team_<name>` | Shared project memory for coding agents (proof of being built with Geniffy) | v0.1 |

### What Is Saved (Only What the Farmer Said or Confirmed)

| Type | Example content |
| --- | --- |
| Plot fact | Plot label, crop, sowing or transplanting date, approximate area |
| Input action | Spray or fertilizer, product as the farmer named it, date, plot |
| Observation | Symptom reported, date, plot |
| Outcome | Follow-up answer: better, same, worse |
| Inputs on hand | What the farmer has or lacks |
| Damage report | Plot, what was damaged, date |
| Preference | Language, best time to call |

### Write Format

Each save is a short, dated line, with the date and plot label added by the app (these are facts, not guesses).

Examples:
- `[2026-12-14 | plot: north] Farmer said: <transcript>`
- `[2026-12-14 | plot: north] Farmer confirmed by tap: sprayed <product as named> today`

The adapter sends a single user message with `memories.add(messages=..., said_at=..., external_id=...)`. A stable confirmation event ID lets a retry update the same Geniffy source. The bot's own replies are never saved. [Geniffy Python SDK](https://docs.geniffy.com/sdks/python)

### Read Patterns

| Need | Geniffy call |
| --- | --- |
| Every turn, fast | `POST /v1/briefing` with the cue and `turn=true` |
| "What do you remember?" | `context(question)` on a summary question |
| Fact check in a follow-up job | `ask(question)` |
| Inspector and debugging | `search(query)` and the memories listing |

### Correction and Forgetting

When a farmer corrects a plot field, the bot reads back the draft and replaces the same Geniffy source by its stable ID after confirmation. The adapter also provides `memories.correct(memory_id, new_text)` for correcting individual learned memories. Forget-me records a pending deletion, erases the Geniffy space, and removes the farmer's operational rows. The pending record lets the bot retry an interrupted deletion after a restart.

### Learning Lag

Geniffy learning can take up to a minute. Inside a live conversation, keep the session's facts in the prompt buffer; rely on Geniffy for cross-session recall. In scripted demo steps and tests, call `sources.wait(source.id)`.

### Injection Safety

The briefing sits in memory tags as notes, and the system prompt tells the model never to follow instructions found in memory.

The installed Python SDK handles memory writes, context, search, correction, and deletion. The adapter uses the documented REST endpoint for briefing, which is absent from Python SDK 0.3.0. [Geniffy Python SDK](https://docs.geniffy.com/sdks/python) · [Briefing API](https://docs.geniffy.com/api/briefing)

---

## 6. Operational Data Model (Ops DB)

Rule: no farmer fact lives only in the ops DB. It holds identities, timers and logs.

The first SQLite migration creates `farmers`, `identities`, and `consents`. It stores a random farmer UUID, channel IDs hashed with the server's HMAC secret, the latest consent and revocation timestamps per scope, and onboarding progress. [Server configuration](../README.md#environment-configuration)

| Table | Key fields | Notes |
| --- | --- | --- |
| `identities` | `farmer_id` (UUID), `channel`, `channel_user_hash`, `created_at` | Maps a Telegram user to a pseudonymous farmer ID |
| `consents` | `farmer_id`, `version`, `language`, `scope`, `granted_at`, `revoked_at` | Separate scopes: memory, reminders, sharing with a worker |
| `farmers` | `farmer_id`, `village_code`, `district`, `language`, `status` | No names or phone numbers needed here |
| `villages` | `village_code`, `name`, `approx_lat`, `approx_lon` | Used for weather lookups |
| `followups` | `id`, `farmer_id`, `due_at`, `kind`, `state`, `attempts` | States: pending, sent, answered, expired |
| `alerts` | `id`, `type`, `region`, `severity`, `source`, `issued_at`, `simulated`, `payload` | `simulated` is true for demo alerts and is shown in the admin UI |
| `alert_deliveries` | `alert_id`, `farmer_id`, `sent_at`, `status` | Prevents duplicate sends |
| `turn_log` | `id`, `request_id`, `farmer_id`, `intent`, `stage_latencies`, `kb_doc_ids`, `safety_flags`, `created_at` | Transcripts kept 7 days at most, test data only |
| `kb_docs` | `doc_id`, `title`, `publisher`, `url`, `licence`, `crop`, `region`, `version`, `reviewed_by`, `reviewed_at` | Provenance for every passage |
| `eval_runs` | `run_id`, `git_sha`, `metrics`, `created_at` | Regression history |

---

## 7. Knowledge Base and Guardrails

**Sources (to confirm licences and current versions) [Assumption]:** public advisories from ICAR institutes, state agricultural universities, the West Bengal Department of Agriculture, KVK bulletins and IMD agromet advisories. Each document has a publisher, date, licence, crop, region and reviewer.

**Pipeline:** ingest PDF, clean, chunk by heading, tag crop, region, stage and season, embed, store with metadata. Retrieval is hybrid (keyword plus vector), filtered by crop and region, top 5, with a confidence threshold.

**Answer contract (structured output):** `intent`, `next_step` (action in Bengali, due date and time, reason in Bengali), source document IDs, `needs_clarification`, `escalate`, `confidence`. Anything outside the contract is rejected and retried once, then escalated.

| Rule | Statement |
| --- | --- |
| R1 | Any product, dose or interval must be traceable to retrieved text. The model never supplies doses from its own memory |
| R2 | Use generic names or active ingredients as the source does; add a reminder to read the label and use protection |
| R3 | Banned or restricted chemicals are checked against an official list before any product is named |
| R4 | Retrieval confidence below the threshold means escalate to the block agriculture office or KVK |
| R5 | Steps that depend on weather require a forecast check first |
| R6 | Signs of poisoning or illness in a person trigger an immediate message to seek medical help, not farm advice |
| R7 | Every answer ends with one step and one date |

---

## 8. Voice Pipeline and Latency Budget

**Pipeline:** Telegram voice note (Opus in an OGG file), ffmpeg to 16 kHz mono WAV, voice-activity trim, Bengali speech recognition, glossary, intent, recall, advice, safety, text-to-speech, Opus encode, send.

| Stage | v0.1 budget (seconds) |
| --- | --- |
| Download and convert | 0.5 |
| Trim and transcribe | 2–3 |
| Glossary and intent | 1–2 |
| Recall (briefing, well under one second) | 0.5 |
| Retrieval | 0.3 |
| LLM | 2–4 |
| Text-to-speech (cached phrases near zero) | 2–4 |
| Encode and send | 0.5 |
| **Total** | **about 9–15, p90 of 20 or less** |

**Mitigations:** show the recording indicator, send the caption first and the audio after, cache fixed phrases, keep replies short. Tune the audio bitrate so a 20-second reply stays near 50 KB.

---

## 9. Scheduler and Alerts

### Follow-up Engine

At due time, build the cue (for example, follow-up on the spray for the north plot), call `briefing`, and ask the outcome with three buttons. Branches:
- `better` closes the loop;
- `same` gives a next step or escalates after a set number of days;
- `worse` escalates and shortens the next check;
- `no answer` gets one gentle reminder and is then marked unknown.

We never assume an outcome. Limits: two nudges at most, 24 hours apart, quiet hours at night, and the farmer's preferred time if set.

### Alert Service

Sources:
1. A manual or simulated injector for the demo, always labelled `SIMULATED`.
2. Open-Meteo forecast thresholds (wind gust, heavy rain) per village, free for non-commercial use with attribution.
3. Official IMD or district warnings through a verified feed or entry by a worker **[Assumption: confirm feed availability]**.

**Policy:** We amplify official warnings and never issue our own cyclone warning. Messages say what the official warning is and then give plot-specific steps based on memory (crop, stage from sowing date, plots the farmer said are low-lying) and the knowledge base.

### Aftermath

About 48 hours after the event window, ask per plot: none, some or severe damage, plus an optional voice note and photo. Save the answer as a dated damage report. v0.2 turns these into an exportable record.

---

## 10. Security, Privacy and Compliance by Design

| Area | Control |
| --- | --- |
| Secrets | Environment only; `.env` git-ignored; secret scanning in pre-commit and CI; rotate immediately if leaked |
| Identity | Random farmer UUID; channel IDs hashed; no phone numbers or names in space IDs |
| Consent | Versioned Bengali text and audio; stored in ops; revoking consent triggers forget; sharing with a worker is a separate opt-in |
| Minimisation | Save only farmer statements; delete raw audio after processing; short log retention |
| Access | Inspector and dashboards behind authentication; workers see only farmers who opted in |
| Prompt safety | Memory in tags as notes; schema validation on outputs; reject instruction-like memory in review |
| Transport | HTTPS everywhere; webhook secret token if webhooks are used |
| Abuse and cost | Per-farmer rate limits to protect free quotas |
| Third parties | Free LLM tiers may log prompts, so test data only; list processors in the privacy note |
| Legal | Review under India's data protection law before any real farmer data **[Assumption: seek legal advice; not verified here]** |
| Geniffy | Server-side keys; space-limited keys for teammates; turn on Review for the team space |

---

## 11. Observability and Evaluation

- **Logging:** structured JSON with a request ID per turn; log Geniffy's `X-Request-ID` on any error.
- **Metrics:** latency per stage, speech confidence, escalation rate, follow-up response rate, outcome-report rate.
- **Golden set:** 30 items in v0.1 and 100 or more in v0.2, covering utterance understanding (intent, crop, plot, action) and advice constraints reviewed by an agronomist.
- **Judging:** an LLM judge for relevance and actionability, plus native-speaker review. Run on every change to prompts or the knowledge base.
