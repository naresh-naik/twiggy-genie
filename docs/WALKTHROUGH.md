# Walkthrough script

## 1. A realistic request

Use a synthetic Bengaluru vegetarian account, peanut exclusion and ₹5,000 profile budget. Ask for something spicy under ₹300 in 30 minutes. Show the trace and compare the quoted ETA, price and spice with the request. Try “make it two”. If the total exceeds ₹300 the prior cart remains intact. The smaller per-order cap survives a quantity change.

## 2. Ask versus act

With no focused line, “make it two” needs clarification. With one line it is a set operation. A model-derived suggestion requires “add it” before cart mutation. Neither a suggestion nor an uncertain “yes?” places an order. Explicit approvals are checked in code. Removing the last line clears request-scoped limits.

## 3. The confirmation boundary

Order ten dosas on an empty cart. Show the first approval changing the challenge while the cart stays full. “Haan” approves the second challenge. Explain why transaction locks, a five-minute proof, the profile revision and quote fingerprint matter. An edit invalidates the original quote. A prompt cannot make concurrent database writes atomic. External assistants collect consent in their own UI.

## 4. Failure worth discussing

On the first QA run, overlapping approvals could advance both purchase stages. The fix rejects concurrent turns and checks the review fingerprint again under the chat lock. A browser tab must present its displayed review reference. A different session cannot use the pending chat approval. Run tests/test_qa.py to demonstrate the regression.

For the evaluation walkthrough, compare Delhi case 15 before and after recovery. The dataset has no matching open biryani vendor. The original response suggested reducing quantity. A second search showed that even one serving was unavailable. The updated agent offers a substitute for two, requests an opt-in and preserves the original strict failure.

## 5. Deployment limits

GitHub Pages shows recorded journeys. The Python API, live MCP server, model and PostgreSQL require a running machine. A loopback URL cannot be reached from the grader's machine. Use the local Inspector commands in the README to demonstrate the protocol. Do not present a replay as hosted inference.

## Short answers

**Why does the confirmation ID live in code?** A prompt is a request and a model can be talked out of it. The server creates a random ID, stores only its hash, ties it to the exact cart, price, address and profile, and expires it after five minutes. Any edit cancels it and it works once. A model that skips the preview has no valid ID to send, so no order is possible.

**How does the agent decide to ask or act?** It acts when one dish or cart line clearly matches and every limit is understood. It asks one question when the dish is missing (“something nice”), the target is unclear (“make it two” with an empty cart), there is a choice (“dosa or idli”), or a restriction cannot be verified (“no sesame”). Reads and previews happen freely. Orders always need a yes. 

**Where is the AI model?** Rules handle clear requests, because they are fast, free and predictable. A model helps when the rules are stuck, for example “a crispy fermented Indian crepe”. It rewrites the request as “order 1 dosa” and the rules check it like typed text. A new dish still needs “add it” and every order needs a yes. The model has no way to approve.

**One eval failure and the change.** Case 15 asks for chicken biryani for two in Delhi. Genie used to suggest fewer portions, although even one was unavailable. It now checks a single portion first and offers a real alternative. It still fails the strict score, because the requested dish was not ordered. The second score, correct outcomes, passes it after checking the raw dataset and completing the alternative. Quote both, 35/40 strict and 40/40 correct outcomes.
