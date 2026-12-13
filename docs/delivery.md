# Verification and deployment

## GitHub Actions

The repository uses [Verify and deliver](../.github/workflows/ci.yml) on pull requests, pushes to `main`, tags beginning with `v` and manual runs. Configure required checks on the default branch and restrict who can create release tags. GitHub Actions must be allowed to use the pinned actions and publish packages.

The pipeline checks Python formatting and lint, runs SQLite migrations and offline tests, builds the website from its lockfile, validates workflows and calls [Security](../.github/workflows/security.yml). It builds both container images and exercises the migration, API, website and Telegram module in isolated containers. The runner uses an empty runtime environment. Live farmer data and bot tokens are unnecessary.

Security also runs weekly. It scans Git history with Gitleaks, checks Python security rules and audits the Python and npm runtime dependencies. Dependabot checks GitHub Actions, uv, npm and Docker weekly. Review alerts and lockfile updates before merging. CI skips opt-in tests that call external providers.

## Publication and deployment

Tagging a reviewed commit with a version such as `v0.6.0` publishes two images to GHCR after verification. The tags use the full commit SHA. A manual run on `main` with **deploy** selected builds, verifies, publishes and deploys that commit. Ordinary pushes and pull requests do not deploy.

1. Prepare a dedicated Linux host with Docker Engine, Compose v2 or newer and an SSH deployment account. Give that account a writable `/srv/foshol-khata` directory. The account controls Docker, so restrict access to it. Log in to GHCR on the host with read access to the private packages.
2. Place a restricted `runtime.env` in that directory, readable only by the deployment user. Use the root example to set the Telegram and Geniffy credentials, stable identity secret, Groq key and voice backends. Do not upload this file to GitHub. The public web image targets `FosholKhatabot`. Change its build argument for another bot.
3. Create the GitHub **production** environment restricted to `main`. Enable a reviewer where available. Add `DEPLOY_TARGET` as `user@hostname`, `DEPLOY_KEY` as the dedicated SSH private key, and `DEPLOY_KNOWN_HOSTS` as the independently verified host-key record for port 22. No remote host is provisioned by this repository.
4. Back up the diary volume and identity secret securely. For the first move, stop any other poller using this bot token. If keeping existing diaries, transfer a consistent SQLite backup to `/data/foshol.db` on the named volume with access for UID 10001. An empty volume creates a fresh identity store.
5. Run **Verify and deliver** manually from `main` with **deploy** checked. The host pulls both images, runs Alembic, starts the API and web services and verifies the worker heartbeat. The first worker startup downloads the pinned Bengali voice into a separate volume. Allow outbound HTTPS. Run only one polling worker per bot.
6. Terminate HTTPS at a reverse proxy pointing to loopback port 3000. Keep the API on loopback port 8000. Verify `/healthz`, the sample clip and a private test chat. The heartbeat checks the scheduler loop, not end-to-end Telegram delivery.

After success the host retains `compose.yaml` and `deployed.sha`. To inspect the current release on the host, run the following in `/srv/foshol-khata`.

```sh
export RELEASE="$(cat deployed.sha)"
docker compose ps
curl -fsS http://127.0.0.1:8000/healthz
```

If deployment fails, inspect `compose.next.yaml` and service logs without sharing sensitive data. To roll back, restore the matching Compose file, set `RELEASE` to a known good commit SHA and run `docker compose pull` followed by `docker compose up -d --wait`. Check migration compatibility first. Restore the pre-release backup if the old application cannot read the new schema. Never delete production volumes during routine upgrades.

## Check-in delivery

Keep the identity secret stable. A domain-separated key derived from it encrypts Telegram destinations. Revocation and diary deletion remove queued routes. Closed jobs discard the destination. Confirmed reports replace the same work source in Geniffy. An unanswered check-in creates no farmer outcome.

SQLite reserves a send before the Telegram network call. This prevents immediate replay after a worker restart or timeout. A crash between reservation and acceptance can lose that attempt. One later reminder is allowed. A failed Geniffy lookup before reservation leaves the job pending. The two stores do not share a transaction. If saving succeeds but scheduling fails, check the diary before entering that task again.
