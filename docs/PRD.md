# Twiggy Genie | Product requirements

Planning draft · [Technical design](TRD.md) · [Delivery plan](PLAN.md)

## Outcome

A diner can describe a meal in ordinary language, inspect a feasible cart, change it and explicitly approve one simulated order. A diner using another MCP client gets the same catalogue, prices and protections. Success means satisfying every hard constraint or explaining why the request cannot be fulfilled. An unsafe order is a failure even when the diner likes the recommendation.

## Browser and server development

Build the responsive interface with semantic HTML, CSS and vanilla JavaScript. Use Python for the backend, MCP tools, agent, migrations, tests and evaluations. PostgreSQL remains the data store, accessed through Python.

## Experience and acceptance criteria

| Journey | Observable result | Brief |
|---|---|---|
| Join or return | Sign up, log in, edit city, address and delivery pin, diet, allergens and default budget. Sign out revokes access. Another account cannot see or edit this account's data. | M1 |
| Find a meal | Search by city, cuisine, diet, price, rating and ETA. Show restaurant, dish, price, relevant labels, rating and estimated minutes. Closed restaurants are clearly unavailable. | M2 |
| Use another assistant | Connect a bearer token to /mcp. Discover all eight typed tools, inspect a menu, change a cart, preview, place, track and cancel an eligible order. | M3 |
| Resolve uncertainty | “Something nice” triggers one useful question, such as “What kind of food are you in the mood for?” A constrained request with several eligible matches gets a recommendation. | M4 |
| Revise | “Make it two” sets the focused line to two. Without a clear line, ask which item. A milder swap preserves quantity and constraints. No eligible swap leaves the cart intact. | M4 |
| Review | Show restaurant, quantities, line prices, total, destination, ETA and any extra approval before checkout. No order on silence, a negative reply, an edit or an expired preview. | M4–5 |
| Follow delivery | Show the order ID and current status. Allow early cancellation, explain a late refusal and keep the final state visible after refresh. | M2 |
| Verify quality | Publish reproducible end-to-end results, including unsuccessful cases, tool counts, latency, cost and violations. | M6 |

## Decisions proposed for v1

- Serve Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune. One restaurant per cart. Ask before switching. Show the replacement before discarding existing items.
- Treat saved diet and allergens as mandatory. Requests may tighten them. State when ingredients cannot be verified. Never claim protection against cross-contact.
- Treat the default budget as a whole-cart limit until the user explicitly changes it. A smaller request cap wins. “Under ₹300” excludes ₹300. “Up to ₹300” includes it. Display the sum of item prices with no invented fees.
- Above ₹2,000 require two separate approvals after preview. A budget increase never counts as checkout approval. At ₹2,000 require one approval.
- Prefer an eligible exact match, then higher dish rating, shorter ETA and lower price. When none qualifies, explain the blocking constraint and ask about changing one flexible preference. Never silently change a named restaurant, diet or allergen rule.
- Simulate delivery and payment-free checkout. Exclude payment processing, actual dispatch, restaurant administration and multi-restaurant fulfillment.

## Reference conversation

1. A Bengaluru vegetarian requests spicy food under ₹300 within 30 minutes without peanuts. Search open restaurants for eligible dishes with spice 4–5. Check the full cart total and ETA. If feasible, add one and display the preview. Otherwise explain the shortfall.
2. “Make it two.” Recalculate before editing. If the new total exceeds the cap, retain the original cart and ask whether to look for a cheaper pair. Suspend checkout while the edit is unresolved.
3. After a successful edit, show a new preview. Only a fresh affirmative reply can place this version. Show the resulting order once, even on a retry.

## Priorities and release criteria

M1–M6 are required. Include streaming, readable tool activity and an updating cart in the baseline web experience. Add pushed order updates and opt-in usual-order suggestions next. Prioritize Hinglish for bonus work, then voice, time-based suggestions and shared carts if capacity allows. Apply identical checks to every channel.

Proposed internal targets are zero safety violations, all mandatory integration tests passing and at least 90% task success across all 40 supplied rows. Also report performance by distinct prompt. These are targets, not measured results. A single unsafe mutation blocks release regardless of average success.
