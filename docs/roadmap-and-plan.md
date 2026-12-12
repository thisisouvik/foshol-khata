# Implementation Plan and Roadmap

## 1. Repository Layout

```text
foshol-khata/
  README.md  LICENSE  .env.example  .gitignore  docker-compose.yml
  app/
    main.py                  FastAPI entry
    config.py                typed settings from environment
    memory.py                ONLY file that talks to Geniffy
    orchestrator.py          turn state machine
    channels/telegram.py
    speech/ asr.py tts.py audio.py glossary.py
    nlu/intent.py
    advice/ retrieve.py engine.py safety.py schemas.py
    scheduler/ followups.py alerts.py
    integrations/openmeteo.py
    db/ models.py migrations/
    admin/ inspector.py templates/
  kb/ sources/ processed/ glossary_bn.yaml
  eval/ golden_utterances.yaml golden_advice.yaml run.py
  tests/ test_memory_roundtrip.py test_flows.py
  docs/ architecture.md demo-script.md consent_bn.md
```

---

## 2. Roles

| Role | Owns |
| --- | --- |
| Person A: voice, channel, infrastructure | Telegram adapter, audio, speech-to-text and text-to-speech, latency, CI, demo rig, deployment |
| Person B: memory, advice, product | `memory.py`, orchestrator, knowledge base, safety rules, scheduler, evaluation, README and video |
| Both | Daily integration, rehearsals, Geniffy MCP proof, submission |

---

## 3. Build Plan for the Online Round (12–19 December 2026)

| Day | A: voice and infrastructure | B: memory and advice | Exit criteria |
| --- | --- | --- | --- |
| 1 Sat 12 Dec | Geniffy account and key; coding agents connected over MCP (screenshot); repo, CI, secret scan; Telegram echo bot; test speech-to-text on 10 clips | `memory.py` and the round-trip test (write, wait, briefing, erase); consent script | Round-trip test green; a voice note is transcribed |
| 2 Sun 13 Dec | Glossary v1 (about 100 terms); audio pipeline; text-to-speech with phrase cache | Ops DB schema; onboarding flow; briefing in the prompt; ingest 5–10 documents for two crops | Onboarding saves plots to memory; spoken Bengali reply works |
| 3 Mon 14 Dec | Latency profiling; **record real session 1** | Advice engine, schemas, safety rules; confirm-then-save | Flow B works end to end |
| 4 Tue 15 Dec | Inspector page | Follow-up scheduler; Flow C; correct and forget flows | Follow-up fires and recalls the spray |
| 5 Wed 16 Dec | Alert injector; Open-Meteo thresholds | Cyclone flow; damage check-in; golden set of 30 | Flow D works with a simulated alert |
| 6 Thu 17 Dec | Error paths, rate limits, fallback to text; restart-safety test | README and architecture notes; fix top golden-set failures; cut list decision | Rehearsal 1 passes |
| 7 Fri 18 Dec | Record follow-up session (four days after session 1) and the 3-minute video | Developer feedback form; submission checklist | Video and repo ready |
| 8 Sat 19 Dec | Buffer | Submit early in the day | Submitted before the deadline; late entries are not accepted |

---

## 4. Final Day (26 December 2026)

Prepare a stable rig with a local fallback, a rehearsed restart, and a rehearsed live "add a new memory" moment. Keep any new feature small (for example photo evidence). A backup video is allowed only if venue internet fails, so test the venue network early.

---

## 5. Validation and Pilot Plan (Late December to Mid-January)

| Step | Activity |
| --- | --- |
| 1 | Interview 10 farmers and 2–3 extension or FPO workers in a cyclone-belt district; see [appendices.md](./appendices.md#appendix-c-interview-guide) |
| 2 | Agree a pilot partner (KVK, FPO, SHG or block office) and a named agronomist reviewer |
| 3 | Review consent text with native speakers and take legal advice on data handling |
| 4 | Pilot with 10–20 farmers for three weeks; measure confirm-action rate, outcome-report rate, week-3 return rate, usefulness, worker time saved |
| 5 | Decision gate: continue, change, or stop |

---

## 6. Roadmap

| Horizon | Epics |
| --- | --- |
| Now (v0.1) | Consent, plot memory, voice loop, confirm-then-save, follow-up, simulated cyclone flow, memory view, correct, forget, inspector |
| Next (v0.2) | Worker dashboard, FPO space, damage export, photo evidence, reviewed knowledge base, Postgres, deployment |
| Later (v1.0) | WhatsApp, phone calls, more districts and crops, mandi alerts, scheme and insurance checklist, input ledger |
| Future (v2) | Edge speech, remote-sensing links, more languages, partner APIs, plug-in service interface for weather, markets and schemes |

---

## 7. Working Agreements

- Public repository from day 1 with an open-source licence; commit often.
- Trunk-based development with small pull requests; CI must pass.
- No secrets in git; `.env.example` is always current.
- Every feature has a test or a demo script.
- Timebox: if a speech problem costs more than four hours, ship the text fallback and log it.
- Daily 15-minute sync at a fixed time.

---

## 8. Cut List if Behind (in Order)

1. Inspector polish
2. Photo evidence
3. Damage export
4. Live weather thresholds (keep the simulated alert)
5. Inputs on hand
6. Glossary expansion

**Never cut:** consent, the memory loop, follow-up, correct and forget.
