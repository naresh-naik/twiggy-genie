# Phase 15 · Bonus experiences

**Prompt** — Verify voice in and out, mixed-language ordering, multi-portion guest additions and meal-time suggestions while preserving explicit approval.

## Implementation and checks

- The microphone fills an editable draft. Automatic playback is opt-in. Starting dictation stops ongoing playback. Chrome with simulated recognition and synthesis verified the Hindi transcript, zero cart count before Send, automatic playback, Stop audio and manual replay.
- Python normalizes a small vocabulary before constraint parsing. Unsupported Devanagari words trigger clarification. Approval is checked against the original utterance. In a live six-turn chat, a ₹272 dosa became two for ₹544. “हाँ?” cleared the approval. Review followed by “नहीं” left zero orders.
- The server bounds guest quantities by remaining budget, line capacity and a ten-unit request limit. The transaction rechecks the cart. Two Chrome accounts verified a guest adding two portions, host count increasing from one to three, stale approval disabled and revoked invitation rejected.
- The browser clock test exercised all five India-time meal periods. Meal suggestions use the existing read-only search path. Actual availability is checked on click.

## Debug log and decision

The browser test initially tried to invoke a module-private function. It now controls browser time and triggers the same visibility event used when returning to the tab. A suite launched during Docker startup saw connection failures. After health responded, the new run used a fresh PostgreSQL race database and passed all 80 tests. Chrome passed both 390 and 1280 pixel checks, live signup, editing, two approvals and cancellation. Ruff lint and JavaScript syntax checks passed.

**Decision** — Pass for the local demo. The [40-case evaluation](latest/evaluation.md) retains five strict purchase failures. Hardware audio and cross-device invites remain unverified. Loopback links work only on the host computer. Browser speech support varies. Time of day satisfies the selected suggestion variant.
