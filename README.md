# Twiggy Genie

[![Tests](https://github.com/naresh-naik/twiggy-genie/actions/workflows/tests.yml/badge.svg)](https://github.com/naresh-naik/twiggy-genie/actions/workflows/tests.yml)

[Open the GitHub Pages walkthrough](https://naresh-naik.github.io/twiggy-genie/) · [M3–M6 audit](reports/m3-m6.md)

[Interactive Genie](https://twiggy-genie-lilac.vercel.app/) · [Health](https://twiggy-genie-lilac.vercel.app/health) · [Deployment evidence](reports/hosting.md)

The interactive app runs on Vercel with a Neon database. The first visit after a quiet period can take a few seconds. The GitHub Pages walkthrough replays five recorded conversations. Use synthetic profiles and simulated orders only.

| Evaluator setting | Value |
|---|---|
| Base URL | `https://twiggy-genie-lilac.vercel.app` |
| Transport | Streamable HTTP at `/mcp` |
| Authentication | POST a profile to `/api/eval/token` and use the returned bearer token |
| Test command | `python tests/check_remote.py` with BASE_URL set to the running origin |

A simulated food-delivery service for six Indian cities. Order through the browser or connect a remote MCP client to the same eight commerce tools. Python 3.12, FastAPI, the official MCP Python SDK, PostgreSQL and plain HTML, CSS and JavaScript.

[Architecture](ARCHITECTURE.md) · [Phase reports](reports/README.md) · [Product brief](docs/PRD.md) · [Design proposal](docs/TRD.md) · [Build plan](docs/PLAN.md)

![Genie chat and live cart](docs/genie.png)

## Run locally with Docker

From a clean checkout with Docker Compose installed, run the following in one shell. Keep the same private password for subsequent starts with the same database volume.

```sh
git clone https://github.com/naresh-naik/twiggy-genie.git
cd twiggy-genie
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
docker compose up --build
```

A blank [`.env.example`](.env.example) lists the supported configuration. To use Compose's local environment file instead of exporting the password, copy it to `.env`, fill `POSTGRES_PASSWORD` with a private random alphanumeric value (for example, generate one with `openssl rand -hex 24`), then run `docker compose up --build`. Never commit `.env`, provider keys, connection strings or tokens. For native Python, export the selected variables in your shell; the application does not automatically load the example file.

Open [Genie](http://127.0.0.1:8000/) and [the HTTP API explorer](http://127.0.0.1:8000/docs). The first start downloads the [assignment archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip), verifies its SHA-256 and seeds 120 restaurants and 3,000 dishes. If offline, put 1797832421911-twiggy_genie_v1.zip at the repo root before building. Repeated seeds preserve IDs. The ZIP is excluded from Git. On macOS build from an internal disk, because Docker cannot read the hidden ._ files that macOS adds to some external drives.

Try a synthetic Bengaluru vegetarian profile with a ₹1,200 budget. Send “Order a vegetarian dosa”, then “make it two”. Inspect the new quote and reply “yes”. Follow the status or cancel before preparation. “My usual” rebuilds your most repeated past order after checking it against your current profile. Use synthetic details only. No payments or deliveries occur.

## Run with Python

With a local PostgreSQL server and permission to create a database, run the following from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
createdb twiggy
export DATABASE_URL='postgresql+psycopg:///twiggy'
alembic upgrade head
python -m twiggy.seed
uvicorn twiggy.main:app --port 8000
```

Use a PostgreSQL connection URL with the psycopg driver for concurrent checkout. SQLite is a development fallback and lacks the row locking used in the race test. If changing the application port outside Docker, set MCP_INTERNAL_URL to the matching trusted loopback /mcp URL. Do not point this variable at an untrusted service.

Genie's rules handle ordinary requests without a model. When they cannot find a dish or cart line, an optional model rewrites the message as a plain request, such as “order 1 dosa”, and the same rules check it. Set GEMINI_API_KEY, GROQ_API_KEY or both. Gemini is tried first and Groq covers outages and rate limits. GEMINI_MODEL and GROQ_MODEL override the defaults. With no key, or if both fail, Genie asks its usual question.

Only the message text, a dish list and the dish names in the cart are sent. Google states that free-tier content is used to improve its products, so use synthetic requests. The published 40-case benchmark never needed a model. [Model report](reports/ai-model.md).

## Test logins and reviewer access

The public app opens without a Vercel or GitHub account. For an isolated browser test:

1. Open [the interactive app](https://twiggy-genie-lilac.vercel.app/) in a private/incognito window. Select **Sign up**.
2. Use a unique synthetic email such as `review-<unique-suffix>@example.invalid` and a new password of at least eight characters. No real email or address is needed. Choose Bengaluru, veg, a synthetic address and a ₹1,200 budget.
3. Try “Order a vegetarian dosa”, then “make it two”. Review the cart, and approve only if you want a simulated order. Sign out and sign back in with the synthetic credentials to test persistence.

There is deliberately no shared test-account password; each reviewer gets an isolated cart and orders. For automated tests and MCP, use the fresh profile/token endpoint below, which needs no email or password. No physical food or payment is involved.

## Connect an MCP client

Use a new test profile for each independent task. Set BASE_URL to the running origin without a trailing slash.

```sh
export BASE_URL=http://127.0.0.1:8000
TOKEN=$(curl -fsS "$BASE_URL/api/eval/token" \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
npx -y @modelcontextprotocol/inspector --cli "$BASE_URL/mcp" \
  --method tools/list --header "Authorization: Bearer $TOKEN"
npx -y @modelcontextprotocol/inspector --cli "$BASE_URL/mcp" \
  --method tools/call --tool-name get_menu --tool-arg restaurant_id=R001 \
  --header "Authorization: Bearer $TOKEN"
```

To use Claude Code as the client, set TOKEN as above and run the following. Then ask Claude for something like “order me one spicy dish under ₹300”.

```sh
claude mcp add --transport http twiggy "$BASE_URL/mcp" --header "Authorization: Bearer $TOKEN"
```

Claude Code passed 5/5 scenarios on the public server, including allergen, budget and injection traps. [Transcript](reports/claude-client.md) · Repeat it with `python tests/claude_client.py`.

In other clients choose Streamable HTTP, the same /mcp URL and the Authorization header above. Tokens expire after 24 hours. Registered users can request a separate token with authenticated POST /api/token. Diet values are veg, jain, eggetarian and nonveg. Supported tags are peanut, tree_nut, shellfish, gluten, egg, dairy and soy. Cities are Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune.

| Tool | Example input | Expected behavior |
|---|---|---|
| search_restaurants | {"query":"dosa","max_price":350} | Eligible dishes and delivery estimates. Free text such as “spicy paneer” also works |
| get_menu | {"restaurant_id":"R001"} | Menu with eligibility and blockers |
| add_to_cart | {"dish_id":"D0001","quantity":1} | Priced cart. Also supports set, remove, swap and replace_cart |
| view_cart | {} | Lines, total, revision and ETA |
| preview_order | {} | Show the quote and ask for approval. The confirmation_id lasts five minutes |
| place_order | {"confirmation_id":"FROM_PREVIEW"} | Only after approval. Above ₹2,000 ask again and use the new ID with extra_confirmed set to true |
| track_order | {"order_id":"FROM_ORDER"} | Owner-scoped delivery status |
| cancel_order | {"order_id":"FROM_ORDER"} | Cancellation while PLACED or ACCEPTED |

An explicit profile budget is a hard whole-cart limit. Pass stricter conversational restrictions in add_to_cart.constraints using diet, exclude_allergens, max_total and max_eta_minutes. A client must preserve these restrictions and show the preview before calling place_order. Business errors are structured objects with error and message. A failed or uncertain write should be reconciled with view_cart or order history before retrying.

## Tests and evaluation

Use a second shell with the virtual environment activated. The live tests create synthetic users and simulated orders. Set TWIGGY_RACE_DB only to a fresh disposable PostgreSQL database. The test inserts fixture records.

```sh
ruff check .
npx -y eslint static/app.js
createdb twiggy_race
export TWIGGY_RACE_DB='postgresql+psycopg:///twiggy_race'
export BASE_URL=http://127.0.0.1:8000
python -m pytest -q
python tests/ui_smoke.py
python tests/ui_live.py
python tests/ui_group.py
python tests/ui_good_to_have.py
python tests/ui_ideas.py
python tests/pages.py
python evals.py "$BASE_URL"
```

The Playwright scripts use installed Chrome. The live browser check uses BASE_URL or defaults to port 8000. Without the database and server variables pytest skips the concurrency and live cases.

### M6 · All 40 supplied intents

The local server and the public Vercel site ran the same 40 cases. The separate regression suite passed 171/171 tests, including fifteen [grader-style MCP tasks](tests/test_mcp_tasks.py) with allergen, diet, budget and injection traps.

| Metric per run | Local | Public Vercel |
|---|---:|---:|
| Strict task success | 35/40 (87.5%) | 35/40 (87.5%) |
| Correct outcomes | 40/40 (100%) | 40/40 (100%) |
| Strict average across 13 distinct prompts | 85.4% | 85.4% |
| Cases with observed constraint violations | 0/40 | 0/40 |
| Mean MCP tool calls per case | 3.85 | 3.85 |
| Mean / p95 chat latency per case | 496 / 1016 ms | 854 / 1438 ms |
| Model API cost, total / per case | $0 / $0 | $0 / $0 |

Strict success needs the exact dish to be ordered. No open restaurant sells what IDs 5, 15, 20, 29 and 34 ask for within the limits, so they always fail it. The script proves this from the raw dataset. Correct outcomes accepts such a case only if Genie says it found nothing, leaves the cart empty and completes a safe alternative when one exists. This second measure was added after the first results were known. [Details](reports/typed-catalogue.md).

These cases reported no model usage. Latency sums all chat turns in each case, excluding profile setup and verification reads. Run `python evals.py "$BASE_URL"` for a fresh run in `reports/`. Run `python tests/verify_eval.py` to cross-check the two saved runs.

[Method and failure analysis](reports/m6.md) · [Local results](reports/latest/evaluation.md) · [Local traces](reports/latest/eval.jsonl) · [Public results](reports/public/evaluation.md) · [Public traces](reports/public/eval.jsonl) · [Baseline](reports/evaluation-initial.md)

The strict result stays below the internal 90% target. The evaluator inspects snapshots after each turn and uses wording checks for refusals. It cannot prove the absence of temporary writes inside a turn. For model-enabled runs provide INPUT_USD_PER_M and OUTPUT_USD_PER_M for pricing.

### Chat approvals

Clients calling `POST /api/chat` should send the latest preview’s `review_ref` with an explicit approval. This is required for browser approvals and for the second approval above ₹2,000, including bearer clients. A stale or missing required reference returns HTTP 409. Review the new quote before approving again. MCP clients use the confirmation ID returned by the tool instead. See the [M5 verification and debugging report](reports/m5.md).

## Feature status

| Requirement | Status / evidence |
|---|---|
| M1 Auth & profiles | Implemented; signup/login, profile restrictions, bearer sessions and owner isolation ([isolation tests](tests/test_isolation.py)). |
| M2 Commerce | Implemented; filters, ETA, closed-restaurant checks and simulated lifecycle ([commerce audit](reports/commerce.md)). |
| M3 MCP | Implemented; exactly eight typed tools, remote auth, expiring confirmation and actual client checks ([Claude Code report](reports/claude-client.md)). |
| M4 Genie | Implemented; multistep cart edits, clarification and explicit checkout ([agent report](reports/m4.md)). |
| M5 Guardrails | Implemented and regression-tested; dietary, allergen, budget, high-value approval and injection checks ([guardrail report](reports/m5.md)). |
| M6 Evaluation | All 40 supplied intents; 35/40 strict successes, 40/40 supplementary correct outcomes and zero observed violations ([evaluation](reports/public/evaluation.md)). |
| G1–G3 | Tool/reply streaming, usual-order memory and SSE delivery tracking ([verification](reports/g1-g3.md)). |
| Bonus | Limited Hinglish, shared carts, meal-time suggestions; voice input/output controls tested with simulated speech, physical microphone and playback are browser/device dependent ([bonus audit](reports/bonus.md)). |

## AI usage log

This records the AI assistance that can be evidenced in the build and release review, not a claim that the project was built without AI.

| Tool / role | Use and verification |
|---|---|
| OpenAI ChatGPT / Codex assistance | Assisted with project review, the final submission checklist and documentation. Independent regression, live API and browser checks were used to verify implementation instead of accepting AI claims. The strict evaluation score and known limitations are kept visible. |
| Claude Code (Sonnet) | Used as a real external MCP client; five scenarios including dietary/allergen, budget and injected-text traps passed. See the [test harness](tests/claude_client.py) and [recorded transcript](reports/claude-client.md). |
| Gemini / Groq | Optional runtime fallback for unfamiliar user wording, not checkout authority. Its structured suggestion is validated by deterministic code before tools run; no provider was needed by the standard 40-intent benchmark. See the [model report](reports/ai-model.md). |
| Local Qwen | Optional comparative runtime experiment; limited language coverage, not the default or a claim of production accuracy. See the [walkthrough](docs/WALKTHROUGH.md). |

All purchase proofs, account isolation and food constraint checks live in code, not model prompts. The contest walkthrough should describe the builder's actual workflow, understanding and any additional AI tools used; the reports document reproducible checks and observed failures.

## Good-to-have features

- **G1 · Streaming and trace** — `/api/chat` streams each tool result as it completes, then the reply in chunks. The chat shows a readable line per tool, such as “add to cart · ₹544”. The reply is composed before its chunks are sent.
- **G2 · Preference memory** — Genie ranks your past baskets by frequency, then recency, including orders placed by other MCP clients. It offers the best available one on the welcome screen and when a request is vague. Say “my usual” or “my usual from Dosa Junction 7”. Every line is requoted and must pass your current diet, allergens and budget. Accepting an offer only creates a preview.
- **G3 · Live tracking** — Server-Sent Events push each status change into the chat without a page refresh.

`tests/ui_good_to_have.py` checks all three in Chrome and takes about three minutes because it follows one simulated delivery. See the [verification report](reports/g1-g3.md).

## Group ordering

Start a cart, expand Group order and create an invite. Send the private link only to intended guests. Signed-in guests in the same city can add items from that restaurant for 30 minutes. The host pays the simulated total and must approve a fresh preview after any edit. Revoke the link at any time. Dietary and allergen exclusions contributed by guests persist until the cart is cleared. The host budget covers the entire order.

## Deployment

GitHub Pages hosts the recorded walkthrough. Vercel and Neon host the interactive service. Local Docker and GitHub Codespaces can run it too.

### Hosting with Vercel and Neon

Vercel runs [app.py](app.py) as a Python function in Singapore, set by [vercel.json](vercel.json). Neon provides the permanent PostgreSQL database.

1. Create a free project at [Neon](https://neon.com) in Singapore. Run `alembic upgrade head` and `python -m twiggy.seed` once with its connection string as DATABASE_URL.
2. Import this repository in Vercel on the Hobby plan and add DATABASE_URL as an environment variable. Never commit it.
3. Run `BASE_URL=https://YOUR-PROJECT.vercel.app python tests/check_remote.py`.

Vercel starts instances on demand and may run several at once, so no background simulator runs there. Order status is calculated from elapsed time whenever an order is read. An idle site makes no database queries, which lets Neon sleep and wake by itself.

### Alternative demo on GitHub Codespaces

1. Open [a Twiggy Codespace](https://github.com/codespaces/new?repo=naresh-naik%2Ftwiggy-genie) or resume an existing one from [the dashboard](https://github.com/codespaces). Check included usage and spending limits first.
2. The startup script builds the web service, runs migrations and seeds a separate PostgreSQL volume. To retry startup run `bash .devcontainer/start.sh` in the Codespace.
3. In Ports, set only port 8000 to Public for the evaluation. Leave the internal protocol HTTP. Copy the HTTPS forwarded address and remove its trailing slash. The shared URL exposes the demo UI and token creation route. Use synthetic profiles only.
4. From a separate machine with the Python dependencies installed run `BASE_URL=https://YOUR-FORWARDED-HOST python tests/check_remote.py`. The check expects public access to health and a bearer challenge on MCP. Run the README token example with the same base address. Give the evaluator the base address and the URL ending in `/mcp`.
5. Recheck visibility and health after a restart. Codespaces can stop after inactivity. Return port 8000 to Private and stop the Codespace after testing. Stored data may continue to consume the storage allowance.

To resume and publish an existing Twiggy demo from your own computer, use the project Python environment and GitHub CLI with Codespaces access. The command starts a stopped workspace, checks startup over SSH, requests public access on 8000 and runs the external verification. It requires connectivity to GitHub’s tunnel service. Check visibility in the Ports panel if verification fails after publication.

```sh
gh codespace list
python tests/publish_demo.py YOUR_CODESPACE_NAME
```

### Other deployment settings

Set DATABASE_URL to a persistent PostgreSQL instance, PUBLIC_ORIGIN to the exact external HTTPS origin, and PORT if needed. Use one worker. Configure the proxy to preserve the host and original scheme and forward streams without buffering. Check /health, mint a fresh test token and run the remote SDK tests against the external origin. The container migrates and seeds on startup. [Release verification](reports/release.md) records what was actually tested.

The UI includes limited Hinglish, meal-time suggestions, live status, voice dictation and optional speech playback. Browser support and microphone permission vary. Check profile restrictions and the preview. No catalogue can establish food cross-contact safety.

### Optional local tool selection

For a CPU demo install llama.cpp with llama-server on PATH. From the project root run the following in a separate terminal. Allow about 610 MiB for the weights. On a slow external drive use a directory on the internal SSD for the model instead. Keep the inference service on loopback.

```sh
mkdir -p .local-model
curl -fL https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf -o .local-model/qwen.gguf
echo '9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031  .local-model/qwen.gguf' | shasum -a 256 -c -
llama-server -m .local-model/qwen.gguf --alias twiggy-local --host 127.0.0.1 --port 18433 -c 1024 -np 1 --jinja --reasoning off -ngl 0 -t 3 --no-warmup
```

Wait until `curl -fsS http://127.0.0.1:18433/health` succeeds. For native Python set `TWIGGY_MODEL_URL=http://127.0.0.1:18433/v1` before starting the server. For Docker Desktop with the database password configured use the following.

```sh
TWIGGY_MODEL_URL=http://host.docker.internal:18433/v1 WEB_PORT=8078 docker compose up -d --build
BASE_URL=http://127.0.0.1:8078 python tests/model_live.py
```

The smoke test scores twelve unusual requests and one cart edit, and asserts that three unsafe messages change nothing. This 0.6B model connects but understood only one of six requests. Use Gemini or Groq for real language help. See the [walkthrough](docs/WALKTHROUGH.md) and [phase review](reports/phase9-14.md).

## Try the bonus features

- **Voice** — In a supported browser select English / Hinglish or हिन्दी and tap the microphone. Inspect the transcript and press Send. Check Speak replies for automatic English playback, or use Read aloud on a single reply. Stop audio interrupts playback. Recognition depends on the browser and may use its online speech service.
- **Hinglish** — Try “mujhe masala dosa dikhao”, “isko add kar do”, “इसे दो कर दो”, “mera cart dikhao” and “नहीं”. Supported phrases include ingredient exclusions, quantity changes and caps like “bina moongphali 300 rupaye ke andar”. Hindi input uses a limited vocabulary. Responses are in English.
- **Group** — In the guest menu choose a quantity and check the line subtotal before adding. The host must review the updated total. For a local demo use another browser profile on the same computer. A localhost link cannot reach another device.
- **Meal ideas** — The welcome screen rotates dishes hourly across late night, breakfast, lunch, snack and dinner in India time. After sign-in it only offers dishes that your city, diet, allergens and budget allow. Say “add it” to put a match in your cart. No weather API or location access is used.

[Phase 15 QA and debugging notes](reports/phase15.md) · [Bonus audit](reports/bonus.md)
