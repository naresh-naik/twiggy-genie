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
