# Product Idea, Vision & Requirements

## 1. Vision and Problem

**Vision:** Every Bengal farmer has a trusted advisor that remembers their fields, tells them one thing to do next and when, and keeps an honest record of what happened, including after a cyclone.

### Problems We Address

- **Generic advice.** Radio, apps and dealers ignore each farmer's soil, sowing date, sprays and past damage (PS-04 brief).
- **No follow-through.** Advisory tools answer a question and stop. Nobody asks whether the spray worked.
- **No damage record.** After Amphan and Yaas, nobody tracked which plots were hit. A CAG audit of Amphan relief flagged gaps in damage assessment and beneficiary identification **[Verified]**.
- **Language and literacy.** Most tools are text-heavy and not in Bengali.

---

## 2. Evidence Base (Research, December 2026)

| Source | Finding | Implication for us |
| --- | --- | --- |
| FarmerChat paper (arXiv 2409.08916) | Most users ask one question per topic; vague queries are common; trust grows when advice works on the farmer's own field; users asked for simpler language and offline use | Ask less, remember more, close the outcome loop |
| AIEP learnings (arXiv 2601.11537) | The right answer depends on plot history, fertilizer already applied and inputs available, which is hard to represent today; 50% of farmers who did not act cited inputs or money; speech/translation errors on farm words | Plot ledger, inputs-on-hand question, Bengali farm glossary |
| FarmerChat 2.0 (AgroSpectrum, Aug 2026) | Proactive prompts and an evolving profile from crop, location, season and past questions; about Rs 33 per farmer per year; about 60% of active users act on advice; leadership names memory as the next step | Memory alone is not a moat. Compete on outcomes, damage records, Bengal focus and a worker view |
| Krishi Katha (Precision Development) | 100k+ farmers in 23 West Bengal districts via 2–3 outbound voice calls a week; relevance limited by lack of farmer-specific information | The Bengal incumbent is outbound and zone-level. We are two-way and plot-level |
| West Bengal crop insurance (press and audit reports) | Bangla Shasya Bima is state-funded and 46 lakh farmers have benefited; PMFBY damage can be registered by app or helpline | A dated farmer-held record may help at claim time **[Assumption: validate]** |

---

## 3. Positioning and Differentiation

**Positioning statement:** For small farmers in Bengal's cyclone belt who get generic advice, Foshol Khata is a Bengali voice diary that remembers each plot, follows up on every action and keeps a dated damage record. Unlike general advisory apps, it learns from what happened on this farmer's own field.

| Competitor | Strength | Gap we target |
| --- | --- | --- |
| FarmerChat 2.0 | Scale, vetted knowledge base, voice/photo, proactive prompts | Profile built from questions, not logged actions and outcomes; Bengali coverage unconfirmed |
| Krishi Katha | Reach and Bengali IVR in West Bengal | Outbound, agro-zone level; little personalisation |
| Matir Katha and state apps | Government backing | Expert-call model, not a remembering diary |
| KissanAI, MahaVISTAAR, others | Multilingual voice assistants | Not Bengal-specific; no plot-level event memory |

### Differentiators

- **D1:** Plot-level event memory with outcomes.
- **D2:** Cyclone-aware, plot-specific next steps and a damage log.
- **D3:** Bengali-first farm glossary.
- **D4:** Extension-worker/FPO view (v0.2).
- **D5:** Visible memory with correct and forget-me.

**Honest risk:** Digital Green can ship similar features. Our moat is a niche, local partnerships and outcome data, not technology. We keep the door open to partnering.

---

## 4. Users and Personas

| Persona | Description | Needs |
| --- | --- | --- |
| P1 Farmer (primary) | Smallholder, about 0.5–2 ha, several plots, paddy and potato **[Assumption]**, low-end Android or shared phone, limited reading, Bengali dialects, data-constrained | Plain voice advice, one step and when, trust, no typing |
| P2 Extension worker / FPO coordinator (secondary, onboarding channel) | Supports 100–300 farmers, has a smartphone | Who is at risk, who did not act, what was damaged after a cyclone |
| P3 Programme owner (later) | NGO, insurer or department | Consented, aggregated outcomes |
| P4 Judge / admin (hackathon) | Inspects the product | Visible memory timeline, quick reset |

---

## 5. Goals and Non-Goals

### v0.1 Goals

- A working Bengali voice loop that shows save, return, retrieve and continue.
- One memory space per farmer with consent.
- Plot-aware follow-up.
- A simulated cyclone flow.
- "What do you remember?", correct, and forget-me.

### Non-Goals

- Diagnosing disease from photos (use the knowledge base or escalate).
- Replacing official cyclone warnings.
- Filing insurance claims.
- Selling inputs.
- Real farmer data before consent and legal review.
- Languages other than Bengali.

---

## 6. Success Metrics

| Stage | Metric | Target |
| --- | --- | --- |
| Hackathon | Live demo of all four steps without edits | Pass |
| Hackathon | Distinct Geniffy capabilities in the core flow (spaces, briefing, context, correct, forget, search) | At least 6 |
| Hackathon | Scripted Bengali test utterances where crop, plot and action are understood | At least 24 of 30 |
| Hackathon | Voice reply latency, 90th percentile, demo hardware | 20 s or less |
| Pilot (10–20 farmers, 3 weeks) | Confirm-action rate, outcome-report rate, week-3 return rate, usefulness (1–5), worker minutes saved | Set after baseline |

---

## 7. Functional Requirements

| ID | Requirement | Priority | Release |
| --- | --- | --- | --- |
| F-01 | Bengali voice and text consent before anything is saved; revocable at any time | Must | v0.1 |
| F-02 | Onboarding by voice: optional name, village and district, plots (label, crop, sowing date), each read back for confirmation | Must | v0.1 |
| F-03 | Voice-note input, transcription, farm-glossary normalisation | Must | v0.1 |
| F-04 | Recall before every model call using `briefing` with the message as cue | Must | v0.1 |
| F-05 | Advice grounded in the curated knowledge base; exactly one next step with a date or time; refuse and escalate when unsure | Must | v0.1 |
| F-06 | Confirm-then-save: the farmer confirms an action by tap or voice, then it is saved as a dated farmer statement | Must | v0.1 |
| F-07 | Follow-up scheduler that contacts the farmer at the due time, asks for the outcome and branches | Must | v0.1 |
| F-08 | Cyclone and heavy-weather flow: plot-aware step, post-event damage check-in, damage log (alert simulated in v0.1) | Must | v0.1 |
| F-09 | Bengali audio reply of 25 s or less plus a caption of two lines or less | Must | v0.1 |
| F-10 | "What do you remember?" by voice and text using `context` | Must | v0.1 |
| F-11 | Correct memory when crop, plot or season changes | Must | v0.1 |
| F-12 | Forget me: erase the Geniffy space, ops records and audio | Must | v0.1 |
| F-13 | Memory inspector page for judges and admins | Should | v0.1 |
| F-14 | Inputs on hand: "Do you have it?" and remember the answer | Should | v0.1 |
| F-15 | Golden test set for Bengali utterances and advice (30 items) | Must | v0.1 |
| F-16 | Photo attached to an event as evidence | Could / Should | v0.1 / v0.2 |
| F-17 | Read-only worker dashboard with village view | Should | v0.2 |
| F-18 | Exportable damage record (PDF and voice read-out) | Should | v0.2 |
| F-19 | Agronomist review workflow for the knowledge base | Should | v0.2 |
| F-20 | WhatsApp channel; phone (IVR) via Pipecat; mandi price alerts; scheme and insurance document checklist | Could | v1.0 |
| F-21 | Input-shop credit and purchase ledger | Could | v1.0 |

---

## 8. Non-Functional Requirements

| Area | Requirement |
| --- | --- |
| Performance | Voice reply p90 of 20 s or less in v0.1; 10 s or less by v1.0 |
| Bandwidth | Reply audio at 50 KB or less; inbound audio compressed; text fallback |
| Reliability | Fail soft: if a service is down, apologise, never guess, retry |
| Privacy | Consent first; pseudonymous space IDs; no phone numbers or names in memory IDs; raw audio deleted after processing; test or consented data only |
| Safety | Pesticide and dosage statements only from vetted sources; always escalate when unsure |
| Accessibility | Voice and buttons first; numbers and dates spoken as words; no reading required |
| Cost | Free tiers first; track cost per farmer per month against the Rs 33 per farmer per year benchmark |
| Maintainability | One memory module; typed configuration; CI with tests and secret scanning |

---

## 9. Release Scope

| Release | Window | Theme | Contents |
| --- | --- | --- | --- |
| v0.1 Demo | 12–19 Dec 2026 | Prove the memory loop | Telegram, Bengali voice, 1 region, 2 crops, consent, plot memory, confirm-then-save, follow-up, simulated cyclone flow, memory view, correct, forget, inspector |
| v0.1.1 Final day | 26 Dec 2026 | Hardening | Fixes from judging feedback; live add-a-memory and restart readiness |
| v0.2 Pilot-ready | Jan 2027 | Make it usable by real people | Worker dashboard, FPO space, damage export, photo evidence, reviewed knowledge base, Postgres, deployment, reviewed consent text |
| v1.0 | Q1–Q2 2027 (indicative) | Reach | WhatsApp, phone calls, more districts and crops, mandi alerts, scheme and insurance checklist, input ledger |
| v2 | H2 2027 onward | Scale | Edge speech, remote-sensing links, more languages, partner APIs |
