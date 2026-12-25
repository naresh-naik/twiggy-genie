# Twiggy Genie architecture

The [technical plan](docs/TRD.md) describes the original proposal. This document describes the implementation.

```text
HTML / CSS / JavaScript
  ├─ POST /api/chat ── Genie ── Python MCP client ──┐
  │    ↑ NDJSON tool, preview, text, done          │
  │                          External client ─────┤
  │                                               ▼
  │                             /mcp Streamable HTTP → Pydantic contracts
  │                                                       │
  ├─ /api/cart and /api/orders ────────────────────────────┤
  │                                                       ▼
  │                                commerce.run → SQLAlchemy → PostgreSQL
  └─ /api/orders/events ← owner-scoped SSE snapshots ← order simulator
```

## What owns each decision

- [auth.py](twiggy/auth.py) stores Argon2 password hashes and SHA-256 digests of random bearer sessions. Browsers and MCP clients both send a bearer header. Cookies are neither set nor accepted, because the GitHub Codespaces tunnel was observed replaying one visitor's cookie to another. The browser keeps its token in localStorage. A script could read it there, so the page renders all data as text and its content security policy only allows our own script file. Each token expires after 24 hours. Logout revokes the presented session. Profile changes increment a revision and clear chat memory.
- [tools.py](twiggy/tools.py) registers input schemas and typed result or error schemas on the official Python SDK. Its low-level Server exposes exactly the eight assignment tools. An invalid argument fails protocol validation. Business rejections are structured results with error and message. No tool accepts a user ID or a price supplied by the caller.
- [commerce.py](twiggy/commerce.py) owns search, cart validation and purchases. It filters one city's small menu in memory after loading candidate restaurant IDs and indexed dish rows. It returns only allowlisted restaurant fields. Descriptions never enter the agent. Menu flags explain ineligibility. A dish must match all active filters together.
- [genie.py](twiggy/genie.py) resolves common English and Hinglish requests, references and quantities. An optional model may map unfamiliar phrases to an allowlisted food. Only code invokes tools. A missing item reference triggers one question. A failed search leaves the cart untouched. Replies stream in chunks after planning. The UI renders untrusted strings through textContent.
- [main.py](twiggy/main.py) binds routes, limits requests, serializes chat turns per account within one worker, schedules the simulator and opens a real MCP connection per turn. Credentials stay out of chat events. Use a trusted internal URL because Genie forwards the current user's token to it.

## Why a confirmation belongs in code

A model instruction cannot make a network retry atomic. The checkout transaction locks the user and cart, verifies a random proof against a digest and expiry, rechecks catalogue policy, and compares a fingerprint of current quote, address and profile revision. At most one active proof exists per cart. A preview supersedes the previous one. Edits invalidate it. The ordinary path commits an immutable order snapshot and clears the cart and proof in the same transaction. A concurrent replay sees no valid proof.

Above ₹2,000 the first approval only creates a fresh second challenge. A second affirmative must supply that new ID and extra_confirmed=true. The second challenge also expires after five minutes. Genie keeps its pending ID in private user state so it survives turns. It never accepts an ID from chat text. External clients must present the user's preview and collect consent themselves. The server can verify the proof sequence, not whether a human saw another client's screen.

Chat approvals are session-bound. The browser echoes the preview event’s review_ref on its affirmative turn. This fingerprint does not authorize MCP placement. Overlapping turns are rejected and the pending reference is checked again inside the per-user lock. The raw confirmation ID stays server-side.

## Data model

```text
users (id) 1 ── * tokens (user_id)
           1 ── 0..1 carts (owner — primary key)
           1 ── * orders (owner)
restaurants (id) 1 ── * dishes (restaurant_id)
```

| Entity | Important fields |
|---|---|
| users | Unique email, Argon2 password hash, profile JSON, profile revision, per-user chat state. Eval-only users have no email/password. |
| tokens | SHA-256 token digest, user foreign key, expiry. |
| restaurants / dishes | Typed location, open status, cuisine and rating; dish diet, allergens, spice, price, prep time and restaurant foreign key. |
| carts | User owner primary key, revision, dish quantities and constraints, hashed group invitation + expiry, confirmation challenge and request history. |
| orders | Order ID, indexed owner/status, placement timestamp and immutable priced snapshot. |

Cart quantities and frozen order lines reference catalogue IDs inside JSON rather than separate line tables. This keeps the small basket update atomic while preserving historical prices. The tradeoff is that item-level analytics need JSON extraction.

## Storage and tradeoffs

Restaurants and dishes use typed, required columns with check constraints. PostgreSQL filters them by city, opening status, rating, cuisine, price and spice. User profiles, conversation state, cart quantities and frozen order lines use JSON columns, because each is read and written as a whole. Keys, owners, status, timestamps and sessions are relational. Whole rupees match the dataset. Quantities prepare in parallel. ETA is the longest preparation time plus rounded-up Haversine travel at 20 km/h. An optional pin overrides the fixed city center. The address string is not geocoded. No taxes, delivery fees, payment calls or real deliveries occur.

The simulator uses elapsed time since placement. It transitions at 15, 45, 90 and 150 seconds. PLACED and ACCEPTED permit cancellation. Restarting catches up from stored placement times. The SSE route checks the current user's orders every two seconds and sends changed snapshots. Reconnection refreshes current state without historical event replay. If the first SSE payload takes longer than 4.5 seconds, the browser switches to an authenticated snapshot every three seconds.

## Operating limits

One application worker keeps the in-memory chat locks and rate limits consistent. PostgreSQL row locks protect commerce independently. Scaling requires shared chat sequencing and throttling. Use TLS, a trusted proxy, database backups, secret management and a retention job before serving real customers. Test identities persist after tokens expire. The sample data cannot establish cross-contact safety. Unsupported allergy wording, ambiguous preferences and multi-item requests can exceed the parser's coverage. Store restrictions in the profile and inspect the quote. No external LLM receives catalogue descriptions, approval IDs or account credentials. If optional inference is enabled, unrecognized user text may go to the configured provider.

## Model assistance and consent

When the rules find no dish or cart line, [planner.py](twiggy/planner.py) asks Gemini, then Groq, to fill in a small form. Its fields are an action, a listed dish, a dish already in the cart, a quantity, a price or time limit, a spice level and whether a restriction was mentioned. The server validates the form, rewrites it as a plain request and passes it through the same rules as typed text. The form has no approve or place action. Restrictions the rules cannot verify stop before the model is called. Malformed output, a rate limit, an outage or a six-second timeout moves to the next model and then to a question. No restaurant description, tool result, token or confirmation proof enters the prompt.

Genie requires an explicit follow-up to add a model suggestion. The order preview and the user's approval are separate steps. The browser binds approval to the displayed review. Concurrent approvals can encounter either HTTP 409 before streaming or a stale review event after acquiring the lock. Both preserve the second challenge. The usual meal is derived from stored orders rather than chat memory, so it survives new sessions and profile changes. Cancelled orders and baskets above ten lines are excluded. Each basket is requoted under the current profile before it is offered, and add_to_cart checks every line again. Order history is an internal read, so the MCP server still exposes exactly eight tools.
