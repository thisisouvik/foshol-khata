<p align="center">
  <img src="web/public/brand.png" alt="Foshol Khata logo" width="88" />
</p>

<h1 align="center">ফসল খাতা · Foshol Khata</h1>

<p align="center">
  A Bengali and English crop diary with Bengali voice input for smallholder farmers in West Bengal
</p>

<p align="center">
  <strong>B.Tech Project · JIS College of Engineering, Kalyani</strong><br>
  Project guide: <strong>Smrity Dey</strong> &nbsp; · &nbsp; Developed by <a href="https://github.com/thisisouvik">Souvik Mandal</a>
</p>

<p align="center">
  <a href="https://foshol-khata.vercel.app/">Visit the website</a> ·
  <a href="https://t.me/FosholKhatabot?start=website">Open the Telegram bot</a> ·
  <a href="output/diary-replay.mp4">Watch the three-minute replay</a> ·
  <a href="output/pdf/foshol-khata.pdf">View the slides</a>
</p>

## Acknowledgement

I am grateful to **JIS College of Engineering, Kalyani**, for the opportunity to build Foshol Khata as my B.Tech project. I especially thank my project guide, **Smrity Dey ma’am**, for her guidance and encouragement. This project gave me the opportunity to apply what I learned about speech recognition, databases and software engineering to a practical problem. How can a farmer keep a reliable record of work across several plots?

## The problem

“I’ll check the north field tomorrow” and “I checked the north field yesterday” describe different events. A farmer looking back through chat messages needs to know which work is still pending, which plot it belongs to and what changed afterwards.

Foshol Khata keeps the plan, completion date and reported outcome together. Farmers can type in Bengali or English, or review a Bengali voice transcript before saving it. When a farmer returns, the bot retrieves the selected plot’s history and uses it to answer supported questions.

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

## How it works

```mermaid
flowchart TD
  Site[Next.js landing page] -->|Open diary| Chat[Telegram]
  Chat -->|Text or buttons| Bot[Python conversation handler]
  Chat -->|Bengali voice note| ASR[FFmpeg and Groq Whisper]
  ASR -->|Farmer reviews transcript| Bot
  Bot -->|Confirmed records| Memory[(Geniffy)]
  Bot -->|Consent and schedules| DB[(SQLite locally or PostgreSQL when hosted)]
  Bot --> Guide[Curated field guide]
  Bot -->|Text or Piper audio| Chat
  DB --> Scheduler[Reminder, rain and drill worker]
  Scheduler -->|Rounded coordinates| Forecast[Open-Meteo]
  Forecast --> Scheduler
  Memory -->|Plot and work history| Scheduler
  Scheduler --> Chat
  Inspector[Protected Next.js inspector] --> API[FastAPI]
  API --> DB
  API --> Memory
```

| Component | Implementation |
| --- | --- |
| Website | [Next.js, React and TypeScript](web/src/app/) with Bengali and English content, a field animation, district stories and an email-based demo request |
| Conversation | [Telegram adapter](app/channels/telegram.py) and [orchestrator](app/orchestrator.py) for consent, plot selection and confirmations |
| Speech | [Audio processing](app/speech/audio.py) and [Bengali normalization](app/speech/bengali.py) for transcription, read-back and speech synthesis |
| Advice | [Field guide](app/advice/guide.py) matches supported questions to reviewed sources and the selected plot’s history |
| Persistence | [SQLAlchemy store](app/db/store.py), [Alembic migrations](app/db/migrations/versions/) and [Geniffy adapter](app/memory.py) |
| Follow-ups | [Scheduler](app/scheduler/) checks consent, quiet hours and duplicate deliveries |
| Test tools | [FastAPI inspector](app/admin/inspector.py) and [web dashboard](web/src/app/inspector/) for disposable accounts |

See [system design](docs/architecture.md), [conversation design](docs/conversation-ux.md) and [visual design](design.md).

## How Geniffy is used

- **Save.** The farmer confirms a plot or work entry before the bot writes it. Stable source identifiers let the bot retry a save without duplicating the entry.
- **Recall.** The bot resolves a returning user through a keyed hash of the Telegram identifier. It loads confirmed records from that farmer’s Geniffy space. The inspector also supports search and briefing.
- **Correct and erase.** A correction updates the plot under its original identifier. Simulated damage reports use a separate space. After two confirmations, `/forget` initiates deletion of diary records, drill records and local operational data.

## Evaluation

| Controlled test | Observed result |
| --- | --- |
| Bengali text routing | 28/30 initially, then 30/30 after fixes on the same cases |
| Advice checks | 14/14 passed the expected source, observation or referral checks |
| Voice processing | 2.78 seconds at the 90th percentile over 30 paced turns |

The voice test repeated five synthetic clips six times. Timing excludes Telegram delivery and human confirmation. These tests do not establish field accuracy, farmer adoption or yield improvements. Next steps include independent agricultural review and testing with consenting speakers across dialects and network conditions.

[Evaluation report](eval_runs/2026-12-14.md) · [Test methodology](docs/testing-and-eval.md) · [Bengali cases](eval/bengali.tsv) · [Advice cases](eval/advice.tsv)

## Run it locally

Use Python 3.11 or later, `uv`, Node.js 24 and npm. Run the following PowerShell commands in separate terminals. Configure the root environment before starting the bot.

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

Keep `GENIFFY_API_KEY`, `IDENTITY_HASH_SECRET`, and `TELEGRAM_BOT_TOKEN` in your root `.env` or `.env.local` (never committed). Use a separate bot token for local tests if the deployed worker is running.

```powershell
uv run python -m app.speech.install
uv run python -m app.channels.telegram --check
uv run alembic upgrade head
uv run python -m app.channels.telegram
```

Put the verified bot username (without `@`) in `web/.env.local` as `NEXT_PUBLIC_TELEGRAM_BOT_USERNAME` and restart `web` to activate the deep link on the landing page.

### Environment configuration

| Setting | Purpose | Where to obtain |
| --- | --- | --- |
| `GENIFFY_API_KEY` | Memory storage | Create an API key in the [Geniffy app](https://geniffy.com/app) ([docs](https://docs.geniffy.com/keys-and-spaces)). |
| `IDENTITY_HASH_SECRET` | HMAC hashing of Telegram IDs | Generate locally: `uv run python -c "import secrets; print(secrets.token_hex(32))"`. |
| `TELEGRAM_BOT_TOKEN` | Telegram bot polling | Create a bot via [@BotFather](https://t.me/BotFather) (`/newbot`) ([tutorial](https://core.telegram.org/bots/tutorial#obtain-your-bot-token)). |
| `GROQ_API_KEY` | Bengali speech recognition and optional AI review | [Groq Console](https://console.groq.com/keys). |
| `GROQ_ADVICE_MODEL` | Optional model override | Defaults to `openai/gpt-oss-20b`. Requires strict JSON schema support and low reasoning effort. |
| `DATA_GOV_IN_API_KEY` | Automatic mandi price refresh | [India Open Government Data](https://www.data.gov.in/). Keep this server-side. |
| `ADMIN_TOKEN` &amp; `DEMO_MODE` | Protected demo &amp; inspector endpoints | Generate a random hex secret; admin routes stay disabled unless `DEMO_MODE=true`. |

Use [the example environment](.env.example) for local defaults. Only the public Telegram username belongs in the website’s public configuration. Keep private keys out of Git. Preserve the identity secret between restarts so existing users can retrieve their diaries.

### Bengali voice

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

### Follow-ups

1. In a private Telegram chat, use `/reminders` and choose **Turn on** or **চালু করুন**. This consent is independent of diary storage and Bengali voice.
2. Use `/work`, choose a plot, enter a task and confirm its date and status. Check the next contact date shown after saving. Earlier entries are unaffected.
3. At the check-in, choose **Report back**. For a plan, first confirm whether you did it. If completed, choose **Better**, **No change** or **Worse** and confirm the report. **Not yet** leaves the plan open. Use `/history` and `/ask` to check recall.
4. **Confirm** saves the answer and stops that check-in. Alternatively, choose **Save and ask again** after **Not yet** (two days) or **No change** (seven days). The button shows the date and 9 am IST delivery time. This extra check is sent once. Both dated answers appear in `/history`. Use `/today` to see a next step based on the reported outcome. Reporting no change twice prompts a referral to the local agriculture office or KVK.
5. Use `/reminders` to turn off future contacts and remove queued jobs. Confirming `/forget` cancels them even if remote diary deletion needs a retry.

Check-ins start at 9 am IST the day after the work or the day after logging it, whichever is later. The worker stays quiet between 8 pm and 8 am. An unanswered check-in gets one reminder at least 24 hours later. After another 24 hours it expires as unknown. Keep the worker running for delivery.

Run `uv run pytest -q tests/test_followups.py` to try the flow with a simulated clock and Telegram transport. No live messages are sent.

### Simulated cyclone drill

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
and the [field guide references](#verification-and-testing). Practice reports use a separate Geniffy
space and stay out of regular crop advice. Confirming `/forget` erases both
spaces. Run `uv run pytest -q tests/test_drills.py` for a synthetic rehearsal.

## Verification and testing

- **Opt-in live integration tests (against real Geniffy using disposable synthetic spaces):**
  - [`tests/test_geniffy_live.py`](tests/test_geniffy_live.py) — Write, wait for learning, `recall()`, `context_view()`, cross-farmer isolation, `correct()`, and `forget()`.
  - [`tests/test_telegram_diary_live.py`](tests/test_telegram_diary_live.py) — Full Bengali diary onboarding, edit, work logging, water-check query, and erasure against live Geniffy.
- **Cited field guide references:**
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

## Diary inspector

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

## Delivery and project policies

- [CI, Docker images and production deployment](docs/delivery.md)
- [Security and private reporting](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)
- [MIT license](LICENSE) for original project code and documentation. Third-party dependencies, model files, datasets, photos, fonts and maps retain their own terms. Review their notices before distribution.
