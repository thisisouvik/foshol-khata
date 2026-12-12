# UI Screens and Wireframes

## 1. Design Principles

- Telegram-native, large buttons, icon plus word, one idea per card, no text walls, Bengali first.
- Web views use the `Noto Sans Bengali` font family, 48 px minimum touch targets, high contrast and a dark mode.

---

## 2. Farmer Screens (Telegram)

| ID | Screen | Purpose | Elements |
| --- | --- | --- | --- |
| FS-1 | Welcome and consent | Get informed consent | Voice greeting, two-line caption, buttons: Yes, No, Tell me more |
| FS-2 | Plot setup | Capture plots by voice | Plot cards (label, crop, sowing date) with read-back and Edit |
| FS-3 | Advice card | The core reply | Audio, plot and crop line, one next step, when, buttons |
| FS-4 | Commitment | Confirm before saving | Will you do it: Yes, Not now, Repeat |
| FS-5 | Follow-up check-in | Collect the outcome | Audio, reminder of what was done, three outcome buttons |
| FS-6 | Weather alert card | Plot-aware warning | Official warning source, step per plot, deadline |
| FS-7 | Damage check-in | Record damage per plot | Plot list, none/some/severe, optional voice and photo |
| FS-8 | My diary | What do you remember | Audio and short list by plot with dates; Fix this and Forget buttons |
| FS-9 | Fix this | Correct memory | Read-back of new fact, Yes or No |
| FS-10 | Forget me | Erase everything | Two-step confirmation, then confirmation of deletion |
| FS-11 | Escalation and error | Honest limits | Plain message, who to contact, when we will check back |

### Wireframe FS-3 (Advice Card)

```text
+---------------------------------------------+
|  [play 0:18]  voice reply                   |
|---------------------------------------------|
|  North plot | Paddy                         |
|  Next step: [advice from knowledge base]    |
|  When: Saturday 14 December, morning        |
|---------------------------------------------|
|  [ Yes, I will ] [ Not now ] [ Say again ]  |
+---------------------------------------------+
```

### Wireframe FS-5 (Follow-up)

```text
+---------------------------------------------+
|  [play 0:10]                                |
|  On the 14th you sprayed the north plot.    |
|  Have the spots reduced?                    |
|  [ Better ]  [ Same ]  [ Worse ]            |
+---------------------------------------------+
```

---

## 3. Admin and Judge Screens (v0.1)

| ID | Screen | Purpose |
| --- | --- | --- |
| AS-1 | Memory inspector | Timeline of a farmer's memories with dates, search box, briefing preview, correct and forget actions |
| AS-2 | Turn trace | Per-turn stages, latencies, knowledge-base documents used, safety flags |
| AS-3 | Demo controls | Reset a test farmer, trigger a follow-up now, inject a simulated alert, each clearly labelled. These change timing only; memory results are never mocked, and any time compression or seeded history is disclosed in the video |

---

## 4. Worker Dashboard (v0.2)

| ID | Screen | Purpose |
| --- | --- | --- |
| WS-1 | Village overview | List and map of opted-in farmers by status: on track, needs follow-up, at risk, damage reported |
| WS-2 | Farmer timeline | Dated events for one farmer, visible only with sharing consent |
| WS-3 | Alerts and aftermath | Per-plot damage counts after an event |
| WS-4 | Damage record export | PDF of farmer-reported, dated statements with a clear note that it is a farmer-reported record |

### Wireframe WS-1

```text
+-----------------------------------------------------------+
| Village: [select]   Filters: [Needs follow-up] [At risk]  |
|-----------------------------------------------------------|
|  List / map                       |  Summary              |
|  Farmer A  north plot  due 19 Dec |  On track          12 |
|  Farmer B  damage reported        |  Needs follow-up    5 |
|  Farmer C  no reply (2 nudges)    |  Damage reported    3 |
+-----------------------------------------------------------+
```
