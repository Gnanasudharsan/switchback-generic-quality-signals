# Security policy

## Reporting a vulnerability
Please report security issues **privately** through GitHub's private vulnerability reporting:
open the repository's **Security** tab and choose **Report a vulnerability**. Do not open a public
issue for security problems.

You can expect an acknowledgement within 7 days. This is a portfolio project maintained by one
person, so fixes are best-effort.

## Scope
- The Switchback Python package and CLI, the Dataform project, the static website, and the CDS
  Hooks demo service.
- The demo service holds synthetic data only. No real patient data exists anywhere in this project.

## How secrets are handled
- API keys are stored in `~/.switchback/keys.env` on the developer's machine, never in the repo.
  `.env.example` lists variable names only.
- Keys are parsed inside the process, held as `SecretStr`, and never printed or logged. Error
  messages are scrubbed of key values before they are recorded.
- CI uses no long-lived cloud keys. Scheduled refresh, if enabled, uses Workload Identity Federation.
- If a key is ever exposed, it is rotated immediately at the provider.

## For the maintainer
Enable private vulnerability reporting: GitHub → repository **Settings** → **Code security** →
**Private vulnerability reporting** → **Enable**.
