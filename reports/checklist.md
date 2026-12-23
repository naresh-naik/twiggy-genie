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

**Decision** — Ready. The public checks later passed on Vercel, as recorded in [hosting.md](hosting.md). The real hidden tests are unknown.

## Public deployment · Broken buttons found and fixed

The remote MCP tests passed while the public web page was unusable. GitHub's tunnel rewrites the browser's origin to https://localhost:8000. The app expected http://localhost:8000 and refused its own app.js with HTTP 403, so no button worked. MCP clients send no Origin header, which is why those tests missed it. The guard now compares host and port and ignores the scheme. tests/test_origin.py covers the rewritten origin and confirms that foreign origins are still refused.

GitHub shows browser visitors a one-time warning page. They must click Continue. MCP clients are not affected.

## Public deployment · Sessions shared between visitors

**Found** — With several browsers active, one customer's cart showed another customer's quantity. A direct check sent requests without any cookie to the public address. Four of twelve returned another visitor's profile. The same check on the local service returned none, so the GitHub tunnel was attaching one visitor's cookie to other visitors' requests. Bearer tokens stayed separate. Port 8000 was made private during the fix.

**Fix** — Cookies are no longer set or accepted. The web app sends a bearer token like any MCP client and reads live order events with fetch, because EventSource cannot send that header. The token is kept in browser storage, which scripts can read, so a content security policy allows only our own script file. The stale-tab protection no longer depends on cookies. The web app always sends a review reference, and an empty one is refused.

**Regression tests** — tests/test_isolation.py interleaves three users with anonymous requests. tests/test_live.py confirms that no session cookie is set or accepted.
