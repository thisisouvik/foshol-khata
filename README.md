<p align="center">
  <img src="https://www.buildathon.studio1hq.com/brand-kit/readme-banner.jpg" alt="Buildathon 2026 by Studio1" width="100%" />
</p>

<p align="center">
  <img src="web/public/brand.png" alt="Foshol Khata logo" width="84" height="84" />
</p>

<h1 align="center">ফসল খাতা · Foshol Khata</h1>

<p align="center">
  A bilingual (Bengali &amp; English) crop diary and field advisor for West Bengal smallholder farmers, built on Geniffy memory.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Buildathon-2026-2f8cff?style=flat-square" alt="Buildathon 2026" />
  <img src="https://img.shields.io/badge/Problem%20statement-PS--04-f26a1b?style=flat-square" alt="Problem statement PS-04" />
  <img src="https://img.shields.io/badge/Memory-Geniffy-17b26a?style=flat-square" alt="Built with Geniffy" />
  <img src="https://img.shields.io/badge/Telegram-@FosholKhatabot-26A5E4?style=flat-square&logo=telegram&logoColor=white" alt="Telegram @FosholKhatabot" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=nextdotjs&logoColor=white" alt="Next.js 16" />
  <img src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-5-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Tailwind%20CSS-4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind CSS 4" />
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/FastAPI-0.168-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/aiogram-3-2CA5E0?style=flat-square&logo=telegram&logoColor=white" alt="aiogram 3" />
  <img src="https://img.shields.io/badge/SQLite-SQLAlchemy%202%20%2B%20Alembic-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite with SQLAlchemy 2 and Alembic" />
</p>

<p align="center">
  <a href="#demo">Demo</a> ·
  <a href="#the-problem">Problem</a> ·
  <a href="#what-we-built">What We Built</a> ·
  <a href="#uniqueness-and-who-benefits">Uniqueness &amp; Impact</a> ·
  <a href="#how-geniffy-is-used">Geniffy</a> ·
  <a href="#how-it-works">Architecture &amp; Flow</a> ·
  <a href="#tech-stack">Tech Stack</a> ·
  <a href="#verification-and-testing">Verification</a> ·
  <a href="#run-it-locally">Run It</a> ·
  <a href="#team">Team</a>
</p>

---

## Demo

| Item | Status / Link |
| --- | --- |
| Video (3 minutes) | [Captioned rehearsal](output/diary-replay.mp4) · recorded bot text, simulated delivery, no audio |
| Live web app | [Open Foshol Khata](https://foshol-khata.vercel.app/) |
| Buildathon 2026 presentation | [Download the editable PowerPoint](output/Foshol-Khata-Buildathon-2026.pptx) · Slide 5 is reserved for the live demo recording. |
| Telegram diary bot | [`@FosholKhatabot`](https://t.me/FosholKhatabot) |
| Interactive demo | [Try a follow-up in English](https://foshol-khata.vercel.app/?lang=en#diary-example) · [বাংলা](https://foshol-khata.vercel.app/#diary-example) · Fictional data, no sign-in or writes |
| Problem statement | PS-04 · Climate-Resilient Farm Advisory ([all statements](https://www.buildathon.studio1hq.com/problem-statements)) |
| Product &amp; engineering docs | [`docs/README.md`](docs/README.md) · [`design.md`](design.md) · [`docs/implementation-phases.md`](docs/implementation-phases.md) |

---

## The problem

- **Generic, plot-blind advice:** Radio programs, leaflets, and many advisory apps ignore each farmer's specific plot history, sowing date, past fieldwork, and cyclone exposure.
- **No follow-through loop:** Existing tools answer a single question and stop, without tracking planned actions, verifying completion, or remembering outcomes across visits.
- **No durable field &amp; damage record:** After cyclones like Amphan and Yaas in West Bengal, smallholders lacked dated, plot-level records (a CAG audit of Amphan relief noted gaps in damage assessment and beneficiary tracking).
- **Language &amp; usability friction:** Most digital tools are text-heavy, English-first, and require repeated manual re-entry on shared low-end Android phones.

---

## What we built

Foshol Khata combines a bilingual web landing experience with a memory-backed Telegram diary so farmers can record plots once, log planned and completed fieldwork, and receive guidance anchored in their own plot history.

- **Bilingual Telegram Crop Diary ([`app/channels/telegram.py`](app/channels/telegram.py), [`app/orchestrator.py`](app/orchestrator.py)):**
  - Supports **Bengali (`বাংলা`)** and **English** with instant mid-session switching (`/language`) persisted across restarts.
  - Enforces explicit memory consent before saving any farmer data.
  - Guides plot setup (`Village`, `Plot`, `Crop`, `Sowing or planting date`) with mandatory read-back confirmation before writing to Geniffy.
  - Provides `/diary` to inspect saved plots and edit individual fields, `/plot` to add new plots, and two-step `/forget` to erase both Geniffy memory and local operational state.
- **Plot-Aware Field Guide &amp; Work Ledger ([`app/advice/guide.py`](app/advice/guide.py), [`app/memory.py`](app/memory.py)):**
  - Logs planned vs. completed fieldwork (`/work`, `/history`) per plot without overwriting original planned records.
  - Answers water-check questions (`/ask`) using the plot's sowing date, latest completed work, earliest open plan, and cited public sources (IRRI eastern India rice guide, West Bengal IWD potato guide, and India ERSS emergency referral), while escalating unsupported dosage or missing-data requests to the local agriculture office / KVK.
- **Geniffy Memory Boundary &amp; Operational Store ([`app/memory.py`](app/memory.py), [`app/db/store.py`](app/db/store.py)):**
  - Isolates all Geniffy SDK and REST calls inside [`app/memory.py`](app/memory.py), using deterministic `foshol-<sha256>` external IDs for idempotent confirmation retries.
  - Uses SQLite locally and PostgreSQL in production for pseudonymous identities, consent, preferences, pending deletions, subscriptions, encrypted delivery destinations and public market quotes.
- **Bilingual Next.js Landing Page &amp; Backend API ([`web/`](web/), [`app/main.py`](app/main.py)):**
  - Editorial Bengali/English landing page featuring custom `Noto Sans Bengali`, `Noto Serif Bengali`, and `Instrument Serif` typography, an animated mustard-field hero with reduced-motion fallback, an interactive sample diary, a West Bengal district stories map, and deep links to `@FosholKhatabot`.
  - FastAPI backend exposing `/healthz` and `DEMO_MODE` + `ADMIN_TOKEN` protected `/admin/...` routes ([`app/admin/inspector.py`](app/admin/inspector.py)).

---

## Try a sample diary

1. Open [@FosholKhatabot](https://t.me/FosholKhatabot), send `/start`, choose a language and review the storage consent.
2. Use `/plot` to add a fictional rice plot named **North** in **Gosaba**. Enter a planting date and check the summary before saving.
3. Turn on `/reminders` if you want a follow-up. Send `/work Check field bunds`, choose **Planned** and confirm the date.
4. Return to `/history` to report completion. Ask **আজ কী দেখব?** or **What should I check today?** to see the selected plot’s history and a source for the suggested observation.

| Task | Telegram commands |
| --- | --- |
| Get help or switch languages | `/help`, `/language` |
| Create, review or correct a plot | `/plot`, `/diary` |
| Record work, check plans or ask a question | `/work`, `/history`, `/ask` |
| Manage voice and follow-ups | `/voice`, `/text`, `/reminders` |
| Preview tomorrow’s rain or manage alerts | `/weather`, `/weather off` |
| Subscribe to official district notices or stop them | `/alerts`, `/alerts off` |
| Compare mandi prices and set a price target | `/market`, `/market off` |
| See one suggested next step for a plot | `/today` |
| Practise a simulated cyclone check-in | `/drill` |
| Cancel the current step or request diary deletion | `/cancel`, `/forget` |

**Scope.** The field guide covers water observations for rice and potatoes. Unsupported questions lead to a referral. The bot does not diagnose crop diseases or prescribe chemical doses. The Gosaba exercise uses fictional events and provides no live weather alerts. The captioned replay uses synthetic records, simulated delivery and compressed time.

## Today’s next step

Send `/today` and choose a rice or potato plot with a planting date. The bot checks the current season’s completed work, open plans through tomorrow and any forecast available from a saved weather pin. For example, a farmer with work planned tomorrow and rain in the forecast gets a prompt to review that plan this evening. Another farmer may see a sourced water observation. A worsening report takes priority and prompts a referral.

The first suggestion uses local rules. When several actions apply, **Review once with AI** lets Groq choose among them. Each request sends only a standard crop category, relative timings, task states, available precipitation figures and permitted action IDs. Plot names, locations, identifiers and diary notes stay out of the AI request. The bot displays its own bilingual wording, rejects unexpected responses and falls back to local rules on failure. It never saves a recommendation as completed work. Scheduled rain alerts link to `/today` and do not call Groq.

## West Bengal mandi prices

Open `/market` in a private Telegram chat. Select paddy, rice or potato, then choose a market and variety. The bot shows the reporting date, minimum, maximum and modal wholesale price in rupees per quintal. The change compares the previous available report for the same district, market, commodity, variety and grade. Only today’s and yesterday’s quotes appear as current in India. Actual sale prices can differ.

Enter a target in whole rupees using Bengali or English digits. Confirm **Enable price alerts** to replace your previous target. The bot stores one target, the selected market series and an encrypted chat ID. Between 8 am and 8 pm IST it sends at most one alert per report date when the modal price meets or exceeds your target. It reserves delivery before sending, so a timeout can result in a missed alert. Use `/market off` to remove the subscription.

Run `uv run alembic upgrade head` before restarting the Telegram worker. With `DATA_GOV_IN_API_KEY` configured, it requests [daily mandi reports from data.gov.in](https://data.gov.in/apis/9ef84268-d588-465a-a308-a864a43d0070) every 30 minutes. If the key is missing, the service fails or the response lacks recent supported quotes, the worker can read public [Roz Bhav district tables](https://rozbhav.in/mandi/west-bengal/). Roz Bhav republishes AGMARKNET reports. Its requests contain no API key or farmer details. Successful backup downloads are spaced six hours apart per worker. Each backup quote links to its district page.

Data availability depends on publication dates and the backup site's table format. The importer skips district averages and unrecognized tables. Existing government quotes take precedence for the same lot and date. Spelling or classification differences can create separate listings across sources. Comparison history builds as reports arrive. A failed refresh preserves previously loaded prices with their original dates.

To load a trusted UTF-8 CSV export manually, run `uv run python -m app.scheduler.markets path/to/prices.csv` against the same database. Required columns are `state,district,market,commodity,variety,grade,arrival_date,min_price,max_price,modal_price`. Use day/month/year dates and rupees per quintal. The importer skips unsupported crops, malformed prices and reports outside the past 30 days.

## Official West Bengal district notices

After `uv run alembic upgrade head`, restart the Telegram worker. Open `/alerts`, choose one district and confirm. A new selection replaces the previous district. The bot stores the district code, encrypted Telegram destination and a short delivery history. No location pin or weather subscription is needed. Use `/alerts off` or delete the diary to remove the subscription.

The worker checks the [NDMA Sachet West Bengal feed](https://sachet.ndma.gov.in/cap_public_website/rss/rss_west.xml) approximately every five minutes while subscribed. It uses [conditional requests](https://sachet.ndma.gov.in/docs/Integration_Guide_For_Agencies.pdf) for CAP bulletins and matches [West Bengal LGD district codes](https://shgsewb.gov.in/ssp_portal_doc/WBSSP%3DCode%20List%3DDistrict-Code-List.pdf). Public, active notices including cyclone warnings can arrive at any hour. The worker prefers the official Bengali or English text in the selected language and falls back to the other when available. It includes the source, issue time and expiry in IST. The separate `/drill` exercise remains simulated.

**Use [Sachet](https://sachet.ndma.gov.in/) and local authorities directly for emergency information.** This supplementary relay can miss warnings. It reads up to 30 listed bulletins, skips missing district codes or expiry times and suppresses superseded or cancelled notices found in the same feed. It cannot retract messages already delivered. A failed feed check waits for the next cycle. The bot reserves each send before contacting Telegram to prevent repeats after ambiguous timeouts.

## Plot rain alerts

Run `uv run alembic upgrade head` before restarting the local Telegram worker. The worker needs outbound access to [Open-Meteo](https://open-meteo.com/en/docs). The prototype uses its keyless API for non-commercial use. Check the [provider terms](https://open-meteo.com/en/terms) before commercial deployment.

1. In a private chat, send `/weather`, choose a plot and attach a **static** location pin near the plot in West Bengal. Use a public landmark for testing. Telegram receives the pin. The bot rounds it to 0.1° before querying Open-Meteo and sends no farmer details to the provider.
2. Choose **Forecast only** to leave settings unchanged, or **Enable rain alerts** to store the rounded coordinates, village and chat ID encrypted. Each plot has its own subscription. Use `/weather` to check the saved location, replace it or stop alerts. Use `/weather off` to remove all subscriptions.
3. From 4 pm to 8 pm IST the worker checks tomorrow’s area forecast once per plot, retrying failed lookups after 15 minutes. A peak hourly precipitation probability of at least 60% or forecast total of at least 10 mm triggers a text alert with relevant work from the diary. These are planning thresholds. A quiet day, a service outage or an offline worker can all mean no message. Follow official warnings separately.

## Uniqueness and who benefits

### Who benefits

- **West Bengal smallholder farmers (primary):** Stop repeating village, crop, and planting dates every session; get one clear, source-cited observation step per plot and keep a dated work history.
- **Extension workers &amp; FPO coordinators (planned v0.2 dashboard):** Gain consented village-level visibility into who has open follow-ups, who is at risk, and dated farmer-reported post-cyclone damage logs.
- **Relief &amp; advisory programs:** Receive structured, consent-scoped, farmer-confirmed timelines instead of fragmented post-event surveys.

### What makes Foshol Khata unique

| Capability | Typical advisory bots (e.g. outbound IVR / Q&amp;A) | Foshol Khata |
| --- | --- | --- |
| **Memory granularity** | Zone-level broadcasts or stateless Q&amp;A | Plot-level event memory (`Village`, `Plot`, `Crop`, `Sowing date`, `Work`) |
| **Write integrity** | Logs raw prompts or model guesses | **Confirm-then-save:** writes only farmer-confirmed facts; bot replies are never saved |
| **Planned vs. done** | Single-turn answers with no tracking | Tracks planned work separately and resolves open plans when reported complete |
| **User control** | Opaque server profiles | Visible `My Diary` listing, inline field correction, and restart-safe two-step `/forget` |
| **Identity privacy** | Phone numbers used as user keys | Pseudonymous `user_<uuid>` Geniffy spaces + HMAC-SHA256 hashed Telegram IDs |

---

## How Geniffy is used

During Phase 16, Codex connected to Geniffy over MCP and requested a project briefing for `foshol-khata`. The Telegram worker uses a separate server-side integration in [app/memory.py](app/memory.py).

| Step | What happens | Code |
| --- | --- | --- |
| **Save** | After read-back confirmation, `save_plot()` and `save_work()` call `remember()` → `client.memories.add(messages=..., said_at=..., external_id=..., labels=...)` with deterministic `foshol-<sha256>` external IDs so retries never create duplicate entries. | [`app/memory.py`](app/memory.py) |
| **Return** | On a new session or process restart, `OperationalStore` resolves the farmer via HMAC-SHA256 (`IDENTITY_HASH_SECRET`), restores language preference, and reloads saved plots/work with `list_plots()` and `list_work()` via `client.sources.list(...)`. | [`app/db/store.py`](app/db/store.py), [`app/memory.py`](app/memory.py) |
| **Retrieve** | `recall()` queries `POST /v1/briefing` with `turn=true` (falling back to `context_view()` if needed); `context_view()` calls `client.context_full()`, and `search()` calls `client.search()` for memory lookup and verification. | [`app/memory.py`](app/memory.py), [`app/orchestrator.py`](app/orchestrator.py) |
| **Continue** | `DiaryOrchestrator` and `guide.answer()` inject retrieved plot dates, completed work, and open plans into `/ask` replies, let `/history` close open plans without rewriting history, update plots on `/diary` edits, and call `forget()` (`client.forget_space()`) on `/forget`. | [`app/orchestrator.py`](app/orchestrator.py), [`app/advice/guide.py`](app/advice/guide.py) |

- **Spaces:** One isolated Geniffy space per farmer (`user_<farmer_uuid>`), never raw phone numbers or Telegram IDs.
- **Data:** Test/synthetic or explicitly consented data only; bot responses are never stored in memory; `/forget` records a pending deletion in the operational database and erases both the Geniffy space and local operational rows (retrying cleanly if interrupted).

---

## Impact

- **Zero repeated onboarding:** Farmers enter plot details once and return across restarts without re-stating village, crop, or sowing dates.
- **Idempotent reliability on unstable networks:** Deterministic `external_id` hashing prevents duplicate plot or work records when confirmations are retried.
- **Auditable, grounded guidance:** Every Phase 4 water check cites its exact public guideline URL and separates confirmed work from open plans, while refusing unsupported chemical/dosage advice.

---

## How it works

### System architecture

```mermaid
flowchart LR
  Farmer["Farmer / Visitor"] --> Web["Next.js 16 Landing Page (web/)"]
  Web -->|"Deep link (?start=website)"| TG["Telegram Bot (@FosholKhatabot)"]
  Farmer -->|"Bengali / English chat & buttons"| TG

  subgraph Backend["Python Backend (app/)"]
    TGAdapter["Channel Adapter (app/channels/telegram.py)"]
    API["FastAPI App & Inspector (app/main.py, app/admin/inspector.py)"]
    Orch["DiaryOrchestrator (app/orchestrator.py)"]
    Guide["Curated Field Guide (app/advice/guide.py)"]
    Store["OperationalStore (app/db/store.py)"]
    Mem["Geniffy Boundary (app/memory.py)"]
  end

  TG --> TGAdapter --> Orch
  Orch --> Guide
  Orch --> Store --> SQLite[("SQLite / PostgreSQL (consent, delivery, subscriptions)")]
  Orch --> Mem --> Geniffy[("Geniffy Cloud (user_<uuid> spaces)")]
  Web -.->|"/healthz"| API
```

### User flow (Telegram diary)

```mermaid
flowchart TD
  Start(["/start in @FosholKhatabot"]) --> Lang{"Choose Language (bn / en)"}
  Lang --> Consent{"Memory Consent (Yes / Not now)"}
  Consent -->|"Decline"| Wait["No Geniffy space or plot saved"]
  Consent -->|"Accept"| HasPlots{"Has saved plots?"}
  HasPlots -->|"No"| AddPlot["Plot Setup: Village -> Plot -> Crop -> Date"]
  AddPlot --> Review["Read-back Preview"]
  Review -->|"Confirm"| SavePlot["Save to Geniffy (user_<uuid>)"]
  Review -->|"Cancel / Edit"| AddPlot
  SavePlot --> Menu
  HasPlots -->|"Yes"| Menu["Main Menu"]

  Menu --> Diary["/diary: View or edit saved plot"]
  Menu --> Ask["/ask: Plot-aware water check & cited guide"]
  Menu --> Work["/work: Log Planned or Completed work"]
  Menu --> History["/history: Check logs & mark open plan Done"]
  Menu --> Forget["/forget: 2-step erase of Geniffy + operational data"]
```

---

## Project structure

```text
.
├── README.md                         # Project overview, architecture, setup, and verification
├── design.md                         # UI, typography, color tokens, and landing design spec
├── .env.example                      # Environment variable template (no secrets)
├── .gitignore                        # Excludes .env.local, .venv, SQLite DBs, and build caches
├── pyproject.toml                    # Python 3.11+ project metadata, dependencies, pytest & ruff config
├── uv.lock                           # Locked Python dependency tree
├── alembic.ini                       # Alembic migration configuration
├── app/
│   ├── main.py                       # FastAPI entry point (/healthz and /admin router)
│   ├── config.py                     # Typed Pydantic Settings with SecretStr credentials
│   ├── memory.py                     # Single boundary talking to Geniffy SDK & REST briefing API
│   ├── orchestrator.py               # Bilingual turn state machine shared across Telegram & tests
│   ├── admin/inspector.py            # Protected /admin/... demo & inspector routes
│   ├── advice/guide.py               # Curated Bengali/English rice & potato water-check guide
│   ├── channels/telegram.py          # aiogram 3 private-chat bot adapter & long polling runner
│   └── db/
│       ├── models.py                 # SQLAlchemy models (Farmer, Identity, Consent, DiaryDeletion)
│       ├── store.py                  # Transactional SQLite store with HMAC-SHA256 identity hashing
│       └── migrations/               # Alembic environment and versions (0001..0003)
├── docs/                             # Modular product, architecture, UX, GTM, and phase docs
│   ├── README.md                     # Documentation index
│   ├── implementation-phases.md      # Phased build order & verification log
│   ├── architecture.md               # System design, Geniffy patterns, data model, safety rules
│   ├── idea.md                       # Problem statement, research evidence, personas, requirements
│   ├── tech-stack.md                 # Stack choices, rationale, alternatives, cost plan
│   └── ...                           # conversation-ux, ui-screens, testing-and-eval, risks, GTM, appendices
├── kb/glossary_bn.yaml               # Bengali agricultural glossary for crop/symptom normalization
├── eval/                             # Evaluation set workspace
├── tests/                            # Pytest unit, store, orchestrator, guide, and live opt-in tests
└── web/                              # Next.js 16 + shadcn/ui landing page & inspector UI
    ├── .env.example                  # Frontend env template (NEXT_PUBLIC_API_URL, bot username)
    ├── components.json               # shadcn/ui configuration
    ├── package.json                  # Next.js 16, React 19, Tailwind CSS 4, Lucide icons
    ├── public/
    │   ├── brand.png                 # Project logo mark
    │   └── landing/                  # Mustard-field WebP/MP4 hero and West Bengal story photos
    └── src/app/
        ├── layout.tsx                # Local Bengali & Instrument Serif font setup + metadata
        ├── page.tsx                  # Bilingual landing page with Telegram deep links
        ├── field-motion.tsx          # Mustard-field motion controller with reduced-motion fallback
        ├── demo-scheduler.tsx        # Interactive sample diary & demo request section
        ├── farmer-stories.tsx        # Interactive West Bengal district stories map
        └── west-bengal.json          # Simplified West Bengal district boundary coordinates
```

---

## Tech stack

| Layer | Choice | Why it is used |
| --- | --- | --- |
| **Frontend framework** | Next.js 16 (App Router) + React 19 + TypeScript | Fast static/SSR landing page, localized font loading, and foundation for the upcoming Inspector &amp; v0.2 Worker Dashboard. |
| **Styling &amp; UI** | Tailwind CSS 4 + `shadcn/ui` + Lucide icons | Accessible 48 px touch targets, dark-mode/high-contrast primitives, and rapid component composition. |
| **Typography** | Local `Noto Sans Bengali`, `Noto Serif Bengali`, `Instrument Serif` | Crisp Bengali and English rendering with zero external font-CDN latency on low-bandwidth connections. |
| **Backend API &amp; Bot** | Python 3.11+ · FastAPI · Uvicorn · `aiogram` 3 | Single-language backend unifying the HTTP API, Telegram long-polling adapter, and Geniffy Python SDK. |
| **Memory layer** | Geniffy (`geniffy` SDK 0.3 + `/v1/briefing` REST) | Isolated per-farmer spaces (`user_<uuid>`), structured plot/work sources, semantic search, context synthesis, correction, and `forget_space`. |
| **Operational DB** | SQLite or PostgreSQL + SQLAlchemy 2 + Alembic | Zero-setup transactional persistence for hashed Telegram identities, scoped consents, language choice, and restart-safe deletion state. |
| **Validation &amp; Config** | Pydantic v2 + `pydantic-settings` (`SecretStr`) | Strict environment loading (`.env`, `.env.local`) that prevents accidental secret leakage in logs or tracebacks. |
| **Quality &amp; Tooling** | `uv` · `pytest` · `ruff` · ESLint | Reproducible dependency locking, fast unit/integration tests, and automated linting across Python and TypeScript. |

---

## Verification and testing

### Verification links &amp; artifacts

- **Phase 9:** [Evaluation results](eval_runs/2026-12-14.md) · [Demo and phone checklist](docs/demo-and-submission.md) · [Implementation phases](docs/implementation-phases.md)
- **Live Telegram bot:** [`https://t.me/FosholKhatabot`](https://t.me/FosholKhatabot)
- **Automated backend suite (`uv run pytest`):**
  - [`tests/test_app_and_memory.py`](tests/test_app_and_memory.py) — FastAPI `/healthz`, `DEMO_MODE`/`ADMIN_TOKEN` guards, and memory boundary contracts.
  - [`tests/test_operational_store.py`](tests/test_operational_store.py) — HMAC-SHA256 identity resolution, consent scoping, and pending deletion persistence.
  - [`tests/test_memory.py`](tests/test_memory.py) — Geniffy adapter idempotency, REST briefing fallback, and error isolation.
  - [`tests/test_orchestrator.py`](tests/test_orchestrator.py) — Bilingual Bengali/English onboarding, read-back confirmation, `/diary` edits, and two-step `/forget`.
  - [`tests/test_field.py`](tests/test_field.py) — Curated water-check matching, planned vs. completed work history, dosage refusal, and emergency referral.
- **Opt-in live integration tests (against real Geniffy using disposable synthetic spaces):**
  - [`tests/test_geniffy_live.py`](tests/test_geniffy_live.py) — Write, wait for learning, `recall()`, `context_view()`, cross-farmer isolation, `correct()`, and `forget()`.
  - [`tests/test_telegram_diary_live.py`](tests/test_telegram_diary_live.py) — Full Bengali diary onboarding, edit, work logging, water-check query, and erasure against live Geniffy.
- **Cited field guide references (Phase 4):**
  - Rice water check: [IRRI Rice Knowledge Bank — Eastern India Water Management](https://rkb-odisha.in/wp-content/uploads/2024/09/good-water-management-practices-english.pdf)
  - Potato waterlogging check: [West Bengal IWD ESMF (p. 184)](https://www.wbiwd.gov.in/uploads/Final_ESMF_WBMIFMP.pdf#page=197)
  - Emergency poisoning/illness referral: [India Emergency Response Support System (ERSS)](https://www.mha.gov.in/emergency-response-support-system-erss)

### Run verification checks locally

```powershell
# Backend unit & integration tests (mocked Geniffy)
uv run pytest

# Opt-in live Geniffy round-trip acceptance tests
$env:RUN_GENIFFY_LIVE = '1'
uv run pytest -q tests/test_geniffy_live.py tests/test_telegram_diary_live.py tests/test_demo_live.py
Remove-Item Env:RUN_GENIFFY_LIVE

# Backend linter
uv run ruff check app tests

# Frontend lint & production build
npm.cmd --prefix web run lint
npm.cmd --prefix web run build
```

---

## Deploy on Vercel

Follow the [production setup and verification guide](docs/vercel.md). Import the **repository root** so Vercel reads [vercel.json](vercel.json). This deploys the Next.js site, a FastAPI container and one Telegram daemon. Production uses hosted PostgreSQL for operational data and Geniffy for confirmed records. The local SQLite setup remains available.

## Run it locally

### 1. Backend API (port `8000`)

```powershell
git clone https://github.com/thisisouvik/foshol-khata.git
cd foshol-khata

if (!(Test-Path -LiteralPath '.env') -and !(Test-Path -LiteralPath '.env.local')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}

uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

### 2. Landing page (port `3000`)

Open a second PowerShell terminal at the repository root:

```powershell
if (!(Test-Path -LiteralPath 'web\.env.local')) {
    Copy-Item -LiteralPath 'web\.env.example' -Destination 'web\.env.local'
}

npm.cmd --prefix web ci
npm.cmd --prefix web run dev
```

### 3. Telegram diary worker

Keep `GENIFFY_API_KEY`, `IDENTITY_HASH_SECRET`, and `TELEGRAM_BOT_TOKEN` in your root `.env` or `.env.local` (never committed). Then verify and start polling:

```powershell
uv run python -m app.channels.telegram --check
uv run alembic upgrade head
uv run python -m app.channels.telegram
```

Put the verified bot username (without `@`) in `web/.env.local` as `NEXT_PUBLIC_TELEGRAM_BOT_USERNAME` and restart `web` to activate the deep link on the landing page.

### Environment configuration

| Setting | Purpose / Phase | Where to obtain |
| --- | --- | --- |
| `GENIFFY_API_KEY` | Phase 2+ memory storage | Create an API key in the [Geniffy app](https://geniffy.com/app) ([docs](https://docs.geniffy.com/keys-and-spaces)). |
| `IDENTITY_HASH_SECRET` | Phase 2+ HMAC hashing of Telegram IDs | Generate locally: `uv run python -c "import secrets; print(secrets.token_hex(32))"`. |
| `TELEGRAM_BOT_TOKEN` | Phase 3+ Telegram bot polling | Create a bot via [@BotFather](https://t.me/BotFather) (`/newbot`) ([tutorial](https://core.telegram.org/bots/tutorial#obtain-your-bot-token)). |
| `GEMINI_API_KEY` | Optional future LLM routing | [Google AI Studio](https://aistudio.google.com/apikey). |
| `GROQ_API_KEY` | Required for Bengali voice recognition | [Groq Console](https://console.groq.com/keys). |
| `GROQ_ADVICE_MODEL` | Optional model override | Defaults to `openai/gpt-oss-20b`. Requires strict JSON schema support and low reasoning effort. |
| `DATA_GOV_IN_API_KEY` | Automatic mandi price refresh | [India Open Government Data](https://www.data.gov.in/). Keep this server-side. |
| `OPENROUTER_API_KEY` | Optional future model fallback | [OpenRouter API Keys](https://openrouter.ai/settings/keys). |
| `ADMIN_TOKEN` &amp; `DEMO_MODE` | Phase 8 protected demo &amp; inspector endpoints | Generate a random hex secret; admin routes stay disabled unless `DEMO_MODE=true`. |

Default local values for `DATABASE_URL`, `ASR_BACKEND`, `TTS_BACKEND`, `LOG_LEVEL`, and `NEXT_PUBLIC_API_URL` are provided in [`.env.example`](.env.example).

### Phase 8 diary inspector

The local preview uses a separate `inspector.db` and two fictional Geniffy spaces.
It requires the configured Geniffy key and stable identity secret. It seeds rice
and potato plots and dated field work, then runs the diary and water question
through the orchestrator. No Telegram worker runs in this preview.

Run in separate terminals from the project root after installing dependencies.

```powershell
# Terminal 1
uv run python -m app.admin.preview

# Terminal 2, once the API is listening
npm --prefix web run build
node --env-file=.env.inspector web/node_modules/next/dist/bin/next start web -H 127.0.0.1 -p 3080
```

Open [the inspector](http://127.0.0.1:3080/inspector) using this exact origin.
Use only `INSPECTOR_PASSWORD` from the generated, git-ignored `.env.inspector`.
Keep the distinct `ADMIN_TOKEN` on the server. Sessions last one hour.
Select each diary, search for its plot name, read the briefing and expand a trace.
The latest 50 turns show conversation and provider timing, source references
and safety flags. Timing excludes Telegram transport and speech processing.
Search and briefing depend on indexing. The timeline uses confirmed sources.

Run `node --env-file=.env.inspector web/scripts/check-inspector.mjs` while both
seeded diaries exist. Reset permanently removes the selected diary. To clean
up, reset both before stopping the preview. Restarting it seeds missing diaries
again. Keep the database until cleanup so the provider spaces remain reachable.

#### Disposable Telegram test

Delivery controls are disabled for the seeded diaries. To use a disposable
Telegram chat, run the standard API and single worker with the same database,
identity secret, `DEMO_MODE=true` and `DEMO_FARMER_IDS` JSON array of explicitly
disposable internal farmer UUIDs. Resolve a known test chat locally with
`OperationalStore.from_settings(get_settings()).find_farmer("telegram", test_chat_id)`.
Apply `uv run alembic upgrade head` first. Configure the web server with
`DEMO_MODE=true`, matching `ADMIN_TOKEN`, separate random `INSPECTOR_PASSWORD`
(at least 16 characters), exact `INSPECTOR_ORIGIN` and private `INSPECTOR_API_URL`.
Use loopback or HTTPS. Never use a public environment prefix for secrets.

Grant reminders and save work to bring the earliest pending follow-up forward.
For a **SIMULATED** alert, save a Gosaba plot and join the hosted drill with
`/drill`. Both controls queue only the selected chat and respect quiet hours.
The ordinary worker rechecks consent and eligibility before delivery. Verify
that the second test diary is unchanged. Use the bot for farmer-confirmed
corrections. Reset deletes both regular and practice data for the selected ID.
If deletion fails, retry reset. Disable demo mode after the exercise.

### Phase 7 simulated cyclone drill

**SIMULATED** appears on every exercise message and damage entry. This feature
does not monitor weather. Use fictional records and stay home for the exercise.

1. Use `/plot` to save a sample rice or potato plot in **Gosaba** or **গোসাবা**.
   The exercise matches the saved village exactly, ignoring case, whitespace and final punctuation.
2. Send `/drill` in a private chat, then choose **Start private drill** or **এখন মহড়া শুরু করুন**.
   Only your chat receives the practice message. The date and time are in IST.
3. Use **Simulate 48 hours later** to advance this exercise immediately, or wait
   for the single automatic check after 48 hours. Quiet hours postpone delivery
   until 8 am. The skip cancels the automatic check. Reopen with `/drill` to
   continue or stop.
4. Choose a plot, select no, some or severe damage, review the exercise date
   and confirm. Use **Change** before saving. Open `/diary` to see the three
   most recent simulated results per plot. A report uses the event date,
   even when the check takes place two days later.

Hosted tests require `DEMO_MODE=true` in both the worker and API, a private
`ADMIN_TOKEN` and the same SQLite database and identity secret. Apply
`uv run alembic upgrade head` before starting either service. Each test chat
chooses **Join hosted drill** in `/drill` to opt in for one event within 24 hours.
Use the protected endpoint with a unique exercise ID. Repeat that ID to test
deduplication. In PowerShell with the admin token already in the process environment,
run the following against the local demo API.

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/admin/demo/alert?region=Gosaba&event_id=practice-01' -Headers @{ 'X-Admin-Token' = $env:ADMIN_TOKEN }
```

The API only queues the simulation. The single Telegram worker verifies plot
eligibility again at send time. Delivery is reserved before calling Telegram.
An ambiguous network failure can consume a delivery attempt. Ordinary work
reminder consent never enrolls someone in a hosted exercise.

The messages cite [NDMA cyclone guidance](https://sachet.ndma.gov.in/DosDont)
and the crop references in Phase 4. Practice reports use a separate Geniffy
space and stay out of regular crop advice. Confirming `/forget` erases both
spaces. Run `uv run pytest -q tests/test_drills.py` for a synthetic rehearsal.

### Phase 6 follow-ups

1. In a private Telegram chat, use `/reminders` and choose **Turn on** or **চালু করুন**. This consent is independent of diary storage and Bengali voice.
2. Use `/work`, choose a plot, enter a task and confirm its date and status. Check the next contact date shown after saving. Earlier entries are unaffected.
3. At the check-in, choose **Report back**. For a plan, first confirm whether you did it. If completed, choose **Better**, **No change** or **Worse** and confirm the report. **Not yet** leaves the plan open. Use `/history` and `/ask` to check recall.
4. Choose **Save and ask again** for one extra check-in after **Not yet** (two days) or **No change** (seven days). Both answers appear in `/history`. A worsening report or two unchanged reports prompt a referral to the local agriculture office or KVK.
5. Use `/reminders` to turn off future contacts and remove queued jobs. Confirming `/forget` cancels them even if remote diary deletion needs a retry.

Check-ins start at 9 am IST the day after the work or the day after logging it, whichever is later. The worker stays quiet between 8 pm and 8 am. An unanswered check-in gets one reminder at least 24 hours later. After another 24 hours it expires as unknown. Keep the worker running for delivery.

Run `uv run pytest -q tests/test_followups.py` to try the flow with a simulated clock and Telegram transport. No live messages are sent.

### Delivery and project policies

- [CI, Docker images and production deployment](docs/delivery.md)
- [Security and private reporting](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)
- [MIT license](LICENSE) for original project code and documentation. Third-party dependencies, model files, datasets, photos, fonts and maps retain their own terms. Review their notices before distribution.

### Phase 5 Bengali voice

Set `ASR_BACKEND=groq`, `TTS_BACKEND=piper` and `GROQ_API_KEY` in the root
environment. Before starting the Telegram worker, install the local voice once.

```powershell
uv sync --locked
uv run python -m app.speech.install
```

1. Choose **বাংলা** at `/start`, accept diary storage and tap **বাংলায় কথা বলুন**
   or send `/voice`. Approve sending audio to Groq for this session.
2. Start `/plot` if needed. Send separate Telegram voice notes for the village,
   plot, crop and date. Try **গোসাবা**, **উত্তরের জমি**, **আমন ধান** and **আজকে**.
   Each note has a 30 second and 1 MB limit.
3. Check each read-back. Tap **আবার বলব** to retry or type a correction.
   Tap **হ্যাঁ, ব্যবহার করুন** to use the phrase, then confirm the finished record separately.
4. Ask **আজ কী দেখব?** by voice and verify the plot and linked source.
   Use `/text` to disable voice. English continues to use text and buttons.

The worker processes Ogg Opus and mono WAV in memory. Groq receives the
trimmed audio for transcription. Telegram and Groq have their own data policies.
Piper synthesizes replies locally. Only fixed prompts can be cached. Long
records and source links remain available as text. Opt-in expires after 30
minutes of inactivity, on restart or when reopening language selection.

Run `uv run pytest -q` offline. For the opt-in round trip set
`$env:RUN_SPEECH_LIVE='1'` and run `uv run pytest -q -s tests/test_speech.py`.
This sends five synthetic fixtures to Groq and simulates diary storage.

The approved website clip and the plot, crop, day and question fixtures use
[Piper Bengali Google medium, speaker 15](https://huggingface.co/rhasspy/piper-voices/blob/787e2bde51f316fdd6727dbe37b765f37c766413/bn/bn_BD/google/medium/MODEL_CARD).
The installer retains the model card with the OpenSLR 37 and CMU notices.
The synthetic village clip uses Gemini Kore. No farmer recordings are included.

### Phase 4 phone verification flow

1. Send `/work Check drainage`, select a plot, choose **Planned** and **Today**, then confirm (and test cancelling a second entry at review).
2. Send `/ask` and tap **What should I check today?** (or type **আজ কী দেখব?**) across two plots; verify the sowing date, latest completed work, earliest open plan, source URL, and dosage-question referral.
3. Send `/history`, inspect the first plot (open plan remains open), report completion with an actual date, confirm, and reopen `/history`.
4. Switch with `/language` and verify saved plot entries remain intact.

---

## Team

| Name | Role | GitHub |
| --- | --- | --- |
| Souvik Mandal | Full-stack, Geniffy memory, Telegram diary &amp; web UI | [@thisisouvik](https://github.com/thisisouvik) |

---

## Submission checklist

- [x] Core codebase implements Save, Return, Retrieve, and Continue with Geniffy ([`app/memory.py`](app/memory.py), [`app/orchestrator.py`](app/orchestrator.py))
- [x] Isolated per-farmer spaces (`user_<uuid>`) and two-step `/forget` erasure supported
- [x] `.env.example` and `web/.env.example` included; no secrets or `.env.local` files committed
- [ ] Record and link the live three-minute phone demo separately from the silent rehearsal
- [x] Live app and editable deck linked above
- [ ] Attach a redacted screenshot or clip of the coding agent using Geniffy MCP
- [ ] Buildathon developer feedback form submitted

---

<p align="center">
  Built at <a href="https://www.buildathon.studio1hq.com">Buildathon 2026</a> by Studio1 · Memory by <a href="https://geniffy.com">Geniffy</a>
</p>
