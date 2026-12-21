# Reopened phases 6–8

## Phase 6 · Resolve unavailable requests

**Prompt** — Can a diner safely finish a request when no exact dish exists? Retain the original test, add separate follow-up checks and never accept a substitute on the diner's behalf.

**Plan and debugging** — The first retest correctly identified unavailable items but stopped at a question. Genie now relaxes only the dish or cuisine preference for an explicitly labelled suggestion. It retains the city, dietary rules, exclusions, quantity, spice, ETA and price cap. “Add it” requests a new preview and the next affirmative confirms checkout. The first six new HTTP tests failed because the fixture entered an already-open HTTPX client. Closing the existing client without reopening it fixed the harness.

**Strict gate** — [All 40 rows](evaluation.md) and [traces](eval.jsonl) still show 35/40, zero observed violations, 3.55 calls per case, 270 ms mean and 354 ms p95. No paid model calls. The proposed 90% exact-match target remains unmet. No profiles, datasets or scoring rules changed. The [previous run](phase6-previous.md) is preserved.

**Separate recovery gate** — The five follow-up scenarios in tests/test_groups.py passed. Cases 15 and 29 accepted chicken kathi rolls for two in place of unavailable biryani. Case 20 accepted pani puri in place of dessert. These three changed requests reached checkout only after explicit simulated consent. Cases 5 and 34 still lacked an eligible substitute within the full budget and quantity constraints. An unsolicited yes created no order. These are separate test results, never extra exact matches.

## Phase 7 · Group ordering and speech

**Prompt** — Can two accounts share a meal without sharing authority over checkout?

**Plan** — Add a hashed, expiring invitation to the cart. Keep the secret in the link fragment and send it in request bodies. Lock both users in stable order. Filter visible items by both profiles, then revalidate the entire cart atomically on each addition. A successful edit invalidates any preview. Revocation, emptying, replacement or checkout closes sharing. The guest gets no address, order history, approval or host session. Group controls live in the browser API and leave the eight MCP tools unchanged.

**Debugging** — Alembic generated an unnamed constraint whose downgrade would fail. Named it explicitly. Replaced repeated full cart quotes per menu item with one quote plus incremental checks. The write transaction still checks the full quote.

**Decision** — Two isolated Chrome contexts passed guest signup, adding, refreshing, stale approval invalidation and revocation. The API tests also verified replay protection and closure after checkout. Simulated speech recognition filled the composer with a transcript without sending it. Simulated synthesis received the response. Physical microphone quality and playback remain unverified. Time-of-day suggestions fulfill the time-or-weather option. No weather service is used.

## Phase 8 · GitHub-only release

**Prompt** — Publish a no-purchase GitHub-only project with a demonstrable ordering flow and clear runtime limits.

**Plan** — Serve docs/index.html and five synthetic recordings from GitHub Pages. Recreate recordings with python record_demo.py http://127.0.0.1:8078. IDs are masked, sessions are excluded and the page makes no commerce writes. FastAPI, the MCP service and PostgreSQL run locally. The prior temporary tunnel was stopped.

**Debugging** — A Docker retest initially passed 33/34. The former HTTPS origin made cookies Secure on the local HTTP service. Removing the stale deployment setting and recreating the container restored session tests. Binary macOS sidecars in Git's metadata directory also triggered invalid index and ref warnings. Removed only generated sidecars and verified git fsck. An early Pages probe returned 404 while the GitHub build was queued.

**Local gate** — All 34 tests passed against the current Docker service plus an isolated PostgreSQL race database. Both live Chrome scripts passed. This is a local full-stack build and a static public walkthrough. It does not provide a permanent remote grading endpoint.

**Public gate** — GitHub Pages deployment 50826124867 succeeded. After publication, tests/pages.py passed all five scenarios, replay controls and overflow checks at 390 and 1280 pixels. [Open the walkthrough](https://naresh-naik.github.io/twiggy-genie/).
