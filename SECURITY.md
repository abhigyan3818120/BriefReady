# Security policy

## Current status

BriefReady is an early launch candidate. It has not undergone an independent security audit or penetration test. Do not submit credentials, payment details, government identifiers, health information, trade secrets or other highly sensitive client material.

## Reporting a vulnerability

Please do not publish exploit details in a public issue. Contact the project maintainers through a private channel agreed by the team. Include the affected version, impact, reproduction steps and any relevant logs with secrets removed. Do not access, modify or retain other users' data while investigating.

## Operational requirements

- Keep `SECRET_KEY`, `OPENAI_API_KEY` and Redis credentials out of source control.
- Use HTTPS and set `APP_ENV=production`.
- Use a persistent database volume and maintain encrypted backups with tested restores.
- Configure shared Redis-backed rate limiting for multi-worker or multi-instance deployments.
- Patch dependencies and review security advisories before each release.
- Restrict production access and redact client text, credentials and tokens from logs.
- Obtain explicit approval before sending client request text to an external model provider.
