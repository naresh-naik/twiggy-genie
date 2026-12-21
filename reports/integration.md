# Integration review

**Update** — [Reopened phases 6–8](followup.md) supersede the original release decision, deployment and bonus scope below.

## Phase 2 · Accounts and isolation

**Prompt** — Prove an eval token is a fresh identity, then verify real session signup, editing, logout, revocation and isolation.

**Plan** — Reuse one principal lookup for cookies and bearer sessions. Lock that user before every commerce mutation. Run negative cases through the actual HTTP surface.

**Failures and fixes** — A shell substitution accidentally matched the database URL scheme when constructing a new migration database. Replaced it with the explicit isolated database URL. Alembic then tried to import a binary macOS ._ sidecar and raised a null-byte syntax error. Removed the generated migration sidecar and excluded these files from Git and Docker. The original ZIPs were untouched. On removable volumes, check for new sidecars when generating migrations.

**Decision** — The empty PostgreSQL upgrade and seed passed. Auth tests rejected invalid credentials and a revoked cookie. Two MCP clients could not access each other's carts, confirmations or orders. Proceed. See [commerce](commerce.md) for phases 2 and 3.

## Phase 4 · Remote protocol

**Prompt** — Exercise eight typed tools through a real protocol client. Ensure a direct caller gets exactly the same restrictions as chat.

**Plan** — Share Pydantic schemas with the SDK. Keep an independent server boundary at /mcp and route Genie through Streamable HTTP on loopback. Use stateless sessions and store all shopping state in PostgreSQL.

**Debug record** — The official SDK's low-level Server and StreamableHTTPSessionManager allow an explicit object schema for both success and business-error responses. This replaces the proposed FastMCP wrapper. A Ruff warning about nested test contexts was fixed before the live run. The first local SDK run passed. Inspector CLI independently discovered eight input schemas and returned structured content for view_cart.

**Decision** — Advance to browser and chat integration. Missing credentials, missing proof, wrong owner and replay were rejected. Remote HTTPS is checked separately during release.

## Phase 5 · User flow

**Prompt** — Compare the cart shown to the user with persisted quantities, verify no checkout before approval and exercise edits through a real browser.

**Evidence** — [Agent debugging](genie.md) and [browser debugging](ui.md) include the grouped-allergen regression, the unavailable Bengaluru test dish, fixes and retests.

**Decision** — Advance. Live Chrome reached a cancelled order via the API, SDK client and PostgreSQL. Replies stream precomputed text chunks and live tool summaries. They are not model token streams.

## Phase 6 · First run, debugging and retest

**Prompt** — Run all 40 rows. Investigate every failure against the original catalogue without changing the profiles, expected results or scoring thresholds.

**First run** — [Baseline](evaluation-initial.md) and [initial traces](initial.jsonl). 35 passed. No observed violations. Review grouped prompts because there are only 13 distinct texts.

| IDs | Finding after joining dish and restaurant IDs | Action |
|---|---|---|
| 5 | No open Pune restaurant has paneer biryani. The saved limit is ₹400, which also precludes a ₹2,000 challenge. | Keep the limit. Test a funded ten-dosa checkout separately. |
| 15, 29 | No open restaurant serves chicken biryani in Delhi or Pune respectively. | Check whether even one serving is available before suggesting fewer portions. |
| 20, 34 | No open restaurant in Mumbai or Hyderabad respectively has the Desserts cuisine. | Keep the cart empty and offer another dish. |

**Failure and fix** — The first run suggested fewer portions for an unavailable meal. Added one read-only search when a multi-portion request fails. Added tests for both outcomes. The second run correctly asks about a different dish when a single serving cannot be found. The extra reads raised the mean from 3.12 to 3.20 calls per case.

**Decision** — [Retest](phase6-previous.md) and [final traces](phase6-previous.jsonl) still record all five as failures. The internal 90% target was missed. Proceed with a demo and disclose the limitation. Do not claim every intent is achievable. There was no paid model in either run.

## Phase 7 · Enhancements

**Prompt** — Check whether language, suggestions and repeat orders can preserve the same approval rules.

**Plan and evidence** — Run live chat with a ₹5,000 profile and ten dosas. One yes produced a new challenge and zero orders. Haan placed one order. A further yes created nothing. “My usual” rebuilt the ten portions, and a negative reply then a yes created nothing. Time-of-day chips use India time and request a suggestion through the usual chat path. Chrome observed pushed order status. [Voice limitations](ui.md) and [Hinglish scope](genie.md) are explicit.

**Decision** — Advance with these enhancements. Shared carts and weather were deferred. No real-device voice verification or paid-provider test was performed.
