# Technology Stack

## 1. Selection Criteria

- Free or open source for v0.1.
- One backend language for a two-person team.
- The fastest path to a reliable Bengali voice loop.
- Bengali support.
- Low bandwidth.
- Every part replaceable.

> **Licence note:** Licences marked `(verify)` come from general knowledge, not from this research, so check them before release. Licences and limits marked `(checked)` were seen in sources during research.

---

## 2. Recommended Stack

| Layer | v0.1 choice | Why | Production upgrade | Licence and limits |
| --- | --- | --- | --- | --- |
| Language | Python 3.11+ | Geniffy SDK, ML ecosystem, one language | Same | Open source |
| API | FastAPI, Uvicorn, Pydantic | Typed, async, quick | Same | MIT (verify) |
| Channel | Telegram through `aiogram` 3, long polling | Free; voice notes and buttons; no business verification; no public URL needed | WhatsApp Cloud API; phone calls via Pipecat and a telephony partner | aiogram MIT (verify); WhatsApp has fees and verification (verify) |
| Memory | Geniffy Python SDK | Mandatory memory layer | Same | Free Pro trial without card (checked); hosted service |
| Speech-to-text | AI4Bharat IndicConformer for Bengali | Open Bengali model | Self-hosted GPU, denoiser, fine-tune on rural Bengali speech | MIT (checked) |
| STT fallback | Whisper large-v3 on Groq free tier, or `whisper.cpp` locally | Quick fallback and offline option | Self-hosted | Groq free limits reported near 20 requests a minute and 2,000 a day (checked, may change) |
| Audio | ffmpeg, Silero VAD | Convert and trim silence | Same | VAD MIT (verify) |
| LLM | LiteLLM router over Gemini Flash free tier, Groq Llama 3.3 70B, OpenRouter free models; Ollama as local fallback | Free, failover, structured output | Paid tier with data terms, or self-hosted open model in an Indian region | Free tiers can log prompts and limits change (checked) |
| Embeddings | BAAI `bge-m3` or `multilingual-e5` | Multilingual retrieval | Same, tuned on farm queries | Open (verify) |
| Vector store | Chroma, embedded | Zero setup | `pgvector` in Postgres | Apache-2.0 (verify) |
| Text-to-speech | MMS-TTS Bengali by default; Indic Parler-TTS or BharatGen Bengali TTS for quality; cached phrases | CPU-friendly default and a quality option | A commercially licensed or fine-tuned voice | MMS-TTS is CC-BY-NC (checked), so check before any commercial use |
| Ops DB | SQLite with SQLAlchemy 2 and Alembic | Simple | Postgres 16 | Open source |
| Scheduler | APScheduler with a SQL job store | Enough for demo scale | Arq with Redis or Celery; Temporal if flows grow | MIT (verify) |
| Weather | Open-Meteo | Free, no key | Commercial plan or official data agreements | Free for non-commercial use under 10,000 calls a day, CC BY 4.0 attribution (checked) |
| Inspector UI | FastAPI, Jinja2, HTMX, Tailwind | One deployable, fast to build | Next.js and shadcn/ui for the worker dashboard | Open source |
| Maps (v0.2) | Leaflet with OpenStreetMap tiles | Light | MapLibre with own tiles | Attribution and tile policy apply |
| PDF export (v0.2) | WeasyPrint or ReportLab | Damage record | Same | Open source |
| Packaging | Docker Compose | Reproducible demo | Managed container hosting or a VPS | Open source |
| CI | GitHub Actions, `ruff`, `pytest`, `gitleaks`, `pre-commit` | Quality and secret safety | Add type checks and coverage gates | Open source |
| Observability | `structlog`; optional Sentry free tier | Request IDs and traces | Langfuse self-hosted for LLM traces | Langfuse core is open source (verify) |
| Evaluation | `pytest` plus a custom golden set; `promptfoo` or `ragas` | Regression checks | Larger reviewed sets | Open source |
| Build tooling | Claude Code, OpenCode, Cursor or Gemini CLI connected to Geniffy over MCP | Required for Built with Geniffy | Same | Setup with `npx geniffy-cli setup` |
| Hosting | Laptop with long polling; a tunnel for sharing the inspector | No hosting dependency in the demo | Small VPS or PaaS (check current free tiers) | n/a |

---

## 3. Key Decisions

| ID | Decision | Reason |
| --- | --- | --- |
| T-1 | Single Python codebase | Two people, speed, fewer integration seams |
| T-2 | Telegram first, WhatsApp later | Free and fast; WhatsApp adds verification and cost |
| T-3 | Geniffy is the memory of record; ops DB holds timers and logs only | Meets the golden rule; avoids a second source of truth |
| T-4 | Bengali reasoning versus translate-to-English: measure both on the golden set and pick per accuracy | FarmerChat's 2024 paper found translating to English worked better; newer models may differ |
| T-5 | Confirm-then-save | Keeps model guesses out of memory |
| T-6 | Model routing with failover | Free tiers change and fail |
| T-7 | Asynchronous voice notes in v0.1, live calls in v1.0 | Lower latency pressure, simpler to ship |

---

## 4. Cost and Quota Plan

Track cost per turn by stage (speech-to-text, LLM, text-to-speech, Geniffy) and per farmer per month. Compare with the benchmark of about Rs 33 per farmer per year reported for FarmerChat. Cache fixed phrases, cap reply length and rate-limit per farmer. Watch free-tier quotas daily during the build.

---

## 5. Alternatives Considered

| Option | Verdict |
| --- | --- |
| Next.js full stack | Rejected for v0.1: two languages for a two-person team; use for the v0.2 dashboard |
| LangChain or LlamaIndex | Optional: Geniffy has integrations, but a direct memory module is simpler to explain and test |
| Live phone calls with Pipecat now | Deferred to v1.0: heavy Bengali speech and telephony work |
| WhatsApp now | Deferred: verification and cost |
| Streamlit for the inspector | Acceptable fallback, less control than HTMX |
