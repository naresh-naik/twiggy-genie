# Phase 8 · Release review

**Update** — [Reopened phases 6–8](followup.md) supersede the original release decision, deployment and bonus scope below.

**Prompt** — Package a reproducible service, verify authentication and ordering over HTTPS from an independent client, and record each failure before deciding whether this build can be submitted.

## Plan and evidence

1. Verify a public repository, an independently downloadable seed and an isolated database. GitHub reported [naresh-naik/twiggy-genie](https://github.com/naresh-naik/twiggy-genie) public, created on 21 December 2026 at 09:45:31 UTC after receipt of the brief. The official unlock timestamp was not independently available. The CDN archive matched the local SHA-256.
2. Start a non-root Python container with a PostgreSQL 17 instance, run migrations, seed on startup and check /health. No personal records or payment credentials were used in the demo. The Compose database has a private network and persistent volume.
3. Check the hosted path with the official Python SDK, MCP Inspector CLI and Chrome. Test the injection-bearing R007 menu and ensure metadata is excluded. Verify user isolation, login and logout, edits, two approvals above ₹2,000, repeat ordering and cancellation.
4. Review evidence. Ruff, ESLint, Alembic schema comparison, desktop and mobile smoke checks and the live Chrome journey passed. The final pytest run used the temporary HTTPS service for its four live tests and a new independent PostgreSQL database for concurrent placement. All 28 passed in 10.23 seconds. Inspector discovered eight tools and called view_cart over HTTPS.

## Debug log

| Symptom | Diagnosis and fix | Retest |
|---|---|---|
| Docker socket unavailable | Started the installed Docker Desktop application. | Docker reported a running engine. |
| Docker could not read extended attributes on an external-drive ._ ZIP sidecar | The context failed before ignore rules ran. Exported tracked files with git archive into a clean temporary directory and built there. | Container downloaded and verified the original dataset and started with a healthy database. |
| Browser POST returned 403 while a command-line request succeeded | The tunnel terminated TLS before the container. Configured PUBLIC_ORIGIN to match the exact external origin. Marked cookies Secure when deployed behind this HTTPS origin. | Browser-origin token request returned 200. Chrome registration passed. |
| Placed order stayed invisible in the remote UI | The proxy delayed the first SSE event. Added a 4.5-second startup timeout, then switched to current-order snapshots every three seconds. | Remote browser showed PLACED and CANCELLED. The direct local flow still supports SSE. |
| A redeploy briefly returned 502 and a browser test timed out waiting for signup | The only application container was being replaced. Waited for the new health response before opening a fresh browser. | Live browser journey and all four remote tests passed. |

## Decision

**Ready for a supervised demo. Permanent hosting remains open.** The temporary HTTPS tunnel forwards only the isolated Docker web port. It requires this computer, Docker and the tunnel process to stay online. Its address can change after restart. Use synthetic accounts. The host, tunnel and database are not a permanent managed deployment. No authenticated hosting project or persistent public domain was configured. Do not use the temporary address as a permanent grading endpoint.

No hosted CI workflow was activated. The available GitHub token lacked workflow scope. The README contains reproducible checks. The benchmark remains below the proposed target. See [case analysis](integration.md). Real microphone input, audible speech output and optional model inference remain unverified. No shared-cart or weather integration was shipped.
