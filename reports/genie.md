# Genie work log

## Phase 5 · Conversation engine

**Prompt** — Build a planner that can safely search, edit, quote and order with nothing except the eight tools. Ensure no model output can authorize payment or placement. Exercise ambiguous turns and changing restrictions.

**Plan and result** — Extract explicit food names, caps, quantities and exclusions. Ask one question when the reference is missing. Use structured MCP results for all mutations. A pending preview is consumed at the start of the next turn. Only a standalone affirmative takes the placement path. A second challenge replaces the original approval reference. The optional model receives only the current unrecognized request and a list of food names for synonym resolution. It receives no menu descriptions or checkout credentials.

**Failure and debugging** — The first unit run had four passes and one failure. “No peanuts and dairy” dropped dairy because only peanuts immediately followed the exclusion trigger. Expanded coordinated restrictions before alias normalization and retained the failing example as a regression test. The next run passed all five cases. A static check also reported import ordering and dictionary style findings. Applied Ruff fixes. The external drive reports executable permission on ordinary files, so EXE002 is a filesystem-specific warning.

**Decision** — Advance to integration. Run python -m pytest tests/test_genie.py. The five tests include parser cases and a scripted conversation with mocked commerce responses. They do not verify model credentials or actual MCP transport. The parser covers common catalogue phrases and can miss unfamiliar wording. Unsupported allergies should be added to profile data where possible.

## Phase 6 · Evaluation runner

**Prompt** — Drive the public HTTP chat endpoint with all supplied profiles, approve only a valid quote, and independently compare persistent orders and cart state to the original catalogue.

**Plan and result** — Run python evals.py with the origin as the optional first argument. Keep answer text, tool names and timing in eval.jsonl. The runner uses separate fresh test users and never forwards expected outcomes to Genie. It compares IDs, dietary metadata, prices, total, relevant delivery time, quantity, availability, challenge stages and quoted lines. Cases with no actionable preview fail conservatively on purchase requests. Phase 6 metrics and the final release decision belong to the integration run in evaluation.md. Only format and import checks ran during runner authoring.

## Phase 7 · Hinglish and repeat ordering

**Prompt** — Accept short Hindi-English requests without weakening approval or budget policy. Allow a user to explicitly request a previous single-item order.

**Checks and decision** — “Veg dosa 300 ke andar bina moongfali” extracts a ₹300 cap, vegetarian diet and peanut exclusion. “Haan” completes a second-stage approval only after a fresh challenge. The same five tests pass after adding suggestion handling. “My usual” submits the previous single line through commerce validation only when the current cart is empty. This is limited phrase support and single-item memory. Full multilingual understanding and complex group reorders are outside the tested scope.
