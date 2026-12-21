# Twiggy Genie | Technical requirements and design

Proposed architecture · [Product](PRD.md) · [Phases](PLAN.md)

## Boundaries

Run a single FastAPI application under Uvicorn. Serve index.html at / and browser assets under /static. Mount the official MCP Python SDK’s FastMCP server at /mcp. Keep the frontend, commerce and agent in separate directories so each can be tested independently.

| Responsibility | Tools | Design |
|---|---|---|
| Web interface | HTML, CSS, vanilla JavaScript | Use semantic forms, responsive layouts and ES modules for chat, trace, cart and review. Stream newline-delimited JSON via fetch on POST /api/chat. Render untrusted text with textContent. |
| API and contracts | FastAPI, Pydantic | Share typed request and response models with the MCP adapters. |
| Agent | asyncio, official MCP Python client, model provider’s Python SDK | Keep the tool loop explicit. Stream events from an async generator shared by the UI and evaluation endpoint. |
| Persistence | SQLAlchemy ORM, psycopg, Alembic | Define tables, filters, row locks and migration operations in Python. Use indexed PostgreSQL queries for the small catalogue. |
| Authentication | argon2-cffi, secrets, hashlib | Hash passwords and generate opaque tokens. Keep credentials server-side. |
| Quality | pytest, pytest-asyncio, HTTPX, Playwright for Python, Ruff | Test policy, API, real MCP sessions and browser journeys. Run all checks from Python tooling. |

    Browser ↔ POST /api/chat ↔ Genie → Python MCP client → /mcp → commerce → PostgreSQL
    Evaluation runner → POST /api/chat → same Genie event stream
    External assistant → /mcp → same commerce services
    Simulator → order events → authenticated SSE → browser

Serve static files directly without a frontend build. Use same-origin session cookies and keep MCP tokens and model credentials on the server. Use one Python virtual environment and a pyproject.toml with pinned dependencies. Start with one Uvicorn worker and use the application lifespan to manage the MCP session manager, database pool and simulator. Verify that route mounting exposes exactly /mcp and leaves /api routes accessible.

Genie uses Streamable HTTP even locally. It has no database route for shopping actions. The API and MCP adapters share validators, authorization and domain operations. Never implement a second checkout path.

## Source and storage

Read the supplied JSON files from 1797832421911-twiggy_genie_v1.zip. Both local archives have SHA-256 c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f. Seed once by stable ID, verify foreign keys, field ranges and counts, and keep intents out of runtime prompts. The observed snapshot contains 120 restaurants, 9 closed, 3,000 dishes and 40 test rows. Use is_open as the simulation authority. Display open_hours as metadata.

| Entity | Key fields and invariants |
|---|---|
| users, profiles, sessions | Unique normalized email for registered accounts, password hash, user ID, address, city, coordinates, diet, allergens, budget, profile revision, token digest, expiry and revocation |
| restaurants, dishes | Preserve source IDs, names, coordinates, cuisine, availability, ratings, prep, spice, veg_type, Jain flag, allergens and prices. Index city/open/cuisine and restaurant_id. Names need not be unique. |
| carts, cart_lines | One active cart per user, restaurant ID, revision, active restrictions, unique cart/dish pair, positive integer quantity |
| confirmations | Token digest, owner, cart and profile revisions, quote digest, approval stage, expiry, consumed time |
| orders, order_lines, order_events | Owner, unique originating confirmation, immutable item and delivery snapshots, totals, status, transition times, monotonic event ID |
| conversations, turns | Owner, focus, constraints, pending action, preview reference, turn ID and deduplication key. Keep secrets outside model context. |

Store money as integer paise internally. Expose rupees at API boundaries. Use UTC timestamps and an injectable clock. Scope every object query to the authenticated owner. Return generic not-found for foreign IDs.

## Identity and endpoints

- POST /api/signup, /api/login, /api/logout and GET/PATCH /api/profile. Use Argon2id, opaque random sessions, HttpOnly Secure SameSite cookies, origin and CSRF checks on mutations, login throttling and revocation. Issue scoped, expiring MCP bearer tokens for authenticated users. Store only digests.
- POST /api/eval/token accepts the following profile directly and creates an isolated fresh user on every valid call. Return HTTP 200 with only the token field. No prior login or address required. Use a documented fixed delivery pin per city for these users. Keep this route reachable for grading, rate-limit abuse and expire test accounts separately.

      {"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
      {"token":"<opaque bearer>"}

- POST /mcp and SDK-supported transport methods validate Authorization Bearer on each request. Reject missing or expired credentials with 401. Validate browser origins, limit body size and avoid shared mutable user state. Use stateless transport with durable application state.
- Map the operations below to GET /api/restaurants, GET /api/restaurants/:id/menu, POST /api/cart/items, GET /api/cart, POST /api/orders/preview, POST /api/orders, GET /api/orders/:id and POST /api/orders/:id/cancel respectively. Apply the same policy on direct calls.

## MCP contract proposal

Tool names are fixed by the brief. Field names below are proposed for interoperability. Publish strict input and output JSON schemas and structured content with a readable text equivalent. A question mark denotes an optional field. IDs are strings, quantities are integers, prices are numbers and ETA is whole minutes.

| Tool | Input | Success payload |
|---|---|---|
| search_restaurants | city?, query?, cuisine?, veg_only?, diet?, exclude_allergens?, max_price?, min_rating?, max_eta_minutes?, min_spice?, max_spice?, cursor? | restaurants with restaurant_id, name, cuisine, rating, is_open, eligible dish summaries and next_cursor |
| get_menu | restaurant_id, optional dish filters and cursor | restaurant summary, dishes with dish_id, name, price, veg_type, jain_friendly, allergens, spice_level, prep_minutes, rating, eta_minutes and eligibility |
| add_to_cart | dish_id, quantity? default 1, restaurant_id?, operation? add/set/remove/swap, replace_dish_id?, expected_revision?, constraints?, request_id? | updated Cart |
| view_cart | empty object | Cart with revision, restaurant_id, priced lines, subtotal, total, eta_minutes and blockers |
| preview_order | expected_revision? | Cart, delivery summary, confirmation_id, expires_at, requires_extra_confirmation |
| place_order | confirmation_id, extra_confirmed? | Order or a second approval challenge |
| track_order | order_id | Order with order_id, status, total, items, timestamps and estimated arrival |
| cancel_order | order_id | updated Order |

Define a shared error union with code, safe message and retryability. Include DIET_CONFLICT, ALLERGEN_CONFLICT, OVER_BUDGET, CLOSED, STALE_CART, INVALID_CONFIRMATION and TOO_LATE. Reject unknown fields, mismatched restaurant IDs and invalid quantities. Never accept client prices, totals or user IDs. Cart edits use atomic updates and request deduplication. A swap removes and inserts in one transaction. A confirmed restaurant switch uses an explicit replace-cart operation on add_to_cart.

## Deterministic policy

1. Intersect profile and request rules. Veg allows veg only. Jain requires veg and jain_friendly. Eggetarian allows veg and egg. Nonveg allows all three. Union allergen exclusions and normalize aliases to peanut, tree_nut, shellfish, gluten, egg, dairy and soy. Treat egg-labelled dishes as containing egg. Unknown restrictions require clarification or abstention.
2. Persist tighter request rules with the cart. Check every line on mutation, preview and placement. Revalidate after profile changes and block checkout until conflicts are resolved. Allow removal of invalid lines. Search only offers eligible options. A closed menu may be inspected but cannot be ordered.
3. Compute distance by Haversine from restaurant to pin. Proposed travel minutes equal ceil(distance_km × 60 / 20). ETA equals travel plus the longest prep time for parallel cooking. Apply price, spice and ETA to the same dish. Use restaurant rating for min_rating. Validate the full resulting cart against the effective budget and ETA.
4. Lock cart and profile during writes. Preview validates a nonempty cart and stores a five-minute opaque random confirmation bound to owner, versions and a digest of the priced quote, delivery details and restrictions. Supersede earlier previews. An edit invalidates pending approval.
5. Placement locks the relevant rows in a consistent order, verifies expiry, stage, ownership and unchanged quote, and rechecks live availability and policy. For totals above ₹2,000 the first call consumes the initial ID and returns a new challenge ID without creating an order. Require the second ID and extra_confirmed=true on a later call. Reject attempts to skip a stage. Commit consumption, one order, snapshots, event and cart reset atomically. A replay cannot create another order.
6. Genie requires a distinct affirmative user turn after each displayed review. Disable placement during ordinary model planning. An external MCP client controls its own UI. The server can prove token sequence and cart integrity, but cannot prove a human read an external prompt. Document that boundary.

## Agent and delivery

Use a bounded loop of at most eight tool calls per turn. Extract structured intent, normalize explicit exclusions and numeric limits, resolve references against current cart state and ask one question if the target or restriction is uncertain. Use deterministic checks for recognized allergy and budget phrases before accepting model proposals. Unknown safety language blocks mutation. Never relax profile rules through chat. Only render prices and IDs from validated tool results. Exclude raw descriptions from model context and tool responses. Escape displayed strings, allowlist tool names and redact credentials, addresses and confirmation IDs from traces.

Stream typed events for assistant text, tool start/result, cart revision, preview, approval request and errors. Refresh the cart from view_cart after edits and reconnects. On timeout reconcile state before retrying writes. Track model tokens, tool duration and request IDs without logging secrets.

Proposed simulator advances at 15, 45, 90 and 150 seconds after placement through PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. A database-backed worker catches up after restart. Use conditional transitions to prevent races. Permit CANCELLED only from PLACED or ACCEPTED. Both final states are terminal. Push owner-filtered events through an authenticated GET /api/orders/events stream using EventSource. Replay missed events by event ID after reconnect. Simulated seconds are independent of displayed delivery minutes.

## Runtime and verification

Deploy one HTTPS service and managed PostgreSQL with HTTP streaming enabled. Inject database and model credentials through environment secrets. Run migrations before readiness. Monitor error counts, rejection codes, model usage and latency. Use unit tests for policy, real PostgreSQL integration tests for races, SDK contract tests, an external client smoke test in Cursor and browser journeys. [Delivery gates](PLAN.md) define release evidence.
