# ADR 0007: Host the CDS Hooks demo as a Vercel Python function, not a Hugging Face Space

- Status: accepted by the owner 2026-12-13 (R-049, answer to the hosting question)
- Date: 2026-12-13
- Evidence: Hugging Face API response `402 Payment Required` on Space creation (R-049 session);
  `infra/cds_service/deploy.py`

## Context
The stack names "CDS Hooks demo on a Hugging Face Space". On 2026-12-13 creating a Docker Space
returned 402: Docker and Gradio Spaces on free CPU now need a paid plan; only static Spaces are
free. A static Space cannot answer CDS Hooks POST requests. The budget is $0. No Space was created.

## Decision
Deploy the same FastAPI app (`switchback.cdshooks.service:app`) as a Python function in its own
Vercel project (`switchback-cds-hooks`, Hobby plan, $0). `infra/cds_service/deploy.py` stages only
the modules the service imports plus the synthetic catalog, smoke-tests the import in a subprocess,
then runs `vercel link` and `vercel deploy --prod`. The Dockerfile is kept for local runs and in
case a free container host is chosen later.

## Consequences
- The service is stateless and has no secrets, so a serverless function fits; cold starts add
  latency to the first request.
- CORS is open so the browser-based CDS Hooks sandbox can call it.
- The site and the service are separate Vercel projects; the service is deployed from the CLI,
  not from Git, so a redeploy is a manual step after a change to the service.
