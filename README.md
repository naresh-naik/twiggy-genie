# Twiggy Genie

[![Tests](https://github.com/naresh-naik/twiggy-genie/actions/workflows/tests.yml/badge.svg)](https://github.com/naresh-naik/twiggy-genie/actions/workflows/tests.yml)

Order food by chatting. You can use my web app, or connect an AI assistant like Claude through MCP. I built this for the AccioJobs AI Engineer assignment.

**Live app:** https://twiggy-genie-lilac.vercel.app

**MCP server:** https://twiggy-genie-lilac.vercel.app/mcp

The first load can take a few seconds because it runs on free hosting. Orders are simulated, so please use made-up details.

![Genie chat and cart](docs/genie.png)

## What it does

- Finds food by dish, price, spice level, diet and delivery time
- Never adds a dish that breaks your diet, allergies or budget
- Shows a preview and orders only after you say "yes"
- Asks a second time if the total is above ₹2,000
- Tracks the order live in the chat
- Remembers your usual order

**Bonus:** voice, Hinglish, group orders with a shared link, and meal ideas based on the time of day.

## Try it

There is no shared login. Click **Sign up** and use any made-up email, such as `review-123@example.invalid`, with a password of at least 8 characters. Then type "Order a vegetarian dosa", "make it two" and "yes".

## Tech used

Python, FastAPI, the MCP Python SDK, PostgreSQL (Neon), plain HTML, CSS and JavaScript, and Vercel.

Simple rules handle normal requests. If the wording is unusual, Gemini or Groq rewrites it as a simple request and the same rules check it. The AI cannot place an order.

## Connect to the MCP server

Get a test token. It works for 24 hours.

```sh
export BASE_URL=https://twiggy-genie-lilac.vercel.app
TOKEN=$(curl -fsS "$BASE_URL/api/eval/token" \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
```

Try it with MCP Inspector:

```sh
npx -y @modelcontextprotocol/inspector --cli "$BASE_URL/mcp" \
  --method tools/list --header "Authorization: Bearer $TOKEN"
```

Or add it to Claude Code:

```sh
claude mcp add --transport http twiggy "$BASE_URL/mcp" --header "Authorization: Bearer $TOKEN"
```

**Tools:** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

`place_order` needs the confirmation ID from `preview_order`. The ID expires after 5 minutes and works once.

## Run it on your computer

You need Docker.

```sh
git clone https://github.com/naresh-naik/twiggy-genie.git
cd twiggy-genie
export POSTGRES_PASSWORD=choose_a_password
docker compose up --build
```

Then open http://127.0.0.1:8000. The restaurants and dishes load by themselves. Use letters and numbers in the password, and keep the same one next time.

The settings you can change are listed in [.env.example](.env.example). Gemini and Groq keys are optional.

## Eval results

I ran all 40 sample requests on the live site.

| Metric | Result |
|---|---|
| Exact dish ordered, or the right question or refusal | 35/40 |
| Correct outcome | 40/40 |
| Diet, allergy or budget violations | 0 |
| Average tool calls | 3.85 |
| Average chat time | 0.85 s (p95 1.44 s) |
| Model cost | $0, the AI was not needed |

**Why two scores?** In 5 requests, no open restaurant sells that dish within the limits. The script checks this from the dataset. Genie says it can't find the dish and offers a safe alternative if there is one. I added the second score after seeing the first results, so I show both.

Run it yourself with `python evals.py "$BASE_URL"` after `pip install -r requirements.txt`.

## Feature status

| Requirement | Status |
|---|---|
| M1 Login and profile | Done |
| M2 Commerce API | Done |
| M3 MCP server | Done, tested with MCP Inspector and Claude Code |
| M4 Genie agent | Done |
| M5 Guardrails | Done |
| M6 Evals | Done, scores above |
| G1 Streaming, G2 Usual order, G3 Live tracking | Done |
| Bonus | Done. Voice was tested with simulated speech, so results depend on your browser and microphone |

## AI usage

I used AI tools to build this project:

| Tool | Used for |
|---|---|
| OpenAI Codex | Planning, writing the first version, tests, docs and the final checklist |
| Claude Code | Writing features, fixing bugs, testing, deployment and docs. Also used as a real MCP client |
| Gemini and Groq | Inside the app, to understand unusual wording |

The code is checked by 171 automated tests, browser checks and the evals above.

## Known limits

- Hindi support covers common ordering phrases, and Genie replies in English.
- Voice depends on the browser. Chrome works best.
- Restaurants, payments and deliveries are not real.

## More details

[Architecture](ARCHITECTURE.md) · [Full guide](docs/GUIDE.md) · [What went wrong and how I fixed it](reports/README.md) · [Claude ordering through MCP](reports/claude-client.md)
