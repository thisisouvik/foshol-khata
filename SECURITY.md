# Security policy

The maintained version is the latest revision on `main`. Older demos and
forks do not receive separate patches.

## Report privately

Email [Souvik Mandal](mailto:souvikmandals10@gmail.com) with the subject
“Foshol Khata security report”. You can also use GitHub's private vulnerability
reporting feature if it is available on the repository. Please avoid public
issues, discussions, pull requests and Telegram chats for sensitive details.

Include the commit or release, affected feature, impact, and minimal steps
using a synthetic diary. Redact credentials, raw audio, farmer names, plot
details, chat identifiers and provider responses. If you encounter someone
else's data, stop testing and report the exposure privately.

Maintainers should acknowledge the report privately, assess impact, agree
on a disclosure timeline with the reporter, and add a regression test before
releasing a fix. Ask before crediting the reporter publicly.

## Operating the service

- Use separate test and production bots and provider accounts. Keep credentials
  on the server. Only the public bot username belongs in the web build.
- Treat the SQLite volume and backups as sensitive. Restrict access, encrypt
  backups and test restores. The identity secret protects both identity lookups
  and reminder routing. Changing it requires a migration or a deliberate reset.
- Keep demo mode off in production. Restrict the API to trusted networks and
  put public web traffic behind HTTPS. Run one polling worker per token.
- Review dependency alerts, workflow changes and image provenance before a
  release. Protect `main`, release tags and the production environment.
- For a suspected leak, pause affected workers, revoke exposed credentials
  at their providers, preserve redacted evidence and assess affected records.
  Restore service with replacement credentials and verify isolation with a
  synthetic account. Coordinate identity key recovery before restarting.

## Request limits

The app uses rolling 60-second windows. HTTP clients receive a 429 response
and a Retry-After delay in seconds when a limit is reached.

| Entry point | Limit | Scope |
| --- | ---: | --- |
| FastAPI public routes including /healthz | 120 | Per client address |
| All FastAPI /admin routes combined | 90 | Per client address |
| Invalid admin tokens | 5 | Per client address across all admin routes |
| Authenticated /admin/demo controls | 10 | Shared by the inspector |
| Next.js /inspector/api after origin and header checks | 120 | Shared by the inspector |
| Inspector login attempts, including successes | 5 | Shared by the inspector |
| Inspector control requests | 10 | Shared by the inspector |
| Telegram private updates including buttons | 40 | Per sender |
| Telegram voice uploads within the update quota | 8 | Per sender |

Telegram sends at most one cooldown notice per sender per minute. Inspector
JSON requests have a 4 KiB limit. Send fixed-length bodies to FastAPI.
The API uses the client address supplied by the ASGI server. Configure
trusted proxy addresses narrowly. A proxy can cause users to share a quota.

Counters are local to a process and reset on restart. A scaled deployment
or serverless instance can have independent counters. Keep the inspector
disabled outside controlled demonstrations. For a deployment-wide cap,
apply a shared limit at the hosting edge before enabling public inspector access.

Run the local checks with `uv run pytest tests/test_security.py tests/test_inspector.py`
and, from the web directory with Node 24, `node --test tests/inspector.test.mjs`.
Tests use synthetic identities and stub external delivery.
