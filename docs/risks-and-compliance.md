# Risks, Safety, Privacy and Compliance

## 1. Risk Register

| ID | Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- | --- |
| R1 | Bengali speech errors on dialects and farm words | High | High | Glossary, read-back on low confidence, button answers, text fallback, golden set |
| R2 | Free LLM quota or outage | Medium | High | Router with failover, local fallback, caching, rate limits |
| R3 | Geniffy lag or outage | Medium | High | Session buffer, soft failure message, `sources.wait` in scripted steps, retries |
| R4 | Scope creep | High | High | Cut list; never-cut list |
| R5 | Wrong agricultural advice | Medium | Severe | Grounded answers only, escalation, agronomist review, no doses from model memory |
| R6 | Venue network failure on final day | Medium | High | Local models for fallback; backup video allowed only for network failure |
| R7 | Memory contaminated by model guesses | Medium | High | Confirm-then-save; never save replies; test T-05 and T-06 |
| R8 | Prompt injection through memory | Low | Medium | Memory in tags as notes, schema validation, Review |
| R9 | FarmerChat or others ship a similar feature | High | Medium | Niche focus, outcome and damage records, local partnerships, openness to partner |
| R10 | Licence limits (non-commercial TTS or weather, free-tier terms) | Medium | Medium | Track licences; plan paid or open alternatives before any commercial use |
| R11 | Real-data consent and legal exposure | Medium | High | Test data only until legal review |
| R12 | Time compression looks like faking | Medium | High | Run the follow-up after real elapsed days; disclose any compression |
| R13 | Text-to-speech quality or latency | Medium | Medium | Phrase cache; choose quality or speed per scene |
| R14 | Team availability | Medium | High | Daily sync; clear owners; early submission |

---

## 2. Safety Policy

- Pesticide and fertilizer statements come only from vetted sources, with a label-and-protection reminder; no dose from model memory.
- We amplify official cyclone and weather warnings and never issue our own.
- Health emergencies (for example poisoning symptoms) get an immediate message to seek medical help.
- We do not file insurance claims or promise outcomes. Any exported damage record is labelled farmer-reported.
- The bot says plainly that it is an automated assistant and offers a human contact (block agriculture office or KVK).

---

## 3. Ethics and Inclusion

Design for women, older and low-literacy users and shared phones. On a shared phone, ask before reading out anything sensitive. Test responses for gender and dialect bias. Keep the farmer in control: they can see, correct and erase their memory at any time.

---

## 4. Compliance Checklist Before Any Real Data

- Legal review under India's data protection law **[Assumption: not verified in this research]**.
- Versioned consent record with a grievance contact.
- List of data processors (hosted LLMs, speech, Geniffy) and where data is processed.
- Retention periods; no data from children.
- A documented process to export and erase on request.
