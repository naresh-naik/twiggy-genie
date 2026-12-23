# Permanent hosting preparation

**Prompt** — Replace the Codespace, which sleeps after 30 minutes, with a permanent free host that needs no card.

**Decision** — Vercel for the app and Neon for PostgreSQL. Render was tried first, but its deploy page asked for a card. Vercel's documentation asks for card details only when upgrading to Pro.

## Problems found before deployment

| Problem | Fix |
|---|---|
| The simulator queried the database every second. At 0.25 CU this needs about 180 compute hours a month against Neon's 100 | It runs only while an order is in progress. Open order streams also skip unchanged reads |
| Vercel has no process running between requests | Reading an order calculates its status from elapsed time |
| Requests may reach different instances | A chat turn never overwrites state that another instance changed. Genie calls MCP in process |
| Vercel ends long requests | Order streams end when idle or after 240 seconds and the browser reconnects |
| The tick that delivered the last order was sometimes not announced, so the page could stay on "out for delivery" | That tick is announced too. tests/test_simulator.py covers it |

## Debugging the test setup

The first two-server run had 15 test failures and scored 10/40 on the evaluation. The test servers closed connections without telling clients. Sending `Connection: close` removed those errors. A later double-submit failure came from reusing its database and passed on an empty one.

## Evidence

Requests alternated between two servers in Vercel mode sharing one PostgreSQL database. All 148 tests passed there and on a normal single server, counting the double-submit rerun. The browser checks passed. The evaluation stayed at 35/40 with no violations.

## Public deployment on Vercel

Live at https://twiggy-genie-lilac.vercel.app in Singapore, beside the database.

| Problem on the first deploys | Fix |
|---|---|
| Vercel served the repository as static files and did not run the app | vercel.json names the fastapi framework |
| The app crashed because Vercel installed from pyproject.toml, which holds only tool settings | .vercelignore leaves it out, so requirements.txt is used. .python-version pins 3.12 |

On the public address 147 tests passed and one was skipped, because the double-submit test needs its own database. Five browser checks and check_remote.py passed. The evaluation stayed at 35/40 with no violations. Chat averaged 824 ms per case with a p95 of 1190 ms.

