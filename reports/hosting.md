# Always-on hosting preparation

**Prompt** — Replace the Codespace, which sleeps after 30 minutes, with a permanent free host that needs no card.

**Decision** — Render for the container and Neon for PostgreSQL. Northflank does not sleep but requires a payment method. Koyeb and Hugging Face were excluded after secondary sources reported card, sleep or paid-plan requirements.

## Problems found before deployment

| Problem | Fix |
|---|---|
| The simulator queried the database every second. At 0.25 CU this needs about 180 compute hours a month against Neon's 100 | It runs only while an order is in progress. Open order streams also skip unchanged reads |
| Render stops an idle free service after 15 minutes | The app visits its own public /health every ten minutes |
| Every restart depended on downloading the dataset | A complete catalogue is reused |

## Evidence

147/147 tests, five browser checks and the 35/40 evaluation passed on a clean build. With 0.1 CPU and 512 MB, a restart took 88 seconds, signup 4.7 seconds and a chat order 3.2 seconds. All 29 MCP task tests passed there using about 81 MB.

**Status** — Prepared and tested locally. Deployment and the keep-awake behaviour on Render are not yet verified.
