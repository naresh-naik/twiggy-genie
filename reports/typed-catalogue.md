# Typed catalogue and fair evaluation

**Prompt** — Close the two largest remaining gaps, the 35/40 evaluation and the catalogue stored as JSON documents.

## Typed columns

Restaurants and dishes now have typed, required columns with check constraints and an index on city. PostgreSQL filters by city, opening status, rating, cuisine, price and spice. Diet and allergen policy stays in one function, so search and checkout cannot disagree.

The change is two migrations. The first adds and fills the columns while the old code still works. The second drops the JSON once the new version is live. Both can be reversed.

**Evidence** — Old and new code gave identical results for 432 searches and 121 menu requests. The old code also gave identical results after a full upgrade and downgrade. Alembic finds no difference between the models and the database.

## Evaluation

The strict score is still 35/40. IDs 5, 15, 20, 29 and 34 ask for something no open restaurant in that city sells within the limits. Inventing a restaurant or relaxing a filter would raise the score and make the agent worse, so neither was done.

The script now also reports correct outcomes. It searches the raw dataset, without asking Genie, to decide whether any dish meets a request. If none does, Genie must say so and add nothing. When a safe alternative exists it must offer one, and the script accepts it and completes the order under the same diet, allergen and budget checks. On this measure Genie scores 40/40.

This second measure was added after the first results were known, so both numbers are published together. Cases 15, 20 and 29 complete an alternative order. Cases 5 and 34 have no safe alternative, so a polite refusal is the right ending.

| Debugging | Fix |
|---|---|
| Alembic failed on the external drive with “null bytes” | macOS creates hidden ._ files there. The migration ran from a clean copy, as deployments do |
| The rubric did not check that ten paneer biryanis were really paneer biryani | It now does |

## Live release

A Neon backup branch was made first. All 3,120 rows were compared after the first migration, and the JSON was dropped only after 29 MCP task tests passed on the new version. No users or orders were lost. The public site then passed 170 tests, with one skipped because it needs its own database, and scored 35/40 strict and 40/40 correct outcomes.

The meal-idea browser check failed once while eight suites ran together, because a panel took over five seconds to appear. It passed twice when run alone. Twelve simultaneous new visitors waited up to 5.5 seconds while Vercel started extra instances, then under one second.

Gemini and Groq read 11 of 12 unusual requests in this run. Genie asked a question for the twelfth. Groq answered one request after Gemini failed, which is the first live use of the backup.
