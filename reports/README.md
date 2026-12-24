# Phase reports and decisions

[Latest QA review and regression evidence](qa/README.md)

**Update** — [Reopened phases 6–8](followup.md) supersede the original release decision, deployment and bonus scope below.

Each linked entry contains its working prompt, approach, evidence and decision. The workstreams shared contracts and ran in parallel. These are review gates, not a claim that each file was created sequentially.

| Phase | Record | Decision |
|---|---|---|
| 0 · Scope | [Dataset and design review](00-01.md) | Proceed with revised UI stack |
| 1 · Foundation | [Environment and seed](00-01.md) and [migration diagnosis](integration.md) | PostgreSQL verified |
| 2 · Identity and discovery | [Authentication](integration.md) and [policy](commerce.md) | Live isolation passed |
| 3 · Commerce | [Checkout and simulation](commerce.md) | Concurrency, replay, expiry and boundary checks passed |
| 4 · MCP | [Protocol and real clients](integration.md) | Eight typed tools exercised |
| 5 · Genie | [Planner](genie.md) and [Chrome journeys](ui.md) | Grouped exclusions fixed and browser flow passed |
| 6 · Evals | [Initial run](evaluation-initial.md), [diagnosis](integration.md) and [retest](phase6-previous.md) | 35/40. Demo only, target missed |
| 7 · Enhancements | [Language and memory](genie.md), [voice](ui.md) and [integration](integration.md) | Partial bonus scope, device audio unverified |
| 8 · Release | [Packaging and remote access](release.md) | See release limits before submission |

For the walkthrough, start with the two-approval transaction in [architecture](../ARCHITECTURE.md), demonstrate an ambiguous “make it two” with an empty cart, then compare case 15 in [the first trace](initial.jsonl) and [the second trace](phase6-previous.jsonl).

[Phases 9–14 · Local model, QA and release](phase9-14.md)

[Phase 15 · Voice, Hinglish, group quantities and meal ideas](phase15.md)

[M2 commerce regression audit](m2.md)

[M3–M6 verification and ambiguity repair](m3-m6.md)

[GitHub Codespaces deployment](codespaces.md)

[M4 · Multi-turn conversation and confirmation audit](m4.md)

[M5 · Server guardrails and concurrent approval fix](m5.md)

[M6 · Evaluation methodology, verification and failures](m6.md)

[G1–G3 · Streaming, preference memory and live tracking](g1-g3.md)

[Bonus audit · Voice, Hinglish, group orders and meal ideas](bonus.md)

[Checklist audit · Clean build and hidden-test rehearsal](checklist.md)

[Permanent hosting · Vercel and Neon](hosting.md)

[Language model for unusual requests](ai-model.md)

[Claude Code as a real MCP client](claude-client.md)

[Typed catalogue and fair evaluation](typed-catalogue.md)
