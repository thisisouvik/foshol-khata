# Conversation and Voice UX Design

## 1. Design Principles

1. **One step, one time.** Every conversation ends with exactly one action and when to do it.
2. **Voice first, buttons second, text last.**
3. **Short.** Three sentences or 25 seconds at most.
4. **Recall visibly.** Open with one remembered fact to prove memory and build trust.
5. **Never guess.** Low confidence means one clarifying question or a hand-off.
6. **Confirm before saving.** Read the fact back; save only on yes.
7. **Use the farmer's words** for crops and plots (for example, "উত্তরের জমি").
8. **Be kind about loss.** No blame after damage.

---

## 2. Turn State Machine

```text
LISTEN -> UNDERSTAND (speech, glossary, intent) -> RECALL (briefing)
-> CLARIFY (one question at most) -> ADVISE (knowledge-base grounded)
-> COMMIT (will you do it: yes or not now) -> SAVE (only confirmed facts)
-> CLOSE (next step and when)
```

Asynchronously:

```text
FOLLOW-UP -> CHECK OUTCOME -> SAVE OUTCOME -> NEXT STEP
```

---

## 3. Core Flows

| Flow | Trigger | Steps | Saved to memory |
| --- | --- | --- | --- |
| A Consent and onboarding | First message | Greet, explain, ask consent, capture village, plots, crops, sowing dates, read back | Plot facts, preferences (farmer-confirmed) |
| B Problem report (demo core) | Voice note about a crop problem | Recall plot, one clarifying question, KB-grounded advice, ask for commitment, set follow-up | Observation, confirmed action with date |
| C Follow-up check | Scheduler at due time | Recall action, ask result with three buttons, branch to next step or escalate | Outcome |
| D Cyclone warning and aftermath | Alert for the farmer's area | Plot-aware step with a deadline, then a check-in about 48 hours later, damage per plot | Damage report per plot with date |
| E Memory control | "What do you remember", "fix this", "forget me" | Read back, correct on yes, or erase | Corrections; forget removes everything |
| F Escalation | KB gap, unsafe or unsure | Say plainly it is unsure, point to the block agriculture office or KVK, check back on a date | Hand-off note |

---

## 4. Sample Dialogue (Bengali)

> To be reviewed by native speakers and farmers.

### Consent (Flow A)

- **Bot:** "নমস্কার! আমি ফসল খাতা। আপনার জমি, ফসল আর স্প্রের কথা মনে রাখতে আমার আপনার অনুমতি লাগবে। রাজি থাকলে ‘হ্যাঁ’ বলুন। যখন খুশি ‘ভুলে যাও’ বললে আমি সব মুছে দেব।"
- *Gloss:* Hello, I am Foshol Khata. To remember your land, crops and sprays I need your permission. Say yes if you agree. Say forget at any time and I will erase everything.

### Problem Report (Flow B)

- **Farmer (voice):** leaf spots on paddy.
- **Bot:** "আপনার উত্তরের জমির ধানের কথাই বলছেন তো?" *(You mean the paddy in your north plot?)* Then one question, then the KB-grounded step.
- **Close:** "পরের ধাপ: [পরামর্শ] ১৪ ডিসেম্বর সকালে। ১৯ ডিসেম্বর আমি জিজ্ঞেস করব দাগ কমেছে কি না।" *(Next step: [advice] on the morning of 14 December. On 19 December I will ask whether the spots have reduced.)*

### Follow-up (Flow C)

- **Bot:** "১৪ তারিখে আপনি উত্তরের জমিতে স্প্রে করেছিলেন। দাগ কি কমেছে?"
- **Buttons:** `কমেছে` · `একই আছে` · `বেড়েছে`

**Demo-data caution:** A December scenario must be agronomically plausible for the chosen crop stage. Have a KVK or agronomist check the crop calendar before recording **[Assumption]**.

---

## 5. Voice Rules

- Numbers, dates and quantities are written as words before text-to-speech.
- Prefer day and date ("শনিবার, ১৯ ডিসেম্বর") over "in five days".
- Pre-render fixed phrases (consent, greetings, buttons) as cached audio.
- When speech confidence is low, repeat what was understood and ask yes or no instead of free speech.
- Every reply has a caption of two lines or less, for shared phones and noisy places.
