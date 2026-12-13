<p align="center">
  <img src="https://www.buildathon.studio1hq.com/brand-kit/readme-banner.jpg" alt="Buildathon 2026 by Studio1" width="100%" />
</p>

<h1 align="center">Project name</h1>

<p align="center">One line: what you built and who it is for.</p>

<p align="center">
  <img src="https://img.shields.io/badge/Buildathon-2026-2f8cff?style=flat-square" alt="Buildathon 2026" />
  <img src="https://img.shields.io/badge/Problem%20statement-PS--0X-f26a1b?style=flat-square" alt="Problem statement" />
  <img src="https://img.shields.io/badge/Memory-Geniffy-17b26a?style=flat-square" alt="Built with Geniffy" />
</p>

<p align="center">
  <a href="#demo">Demo</a> ·
  <a href="#the-problem">Problem</a> ·
  <a href="#how-geniffy-is-used">Geniffy</a> ·
  <a href="#run-it-locally">Run it</a> ·
  <a href="#team">Team</a>
</p>

---

## Demo

| | |
| --- | --- |
| Video (3 minutes) | <link> |
| Live app | <link> |
| Slides (PDF) | [docs/slides.pdf](docs/slides.pdf) |
| Problem statement | PS-0X · <title> ([all statements](https://www.buildathon.studio1hq.com/problem-statements)) |

## The problem

Who has this problem, what is broken today, and why it matters. Two or three sentences.

## What we built

What the product does, in plain words, and the two or three things a user can do with it.

## How Geniffy is used

| Step | What happens | Code |
| --- | --- | --- |
| Save | What we store in Geniffy, and when | [src/memory/](src/memory/) |
| Return | The later session, or the other tool, that comes back | [file](path/to/file) |
| Retrieve | How memory comes back: briefing(), context() or search() | [file](path/to/file) |
| Continue | What the product does better because it remembers | [file](path/to/file) |

- **Spaces:** one per user, or one shared project space
- **Data:** test or consented data only, each user's memory kept separate, and "Forget me" supported

## Impact

What changes for the user because of this project. Use a number if you can: time saved, steps removed, repeats avoided.

## How it works

![Architecture](docs/architecture.png)

A short note on the flow: frontend, backend, the model and Geniffy.

## Project structure

```
.
├── README.md            # this file
├── .env.example         # every key the app needs, no values
├── .gitignore           # includes .env
├── docs/
│   ├── slides.pdf       # the Buildathon presentation template, filled in
│   └── architecture.png # one diagram of how it works
└── src/
    ├── memory/          # the only code that talks to Geniffy
    ├── app/             # UI, pages or bot handlers
    └── server/          # API routes, agent logic, model calls
```

## Run it locally

```powershell
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

To run the landing page, open a second PowerShell terminal at the repository root
and run `npm.cmd --prefix web install` followed by `npm.cmd --prefix web run dev`.

### Phase 2 server settings

The backend reads `.env` and `.env.local` in the repository root. Values in
`.env.local` override `.env`, and environment variables set in the shell override
both files. If neither file exists, create `.env` from the template.

```powershell
if (!(Test-Path -LiteralPath '.env') -and !(Test-Path -LiteralPath '.env.local')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
```

| Setting | Where to get it |
| --- | --- |
| `GENIFFY_API_KEY` | Sign in to the [Geniffy app](https://geniffy.com/app), open **API keys**, and create a key for the local backend. Copy it into your root environment file when shown. [Geniffy key instructions](https://docs.geniffy.com/keys-and-spaces) |
| `IDENTITY_HASH_SECRET` | Run `uv run python -c "import secrets; print(secrets.token_hex(32))"` in your own terminal. Paste the result into your root environment file and keep it stable so the same messaging identity can be found after a restart. |
and a mocked Geniffy transport. When ready to authorize the live acceptance check,
set `$env:RUN_GENIFFY_LIVE = '1'` and run
`uv run pytest -q tests/test_geniffy_live.py`. The test writes to a fresh synthetic
farmer space, verifies isolation, corrects a plot fact, and erases that test space.
Clear the opt-in flag afterward with `Remove-Item Env:RUN_GENIFFY_LIVE`.

### Credentials for later phases

| Setting | When needed | How to get it |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | Phase 3 Telegram onboarding | In Telegram, open [@BotFather](https://t.me/BotFather), send `/newbot`, and follow the prompts for the bot name and username. Save the token it returns. [Telegram bot tutorial](https://core.telegram.org/bots/tutorial#obtain-your-bot-token) |
| `GEMINI_API_KEY` | Optional future model integration. Phase 4 uses a curated field guide. | Sign in to **Google AI Studio**, open **API keys**, select your project, and choose **Create API key**. [Google AI Studio API keys](https://aistudio.google.com/apikey) |
| `GROQ_API_KEY` | Optional Groq speech recognition in Phase 5 | Sign in to **Groq Console**, open **API Keys**, and create a key. [Groq Console API keys](https://console.groq.com/keys) |
| `OPENROUTER_API_KEY` | Optional future model fallback | Sign in to **OpenRouter**, choose your workspace, open **API Keys**, and create a key. [OpenRouter API keys](https://openrouter.ai/settings/keys) |
| `ADMIN_TOKEN` | Protected demo tools used in Phase 8 | Generate a separate random value with the same Python command as above. The admin routes also require `DEMO_MODE=true` when you intend to use them. |

`DATABASE_URL`, `ASR_BACKEND`, `TTS_BACKEND`, `LOG_LEVEL`, and
`NEXT_PUBLIC_API_URL` have local defaults in [the environment template](.env.example).
The model fallbacks can be configured when needed.

### Run the Telegram diary

Keep `GENIFFY_API_KEY`, `IDENTITY_HASH_SECRET`, and `TELEGRAM_BOT_TOKEN` in a root
environment file. From the repository root, verify the account, apply the SQLite
migrations, and start the polling worker.

```powershell
uv run python -m app.channels.telegram --check
uv run alembic upgrade head
uv run python -m app.channels.telegram
```

Use one polling worker per bot token. Put the verified bot's public username
without `@` in `web/.env.local` as `NEXT_PUBLIC_TELEGRAM_BOT_USERNAME`. Restart
the frontend dev server or rebuild the production frontend to update the link.
The token belongs in the backend environment file.

In Telegram, tap **Start**, choose **বাংলা** or **English**, then accept or decline
consent. Use `/language` to switch without losing a draft. The bot remembers
the preference between sessions. `/diary` lists confirmed plots, `/plot` adds
a plot, and `/forget` asks twice before removing the diary and local records.
Unconfirmed answers stay in the running worker and can be resumed for up to
30 minutes after the last turn.

### Phase 4 phone check

Use synthetic plots with known planting dates. Try one rice plot and one potato
plot. The demo assumes West Bengal and covers water checks only.

1. Send `/work Check drainage`, choose a plot, select **Planned** and **Today**,
   then confirm. Try cancelling another entry at the review screen.
2. Send `/ask` and tap **What should I check today?** or type **আজ কী দেখব?**
   Repeat for the other plot. Check the planting date, latest completed work,
   earliest open plan and source link. A dosage question should lead to a referral.
3. Send `/history` and select the first plot. Opening the history leaves a plan
   open. Report completion, enter the actual date and confirm. Reopen history.
4. Switch with `/language` and check that the saved wording is unchanged.

The guide matches a short list of questions and crop names. It gives observation
steps only. It does not prescribe irrigation amounts, treatments or products.
The rice check uses [IRRI's eastern India water management guide](https://rkb-odisha.in/wp-content/uploads/2024/09/good-water-management-practices-english.pdf).
The potato check follows [West Bengal IWD, printed page 184](https://www.wbiwd.gov.in/uploads/Final_ESMF_WBMIFMP.pdf#page=197).
These are paraphrased demo entries pending agronomist review. The emergency
keyword shortcut points to [India's ERSS](https://www.mha.gov.in/emergency-response-support-system-erss).

## Tech stack

| Layer | Choice |
| --- | --- |
| Frontend | |
| Backend | |
| AI model | |
| Memory | Geniffy |

## Team

| Name | Role | GitHub |
| --- | --- | --- |
| | | |
| | | |

## Submission checklist

- [ ] The demo shows save, return, retrieve and continue
- [ ] Geniffy is used in the core flow, with links to the files above
- [ ] The 3-minute video and the slides (PDF) are linked
- [ ] `.env.example` is included and no keys are committed
- [ ] The developer feedback form is submitted

---

<p align="center">Built at <a href="https://www.buildathon.studio1hq.com">Buildathon 2026</a> by Studio1 · Memory by <a href="https://geniffy.com">Geniffy</a></p>
