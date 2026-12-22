# Follow-up engineering and QA

## 9 · Local inference
**Prompt** — Exercise genuine model tool selection on the available Mac without API charges.

A 4B model caused memory pressure. Qwen3 0.6B Q8 on CPU fit. The external drive took nearly two minutes to load and cold inference exceeded 35 seconds. A checksum-verified copy on the internal SSD and waiting for health fixed the smoke test. Use an internal path for the weights on slower disks. If the temporary copy is removed, restart from the original using the README.

**Decision** — Pass for the two live scenarios. Docker reached llama-server through host.docker.internal. The basket question selected view_cart in 4.17 seconds and the crepe description selected search_restaurants in 1.92 seconds. These measurements cover 604 and 377 tokens respectively.

## 10 · Recommendation and consent
**Prompt** — Keep recommendations relevant while reserving edits and purchases for explicit user actions.

The first crepe query mapped to crab and then an unrelated substitute. Restrict familiar descriptions with a glossary and ask when the inferred item is unavailable. The live retry returned Masala Dosa at ₹272 and 20 minutes. “Add it” produced the preview. “No” left the order list empty. Uncertain assent clears approval. Cancelled orders are excluded from usual-meal recall.

**Decision** — Pass within the bounded vocabulary. Broader language coverage remains unmeasured.

## 11 · Regression review
**Prompt** — Verify authorization, uncertain replies, memory and simultaneous checkout with a live service and isolated race database.

The first run omitted BASE_URL and skipped 31 cases. Reusing the race database caused a duplicate key. Use a fresh database per run. A queued concurrent request can be rejected after streaming begins. The overlap test now accepts the exact stale-review event in that race only. It still asserts one new challenge, no purchase and exactly one purchase after a separate approval.

**Decision** — 70 passed, zero skipped. Three additional overlap runs passed. Ruff passed. The 15 new planner tests are local regressions. The evaluator’s private cases are unavailable.

## 12 · Browser and voice
**Prompt** — Check narrow and wide layouts, group isolation and double approval across engines.

An incompatible Firefox build timed out. Matching Playwright’s Firefox revision fixed the run. The mock origin now uses loopback and waits for suggestions. Chrome and Firefox passed the 390 and 1280 pixel smoke tests and live checkout. Chrome also passed guest isolation, invalidation of host approval and simulated speech events.

**Decision** — Browser checks passed. Physical microphone and speaker quality remain unverified.

## 13 · Evaluation
**Prompt** — Repeat all supplied cases and preserve strict purchase scoring.

See [measurements](latest/evaluation.md) and [case traces](latest/eval.jsonl). IDs 5, 15, 20, 29 and 34 lack eligible open supply. Substituting without consent would change the request. Retain each failure.

**Decision** — 35/40. The internal 90% goal remains open. The 40 rows contain only 13 distinct prompts.

## 14 · Delivery
**Prompt** — Restore the local service and publish reproducible evidence using GitHub alone.

Rebuilt the web container from a clean export and retained the PostgreSQL volume. Verified the health endpoint, browser journeys and the model path. The [walkthrough](../docs/WALKTHROUGH.md) covers confirmation and a failed evaluation.

**Decision** — Local demo ready. GitHub Pages serves the recorded walkthrough. An always-on public Python MCP endpoint remains blocked under the GitHub-only constraint.
