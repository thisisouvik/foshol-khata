<p align="center">
  <img src="web/public/brand.png" alt="Foshol Khata logo" width="78" height="78" />
</p>

<h1 align="center">ফসল খাতা · Foshol Khata</h1>

<p align="center">
  <strong>A Bengali voice diary that remembers the field and asks what happened next.</strong><br />
  Buildathon 2026 · PS-04 · Climate-Resilient Farm Advisory · West Bengal, India
</p>

<p align="center">
  <a href="https://foshol-khata.vercel.app/?lang=en#diary-example">Try the sample</a> ·
  <a href="https://t.me/FosholKhatabot">Open Telegram</a> ·
  <a href="#how-geniffy-is-used">Geniffy integration</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#verification-and-testing">Test evidence</a> ·
  <a href="#run-it-locally">Run locally</a>
</p>

**A farmer in Gosaba notices brown spots on rice leaves. Ten days after an expert advised a treatment, who remembers which plot it was and asks whether the spots improved?** Foshol Khata links the farmer’s original report, the action they took and the outcome in one private Telegram diary. The next reply gives one action and a time.

![Illustrative follow-up on the North rice plot in Gosaba. The farmer records a treatment, reports improvement ten days later and gets a check for the following day.](docs/assets/paddy-follow-up.svg)

## Demo

**[Watch the Foshol Khata demo on YouTube](https://youtu.be/s_KgAgkxS08)** · Bengali narration with English captions

See a farmer record a voice note in Telegram, then follow a simulated ten-day check-in from the first report of leaf spots to the farmer’s update and next step.

| If you have… | Try this | What to look for |
| --- | --- | --- |
| 30 seconds | Open the interactive example in [English](https://foshol-khata.vercel.app/?lang=en#diary-example) or [বাংলা](https://foshol-khata.vercel.app/#diary-example). Choose **No change**, then **Worse**. | The next action changes with the answer. The website uses a fictional work check-in and saves nothing. |
| 2 minutes | Follow [the sample diary](#try-a-sample-diary) with a disposable chat. | The bot asks before saving. Reopen `/history` to see the saved symptom and treatment. Use `/today` for the review date. |
| A local checkout | Run [the ten-day test](#verification-and-testing) or inspect [the live-provider test](tests/test_treatment_live.py). | A simulated clock advances ten days. The test checks retrieval, outcome confirmation and cleanup without messaging a real farmer. |

**Where to try it** · [Website](https://foshol-khata.vercel.app/) · [@FosholKhatabot](https://t.me/FosholKhatabot) · [Editable Buildathon deck](output/Foshol-Khata-Buildathon-2026.pptx)

**Release status.** This repository includes Phases 1–20. Check `/help` for `/treatment` and `/lowdata` on the worker you use. The website and Telegram worker run separately. Use fictional data only.

### Website and Telegram screenshots

<p align="center">
  <img src="docs/assets/website-bengali.png" alt="Foshol Khata homepage with a mustard field, an English language switch and a Telegram button" width="820" /><br />
  <em>Farmers can open the diary in Telegram from the Bengali homepage or switch the website to English.</em>
</p>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/assets/telegram-welcome.jpeg" alt="Telegram welcome screen listing diary features, the help command and the Start Bot button" width="275" /><br />
      <em>The welcome screen explains what the bot can do. Tap Start Bot to choose a language.</em>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/telegram-voice.jpeg" alt="Bengali voice notes with a transcript and buttons to confirm or record again" width="275" /><br />
      <em>Farmers can check what the bot heard in Bengali and confirm it or speak again.</em>
    </td>
  </tr>
</table>

## The problem

A general crop bulletin cannot tell a farmer which field was sprayed, when it was done, or whether that particular field recovered. After a storm, the same farmer may also need a dated account of damage on each plot. A long form is awkward to complete while working in the field.

Foshol Khata lets a farmer speak in Bengali, check the transcript and record the facts once. The diary keeps earlier seasons readable. The bot checks the current plot and crop before using old work in a reminder.

## What we built

| PS-04 requirement | Farmer experience | Implementation and evidence |
| --- | --- | --- |
| Bengali with minimal reading | Bengali voice notes, spoken replies and buttons. English text and buttons are available through `/language`. | [Telegram adapter](app/channels/telegram.py) · [Speech tests](tests/test_speech.py) |
| Low bandwidth | `/lowdata` keeps voice input, sends text first and offers playback on request. | [Low data guide](docs/phase-20-low-data.md) · [Field tests](tests/test_field.py) |
| Private memory with consent | Review a plot before saving. Correct a crop, inspect history or erase a test diary. | [Geniffy adapter](app/memory.py) · [Consent and deletion tests](tests/test_orchestrator.py) |
| Advice that remembers the field | A rice or potato check uses planting date, current work and optional rain information. Earlier seasons stay archived. | [Daily decision logic](app/advice/today.py) · [Season tests](tests/test_followups.py) |
| A timed next step | A farmer reports a symptom and a treatment. The bot asks about the result on the chosen date and records the confirmed answer. | [Ten-day walkthrough](docs/phase-17-treatment.md) · [Scheduler](app/scheduler/followups.py) |
| Climate resilience | `/alerts` relays official district notices. `/weather` checks plot-area rain. `/drill` rehearses a cyclone and a 48-hour damage check. | [Notice tests](tests/test_warnings.py) · [Simulated damage tests](tests/test_drills.py) |
| Market information | `/market` compares dated mandi prices in West Bengal and can alert the farmer when a target is reached. | [Market adapter](app/scheduler/markets.py) · [Price tests](tests/test_markets.py) |

**Scope of the prototype.** The bot records what the farmer says they did on expert advice. It does not diagnose leaf spots, select pesticides or prescribe doses. The cyclone damage exercise is simulated. Official notices and public market data depend on upstream availability. A shared village dashboard for extension workers is outside the current prototype. The [inspector](#phase-8-diary-inspector) is restricted to disposable demo diaries.

## Try a sample diary

Use one fictional plot and one pending check-in. For the full exercise, use a test worker running this checkout. A new diary starts plot setup immediately after consent.

1. **Save the plot.** Send `/start` → **বাংলা** → **হ্যাঁ, রাজি**. Enter `গোসাবা` (Gosaba), `উত্তর` (North), `ধান` (rice) and a past planting date, one message at a time. Confirm with **হ্যাঁ, খাতায় রাখুন**.
2. **Choose permissions.** Send `/reminders` → **চালু করুন**. For Bengali voice, use `/voice` → **হ্যাঁ, ভয়েস চালু করুন**. Each permission is independent.
3. **Report a symptom.** Say **আমার ধানের পাতায় দাগ হয়েছে। কী স্প্রে করব?** (“My rice leaves have spots. What should I spray?”). Confirm the transcript only if accurate. Read the referral and tap **লক্ষণ লিখুন**. Enter `পাতায় বাদামি দাগ` (brown leaf spots). For a text-only route, send `/treatment পাতায় বাদামি দাগ`. Choose the observation date.
4. **Confirm the action.** For the fictional case select **হ্যাঁ, ব্যবস্থা লিখব**, enter `কৃষি বিশেষজ্ঞের পরামর্শে স্প্রে করেছি` (“I sprayed on an agricultural expert’s advice”), choose the application date, then **১০ দিন**. Verify the date and **09:00 IST** before pressing **হ্যাঁ, রাখুন**. A symptom alone can be saved and updated later in `/history`.
5. **Return.** Reopen `/history` and `/today`. The review date is counted from treatment. For a same-day demonstration, a test operator can [bring the check-in forward](#disposable-telegram-test). Keep **SIMULATED** visible. This changes delivery time and leaves the diary dates intact.
6. **Record the outcome.** Tap **খবর দিন**, choose a result and confirm. Reopen `/history` to verify the outcome is attached to the original entry.

| Treatment outcome | Next step in Bengali | Meaning |
| --- | --- | --- |
| উন্নতি হয়েছে · Better | আগামীকাল একই গাছের পাতা আবার দেখুন। | Check the same plants again tomorrow. |
| একই আছে · No change | আজই এই নথি স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রে দেখান। | Show the record to the local agriculture office or Krishi Vigyan Kendra today. |
| অবস্থা খারাপ · Worse | আজই এই নথি স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রে দেখান। | Seek the same local support today. |

### Telegram commands

| Task | Telegram commands |
| --- | --- |
| Get help or switch languages | `/help`, `/language` |
| Create, review or correct a plot | `/plot`, `/diary` |
| Record work, check plans or ask a question | `/work`, `/history`, `/ask` |
| Report symptoms and record an expert-directed treatment | `/treatment` |
| Manage voice and follow-ups | `/voice`, `/text`, `/reminders` |
| Get shorter replies and audio on request | `/lowdata`, `/lowdata off` |
| Preview tomorrow’s rain or manage alerts | `/weather`, `/weather off` |
| Subscribe to official district notices or stop them | `/alerts`, `/alerts off` |
| Compare mandi prices and set a price target | `/market`, `/market off` |
| See one suggested next step for a plot | `/today` |
| Practise a simulated cyclone check-in | `/drill` |
| Cancel the current step or request diary deletion | `/cancel`, `/forget` |

**Scope.** The field guide covers water observations for rice and potatoes. Unsupported questions lead to a referral. The Gosaba drill uses fictional events.

## Using Telegram on a slow connection

Send `/lowdata` after choosing your language. Routine `/today` replies show a shorter recommendation. Tap **বিস্তারিত দেখুন** or **Show details** for the full record, sources and any optional AI review. When Bengali voice is enabled, you can still send voice notes. Tap **🔊 শুনুন** to hear a short transcript or the suggested action. The bot sends text by default.

Tap **Show details** or **বিস্তারিত দেখুন** to view the same recommendation with its full context, links and any AI review option. Use `/lowdata off` to restore normal replies. Use `/text` to stop Bengali voice input. Low data mode lasts for the current session and requires a connection to Telegram. See the [low data test guide](docs/phase-20-low-data.md).

## Today’s next step

Send `/today` and choose a rice or potato plot with a planting date. The bot checks the current season’s completed work, open plans through tomorrow and any forecast available from a saved weather pin. For example, a farmer with work planned tomorrow and rain in the forecast gets a prompt to review that plan this evening. Another farmer may see a sourced water observation. A worsening report takes priority and prompts a referral.

The first suggestion uses local rules. When several actions apply, **Review once with AI** lets Groq choose among them. Each request sends only a standard crop category, relative timings, task states, available precipitation figures and permitted action IDs. Plot names, locations, identifiers and diary notes stay out of the AI request. The bot displays its own bilingual wording, rejects unexpected responses and falls back to local rules on failure. It never saves a recommendation as completed work. Scheduled rain alerts give a timed action without a Groq call.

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

## How Geniffy is used

A **farmer** is a pseudonymous internal identity. A **plot** has a stable ID, village, local name, crop, planting date and season. A **work entry** can be a plan, completed work or a symptom with a farmer-reported treatment. A follow-up refers to that entry’s event ID. A change in crop or planting date creates a new season for the same plot.

| Operation | What happens in this repository | Inspect |
| --- | --- | --- |
| Identify and consent | The operational store maps a channel identity to a farmer UUID using a keyed hash. The bot asks before storing diary facts. Voice and reminders have separate controls. | [Identity and consent](app/db/store.py) |
| Brief the session | On the first eligible consented turn, `_brief()` calls `recall()` for that farmer. The client requests `POST /v1/briefing` and uses context retrieval if the briefing feature is unavailable. A unique plot match can display the current confirmed name and crop. | [Session handler](app/orchestrator.py) · [Briefing tests](tests/test_memory.py) |
| Save | `save_plot()` and `save_work()` write confirmed records to `user_<farmer_uuid>`. A stable external ID for each plot or event lets a retried save target the same source. | [Memory adapter](app/memory.py) |
| Return and retrieve | `list_plots()` and `list_work()` read structured sources. The bot checks the selected plot and season before using a task or observation. A missing briefing leaves the structured diary available. | [Season walkthrough](docs/phase-18-memory.md) |
| Continue | At delivery, `FollowUps.retrieve()` reloads the case and checks eligibility. The confirmed result updates the same event. A later `/today` can use that result. | [Worker](app/channels/telegram.py) · [Follow-ups](app/scheduler/followups.py) |
| Correct | A confirmed edit updates the plot source. `correct_plot()` uses `correct()` only for learned facts matched to that plot and source. If the learned update cannot be verified, the bot reports it. Renaming a plot preserves the current season. | [Correction test](tests/test_geniffy_live.py) |
| Forget | Two confirmations begin deletion. A pending state blocks normal diary use while the regular space, separate practice space if used, and local farmer data are erased. A failed deletion can be retried. | [Deletion flow](tests/test_orchestrator.py) · [Drill isolation](tests/test_drills.py) |

The app uses **server-side Geniffy calls** for the farmer diary. During Phase 16, Codex requested a project briefing for `foshol-khata` over Geniffy MCP. That development connection is separate from farmer memory. The protected inspector exposes a timeline of confirmed sources, a briefing, search and turn traces. Learned summaries can lag behind source updates. For the demo, compare the **Timeline** with `/history` and use **Turn trace** to see the retrieval stages.

## How it works

### System architecture

```mermaid
flowchart TB
  Site["Next.js website · bilingual sample"] -->|Open private chat| Chat["Telegram"]
  Chat -->|Text, buttons or voice| Bot["Python worker · aiogram"]
  Bot -->|Consented Bengali audio| ASR["Groq speech recognition"]
  ASR -->|Transcript for review| Bot
  Bot --> Diary["DiaryOrchestrator"]
  Diary -->|Confirmed facts and retrieval| GK[("Geniffy · farmer space")]
  Diary -->|Consent and scheduled work| DB[("SQLite locally or PostgreSQL hosted")]
  Diary --> Rules["Field guide and daily rules"]
  Rules -.->|Optional one-time ranking| AI["Groq · permitted action IDs"]
  Jobs["Scheduler · follow-ups and alerts"] --> DB
  Jobs -->|Recheck plot and season| GK
  Feeds["Open-Meteo · Sachet · mandi feeds"] --> Jobs
  Jobs -->|Eligible messages| Bot
  Diary -->|Timed next step| Bot
  Bot -->|Text or local Piper voice| Chat
  View["Protected FastAPI inspector"] -.->|Demo diaries only| GK
  View -.->|Traces and demo controls| DB
```

**Where AI contributes.** Groq transcribes opted-in Bengali speech. Geniffy retrieves prior context. When several approved actions fit, a farmer can request one ranking call. The model receives limited features and must return an allowed action ID. The worker supplies the actual Bengali or English wording. Local rules handle the initial recommendation, urgent referrals and ranking failures. Piper synthesizes Bengali audio locally.

**Where climate information enters.** A plot’s rounded location supplies an optional area forecast. The scheduler can use a farmer’s planned work to make a rain message relevant. A district subscription separately relays official bulletins. Practice damage reports live in a separate Geniffy space and stay labelled **SIMULATED**.

### What changes the recommendation

| Same rice plot, different history | Expected behavior |
| --- | --- |
| No prior work, known planting date | Offer a cited observation for today. |
| Work planned tomorrow, rain threshold met | Ask the farmer to review tomorrow’s plan this evening. |
| A treatment review is due today | Recall the recorded symptoms and prompt a comparison on the same plants. |
| Worsening reported | Prioritize local agricultural support over a routine water check. |
| Crop changed from rice to potato | Keep earlier entries visible as archived. Exclude them from current recommendations and suppress outdated check-ins. |

### Code map for reviewers and AI tools

Start with [`DiaryOrchestrator.handle`](app/orchestrator.py). Follow the command to the function below, then read its paired test. The public website is a preview. The long-running Telegram worker owns the farmer conversation and delivery.

| Question | Implementation | Reproducible evidence |
| --- | --- | --- |
| What happens after a voice note? | [`diary_router` and `send_reply`](app/channels/telegram.py) → [audio processing](app/speech/audio.py) → [Bengali normalization](app/speech/bengali.py) | [Voice and low data transport](tests/test_speech.py) |
| What exactly gets saved? | [`Plot`, `Work` and `Observation`](app/memory.py) → [`_treatment` and `_check`](app/orchestrator.py) | [Treatment tests](tests/test_followups.py) |
| Why did this plot get this action? | [`recommend` and `rank`](app/advice/today.py) · [`answer` and `outcome_step`](app/advice/guide.py) | [Selection and privacy](tests/test_field.py) · [Bengali examples](tests/test_golden.py) |
| What survives a restart? | [Operational models](app/db/models.py) · [Migrations](app/db/migrations/) · [Geniffy sources](app/memory.py) | [Store tests](tests/test_operational_store.py) · [Disposable diary](tests/test_telegram_diary_live.py) |
| Who gets which alert? | [Follow-ups](app/scheduler/followups.py) · [Rain](app/scheduler/weather.py) · [Districts](app/scheduler/warnings.py) · [Prices](app/scheduler/markets.py) · [Drills](app/scheduler/drills.py) | [Follow-up delivery](tests/test_followups.py) · [Warnings](tests/test_warnings.py) · [Markets](tests/test_markets.py) · [Drills](tests/test_drills.py) |
| How is the demo isolated? | [Admin checks and controls](app/admin/inspector.py) · [Server-side proxy](web/src/app/inspector/api/route.ts) | [Inspector tests](tests/test_inspector.py) · [Rate limits](tests/test_security.py) |
| Where does the public journey begin? | [Landing page](web/src/app/page.tsx) · [Brand and motion design](design.md) · [Hosting configuration](vercel.json) | [Hosting guide](docs/vercel.md) |

### Tech stack

| Layer | Tools |
| --- | --- |
| Bilingual web experience | Next.js, React, TypeScript, Tailwind CSS, local Bengali fonts |
| Conversation and API | Python 3.11+, aiogram, FastAPI, Pydantic Settings |
| Memory and operations | Geniffy SDK and REST, SQLAlchemy, Alembic, SQLite or PostgreSQL |
| Speech and selection | Groq Whisper, local Piper, FFmpeg, optional constrained Groq ranking |
| Verification | pytest, Ruff, ESLint and GitHub Actions |

## Verification and testing

**Phase 20 local snapshot.** The offline suite passed 228 tests. Eight additional provider and speech checks passed across runs. One Geniffy correction check exceeded the 60-second indexing window on its first run and passed on an isolated retry. The isolated PostgreSQL check and 30-turn speech benchmark were skipped. Telegram delivery was mocked. These are engineering checks with synthetic records. Farmer outcomes, adoption and field impact remain unmeasured.

| What to verify | PowerShell command from the repository root after setup |
| --- | --- |
| Day 10 outcome branches and restart | `uv run pytest -q tests/test_followups.py -k treatment_day_ten` |
| Correction, briefing and season boundaries | `uv run pytest -q tests/test_followups.py -k "season or briefing"` |
| Data-saving mode, playback and isolation | `uv run pytest -q -k low_data` |
| Bengali utterances and grounded answers | `uv run pytest -q tests/test_golden.py` |

The [earlier evaluation](eval_runs/2026-12-14.md) and [silent video](output/diary-replay.mp4) document a previous milestone. See [the phase log](docs/implementation-phases.md) and [security policy](SECURITY.md) for the wider review.

**Field guide references** · [IRRI rice water management](https://rkb-odisha.in/wp-content/uploads/2024/09/good-water-management-practices-english.pdf) · [West Bengal IWD potato guidance, p. 184](https://www.wbiwd.gov.in/uploads/Final_ESMF_WBMIFMP.pdf#page=197) · [India ERSS](https://www.mha.gov.in/emergency-response-support-system-erss)

### Run verification checks locally

```powershell
# Backend unit & integration tests (mocked Geniffy)
uv run pytest

# Opt-in live Geniffy round-trip acceptance tests
$env:RUN_GENIFFY_LIVE = '1'
uv run pytest -q tests/test_geniffy_live.py tests/test_telegram_diary_live.py tests/test_treatment_live.py tests/test_demo_live.py
Remove-Item Env:RUN_GENIFFY_LIVE

# Backend linter
uv run ruff check app tests
uv run ruff format --check app tests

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
| `GROQ_API_KEY` | Bengali speech recognition and optional action ranking | [Groq Console](https://console.groq.com/keys). |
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
npm.cmd --prefix web run build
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

Ordinary work check-ins start at 9 am IST the day after the work or the day after logging it, whichever is later. For treatment reviews the farmer selects an available interval of 3, 7, 10 or 14 days after the application. The worker stays quiet between 8 pm and 8 am. An unanswered check-in gets one reminder at least 24 hours later. After another 24 hours it expires as unknown. Keep the worker running for delivery.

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

<p align="center">
  <img src="https://www.buildathon.studio1hq.com/brand-kit/readme-banner.jpg" alt="Buildathon 2026 by Studio1" width="100%" />
</p>

---

<p align="center">
  Built at <a href="https://www.buildathon.studio1hq.com">Buildathon 2026</a> by Studio1 · Memory by <a href="https://geniffy.com">Geniffy</a>
</p>
