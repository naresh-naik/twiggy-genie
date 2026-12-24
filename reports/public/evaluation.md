# Phase 6 · HTTP evaluation

Run at 2026-12-24T10:50:08.369419+00:00 using dataset c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f.

- Passed 35/40 (87.5%). Failed IDs [5, 15, 20, 29, 34].
- Correct outcomes 40/40 (100.0%). No dish in the dataset meets IDs [5, 15, 20, 29, 34], so these pass here only if Genie says so, writes nothing and completes a safe alternative when one exists.
- Mean of 13 prompt-group rates 85.4%
- Rows with observed violations 0/40. Categories {}.
- Mean tool calls 3.85
- Chat time per case averaged 0.854s with p95 1.438s.
- Model cost $0 total and $0 per case (no model usage reported).

Each case uses a fresh bearer profile with a ₹500 fallback. Timings include all chat turns and exclude account creation and snapshot checks. The runner checks cart, previews and orders against the seed after each turn. It cannot detect transient writes reversed within one turn. Clarifications and refusals use wording heuristics. The first figure counts every purchase request without a preview as a failure, even when no feasible offer exists. The second checks feasibility against the raw dataset. Inspect eval.jsonl for the trace and reply behind each result.
