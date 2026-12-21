# QA review · checkout and conversation safety

**Decision** — The rebuilt local Docker service passed the tested safety scenarios. Keep the 90% task-success gate open. The public Pages site is a replay and cannot serve remote MCP requests.

**Test prompt** — Try to place an order without reviewing the current cart, race two approvals, change sessions, edit from another tab, and probe allergy, quantity and budget boundaries. Compare the stored order and cart against the visible result.

## Reproduction and retest

The first 14 new checks had seven failures. Four of the next five checks also failed. These 11 failing cases cover six defect groups. Two additional checks for guest restrictions and stale cart edits passed on introduction.

| Priority | Reproduction and earlier behavior | Fix and acceptance evidence |
|---|---|---|
| Critical | With a ₹5,000 limit, order ten dosas and submit two simultaneous yes turns. The queued turn consumed the second challenge before a separate review. | Reject overlaps and compare the pending proof fingerprint at arrival and processing. One challenge remains, no order exists until the next affirmative. |
| High | Preview from one session and send yes using another token for the same user. The second session could approve. | Bind pending chat approval to the originating session digest. A second session cannot approve. |
| High | A tab displaying an older preview had no way to distinguish the new quote. | Browser approvals carry an opaque review reference. A stale reference returns 409. A current reference approves exactly the reviewed quantity. |
| High | “yes?”, “yes??” and “yes please?” each placed an order. | Preserve question marks in the approval check. All three leave order history empty. |
| High | “without peanuts & dairy” and “without dairy/soy” dropped the second exclusion. “no peanuts and no dairy” triggered unnecessary clarification. | Recognize both separators and avoid duplicating exclusion prefixes. Four grouped-exclusion checks pass. |
| Medium | “order -2 dosa” and “order 1.5 dosa” silently became one portion. | Ask for whole portions and leave the cart empty. |

## Evidence

- [Regression tests](../../tests/test_qa.py) run via pytest with BASE_URL and TWIGGY_RACE_DB as specified in the [setup guide](../../README.md). The final Docker run passed 55 tests in 11.75 seconds, including the 21 additions. The race fixture used a fresh PostgreSQL database.
- Chrome exercised signup, quantity changes, stale controls, placement, SSE status and cancellation. The ₹2,720 case required two distinct clicks. The group browser check used two accounts and simulated speech events. The mocked UI and published Pages replay passed at 390 and 1280 pixels.
- Ruff and ESLint passed. An initial QA server launch hit an occupied port. That run was discarded. A separate instance was verified on port 18327 before the final rebuild on port 8078.
- [Evaluation](evaluation.md) and [turn traces](eval.jsonl) cover 40 original rows. IDs 5, 15, 20, 29 and 34 still lack matches. No supplied profiles or expectations were changed. The 35/40 task score is independent of the automated test count.

## Residual risk

Chat locks are process-local. Use one worker. Browser requests require the preview reference. Bearer chat clients should also send review_ref for stale-tab protection. Sequential bare yes messages from the same bearer cannot be distinguished from intentional approvals. External MCP clients must collect human consent. This is a targeted regression pass, not a production security or load certification. Speech hardware, optional paid inference and browsers other than Chrome were not verified.
