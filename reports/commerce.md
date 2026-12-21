# Phase 2 · Discovery and dietary policy

**Working prompt** — Find a meal in the user’s city that satisfies all filters on one dish. Ensure metadata cannot change the order, and never let narrower request filters relax the profile.

**Plan and implementation** — Use structured catalogue columns and exclude descriptions. Compute travel once per restaurant and evaluate dish price, spice, preparation, diet and allergens together. Return only eligible search results. Menus retain explicit eligibility flags for transparency. The small seed allows one city’s results without pagination.

**Debug log** — Ruff flagged the volume's executable file mode (EXE002), import order, test dictionary constructors and unused fixture bindings. Excluded the file-mode warning in this checkout, organized imports and fixed the fixture code. Lint passed with that exclusion. Functional checks for discovery passed on the first run. No artificial failures were introduced.

**Gate** — Four profile variants passed, including combined price/spice filters with no single matching dish, distance rounding, ETA exclusion and suppression of injected descriptions. All seven allergen exclusions passed at mutation time. Advance to checkout. Authentication and full API integration are tested separately.

# Phase 3 · Cart, checkout and orders

**Working prompt** — Make it impossible for edits, stale approvals, simultaneous requests or simulator restarts to create an unauthorized purchase. Verify the outcome from database state.

**Plan and implementation** — Validate the entire proposed cart before replacing quantities. Persist tighter constraints, a bounded history of 100 request IDs and one expiring challenge digest per cart. Fingerprint the quote, user profile and revision. Above ₹2,000 the first approval rotates the challenge. Consume the final approval in the order transaction. Derive status from persisted placement time and preserve cancellation. Use whole rupees because every source price is integral. Order snapshots and cart contents use JSON in owner-scoped rows in place of the originally proposed separate line tables.

**Debug log** — The default PostgreSQL socket was unavailable. SQLite exercises policy but cannot establish PostgreSQL row-lock behavior. Started a dedicated private Unix socket cluster, supplied a fresh database via TWIGGY_RACE_DB, submitted one confirmation concurrently through two sessions and observed one order plus one INVALID_CONFIRMATION. Repeated in another empty database after lint edits and stopped the cluster. The race test explicitly skips without an isolated database.

**Evidence** — Run python -m pytest -q tests/test_commerce.py with TWIGGY_RACE_DB set to a fresh disposable postgresql+psycopg URL. All 17 cases across both phases passed twice with PostgreSQL enabled. The 16 local cases also pass independently. Coverage includes ₹1,999, ₹2,000, ₹2,001, replay, expiry, changed profile and cart, closure, failed swaps, retries, cross-owner order lookup, timed transitions and cancellation.

**Gate** — Advance to MCP integration. The caller must lock the authenticated user row in the same transaction. Keep PostgreSQL for concurrent operation. Real client, network retry behavior and browser approval remain integration gates.
