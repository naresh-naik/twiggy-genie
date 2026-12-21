# Browser work log

## Phase 5 · Frontend

**Prompt.** Build a responsive meal assistant in semantic HTML, CSS and vanilla JavaScript. Keep checkout on the server. Show tool activity, a priced live cart, order review and an editable profile. Render every catalogue value as plain text.

**Plan and execution.** Implemented the sign-in and preference dialog, suggestion buttons and responsive chat shell. Added incremental NDJSON parsing, cart quantity controls, preview actions and owner-scoped order updates via EventSource. Kept the server as the source of totals and approval state.

**Debug record.** The initial preview lacked the restaurant name. Inspection of the commerce payload showed restaurant_name was available, so I added it to both cart and review. Playwright expected Chromium build 1260 but only 1254 was cached. Switched the smoke script to installed Google Chrome. Ruff reported import ordering, executable file metadata on the external volume and late-bound error capture. Sorted imports, added a Python shebang and bound each page's error list to its callback.

**Checks.** Run node --check static/app.js and python tests/ui_smoke.py with Playwright and Chrome installed. Both viewport widths (390 and 1280) passed the mocked login, suggestion, stream and review scenario. The test verifies a simulated HTML dish name stays text and checks for page errors and horizontal overflow.

**Decision.** Advance to backend integration. Mocked browser tests do not establish end-to-end server behavior.

## Phase 7 · Voice

**Prompt.** Provide optional voice input and spoken replies without letting transcription place orders automatically.

**Plan and execution.** Feature-detect speech recognition and synthesis separately. Dictation fills the composer. The user must send the transcript. A read-aloud control speaks a completed response only on request.

**Debug record.** Code review caught stale listening text after recognition ended. Reset it to a review reminder while retaining permission errors. Unsupported browsers retain keyboard input.

**Decision.** Syntax and fallback checks pass. Microphone accuracy and audible playback remain unverified on a real device. Browser speech services may process audio remotely.

## Phase 5 · Live browser integration follow-up

**Prompt.** Check the real FastAPI → MCP → commerce path through Chrome. Sign up a fresh synthetic customer, order one meal, change quantity, verify stale controls are disabled, approve once, inspect live status, then cancel.

**Failure and diagnosis.** The first assertion expected one paneer biryani in Bengaluru. Both “Order a vegetarian paneer biryani” and “Order paneer biryani” produced zero results. Joining all supplied dish IDs to the restaurants by city confirmed zero paneer biryanis in Bengaluru. The empty cart was correct. I changed the success fixture to a vegetarian dosa, keeping the location unchanged. I also spaced the approval buttons apart after inspecting the review text.

**Verification and gate.** Run python tests/ui_live.py with a local server at port 8000 and Google Chrome installed. The test creates a synthetic account and a cancelled simulated order. Chrome showed one ₹272 dosa, then two totalling ₹544. It disabled the old confirmation, showed no order before approval, emptied the cart after approval, received PLACED and then CANCELLED via live tracking, and recorded no page exceptions. This live journey passed. The earlier offline test remains useful for viewport and text escaping checks.
