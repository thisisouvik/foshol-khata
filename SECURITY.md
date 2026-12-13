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
