# Foshol Khata on Vercel

Use one project from the root of this repository. [Vercel Services](https://vercel.com/docs/services) builds the Next.js site in `web/` and the FastAPI container from `Dockerfile#hosted-api`. The public router sends only `/healthz` to FastAPI. All other paths go to Next.js. The inspector uses a [private service binding](https://vercel.com/docs/services/bindings) and is disabled by default.

The [Telegram daemon](https://vercel.com/docs/daemons) runs the long poller, reminder scheduler and simulated drills in one container in Mumbai (`bom1`). Its image includes the verified Bengali Piper model. The daemon runs on **production deployments only** during the beta. Confirm that your account supports Services, the container runtime and Daemons before recording a demo.

**Budget** · The worker requests 1 GiB continuously. [Hobby limits](https://vercel.com/docs/daemons/limits) currently include 420 GB-hours of provisioned daemon memory and 5 active CPU-hours per month across the team. This is insufficient for a full month of continuous operation. Check current pricing, usage and spending controls before leaving the bot running. PostgreSQL, Geniffy and Groq have separate quotas. A running Telegram worker regularly queries the database, which may keep it awake.

## 1. Prepare the production environment

Push the tested files to the GitHub branch you plan to deploy, including the root configuration, Dockerfile, worker, Alembic migrations, Python lockfile and web sources. Check that no local secrets, databases or voice caches are tracked. The local environment files stay on your machine.

Create a dedicated PostgreSQL database, for example through [Neon on Vercel Marketplace](https://vercel.com/marketplace/neon). Choose a region close to Mumbai when available. Keep the provider's TLS settings. Use a **direct, unpooled** connection because the worker holds a PostgreSQL session lock across requests. The role needs permission to create and update the schema in this database. The worker automatically runs Alembic migrations before polling. Use a database dedicated to this app and enable backups.

A new database starts empty. Local SQLite identities, consent, reminders and the two seeded inspector accounts are not uploaded. Use a fresh Telegram test account for the recording. If you need to preserve existing users, plan a separate migration with the original identity secret, farmer UUIDs, Geniffy project and encrypted destinations before directing those users to the deployment. Retain the original database until that migration is verified.

## 2. Import and configure

1. In Vercel, import the GitHub repository. Leave **Root Directory** at the repository root (`./`). Leave top-level install, build and output overrides empty. The root configuration selects Next.js and the Docker stages. Node 24.x is pinned in the web package.
2. Set the following variables before the first production deployment. Put private keys in the **Production** environment only. Keep demo controls disabled. Use the public bot name for Preview too if building previews.

| Variable | Value |
| --- | --- |
| `NEXT_PUBLIC_TELEGRAM_BOT_USERNAME` | `FosholKhatabot` without @. Rebuild after changing it. |
| `DATABASE_URL_UNPOOLED` | Direct PostgreSQL connection URI. A direct `DATABASE_URL` also works if the unpooled variable is absent. |
| `IDENTITY_HASH_SECRET` | Stable private random value of at least 32 bytes. Generate once for a new database with `uv run python -c "import secrets; print(secrets.token_hex(32))"`. Store securely and preserve across releases. |
| `GENIFFY_API_KEY` | Geniffy project key with access to the intended farmer spaces. |
| `TELEGRAM_BOT_TOKEN` | BotFather token matching the public username. |
| `GROQ_API_KEY` | Groq key for Bengali transcription. Piper runs inside the image. |
| `DEMO_MODE` | `false` |

Only the bot username is public. Never prefix private keys with `NEXT_PUBLIC_`. Leave `CONTAINER_BUILD`, `FOSHOL_HOSTED`, `INSPECTOR_API_URL` and `PORT` unset in the dashboard. The build, containers and binding supply their own settings. Do not copy local loopback URLs. For Preview API testing use an isolated preview database. The hosted API refuses to boot with SQLite and previews have no poller.

3. Stop any other Telegram poller for this token and check that it has no active webhook. Do not run the existing SSH/Compose deployment or local worker alongside Vercel. Keep **one** daemon replica. Its PostgreSQL lock protects the same database only.
4. Deploy to production. Confirm the two services and one daemon appear. Look for `Verified Telegram bot @FosholKhatabot` in the worker logs and check for errors after it. Startup can take longer on the first migration. A healthy web deployment alone does not establish bot delivery.

## 3. Check the release

Run from the repository root, replacing the domain with your canonical HTTPS origin. No credentials are needed.

```powershell
node web/scripts/check-production.mjs https://your-project.vercel.app
```

This checks the landing page, Telegram link, branding, voice sample, field assets, API liveness and disabled admin routes. Use the canonical URL because the script rejects redirects. Run against a publicly accessible production site. Then open the website on a phone, follow the Telegram link and test `/start`, both languages, consent, `/plot`, `/diary`, `/voice`, `/work`, `/history` and the private simulated `/drill`. Verify a saved test plot survives a restart. See the [recording checklist](demo-and-submission.md#phone-acceptance). Use only a disposable test diary for deletion. The website's demo request opens an email draft and needs a configured mail client.

For a private inspector recording use a separate project, test database, Geniffy project and bot token. Set `DEMO_MODE=true`, a random `ADMIN_TOKEN`, a distinct random `INSPECTOR_PASSWORD` of at least 16 characters, exact HTTPS `INSPECTOR_ORIGIN` without a trailing slash, and `DEMO_FARMER_IDS` as a JSON array of disposable internal UUIDs. Vercel supplies the private API URL. Never enable reset controls for real users.

## 4. Troubleshooting and rollback

- **Site works but Telegram is silent.** Check the production daemon count, quota, migration logs, direct database URI, bot username, duplicate polling and webhook status. A preview does not run the worker.
- **Database lock busy.** Wait for the old worker to stop and the new instance to restart. Inspect other deployments before changing anything. Never launch a second worker to bypass the lock.
- **Worker quota unavailable.** Use the existing [Docker Compose deployment](../compose.yaml) on a persistent host as an alternative for the API and worker. Plan the database transition before changing hosts. Deploying only `web/` on Vercel omits the daemon, API and full-stack checks.
- **Rollback.** Restore the previous compatible production deployment, ensure a single poller and verify the test diary. A code rollback cannot roll back database migrations. Keep backups and check schema compatibility first.
