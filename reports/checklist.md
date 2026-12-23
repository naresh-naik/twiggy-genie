# Checklist audit · Clean build and hidden-test rehearsal

**Prompt** — Act as the grader. Build from a clean copy, connect an independent MCP client and attempt fifteen ordering tasks with traps.

## Failures found and fixed

| Finding | Fix |
|---|---|
| Free-text searches such as “spicy paneer”, “biryani chicken” and “south indian dosa” returned nothing | If the exact phrase has no match, search matches each word and turns spice and diet words into filters. Filters can only get stricter. Unrecognized words still return nothing. |
| Tool fields had types but no descriptions | Search, cart edit and order placement fields now describe their use for AI clients |
| Login replied faster for unknown emails | A decoy hash is verified, so timing does not reveal who has an account |
| Docker could not build from the external drive | macOS ._ files are unreadable to Docker there. A clean copy builds. Noted in the README |

The first version of the shellfish test looked for a dish that Bengaluru does not stock. It now uses Chennai.

## Evidence

- The clean copy had no dataset archive. It downloaded and seeded the data, then passed its health check.
- 139/139 tests passed against that build, including the PostgreSQL concurrency test.
- MCP Inspector listed eight tools with input and output schemas, added a dish and received a preview.
- Every allergen, diet, budget, closed-restaurant, injection, replay and cross-user trap was rejected.
- The evaluation repeated at 35/40 with zero observed violations.

**Decision** — Ready locally. The public Codespace still needs this version and a fresh remote check. The real hidden tests are unknown.
