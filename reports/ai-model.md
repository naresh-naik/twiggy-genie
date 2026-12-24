# Language model for unusual requests

**Prompt** — Connect the free Gemini and Groq APIs so Genie understands wording its rules miss, without giving a model any control over safety or ordering.

**Decision** — The model translates and never acts. It fills in a validated form, code rewrites the form as a plain request and the existing rules handle it. This replaced two older optional hooks and removed the openai dependency.

## Failures and fixes

| Problem | Fix |
|---|---|
| “Steamed rice cakes” matched the word rice and added Jeera Rice to the cart | Rice followed by cakes, pancakes, crepes or pudding is no longer read as rice |
| “Stay away from milk products” was read as a restaurant named milk products | “Away from” now counts as a restriction the rules cannot verify |
| A 0.6B local model understood 1 of 6 requests | Gemini and Groq are used instead |
| Groq reached its free limit after about nine quick requests | Gemini goes first and Groq is the backup |
| Gemini sometimes returned HTTP 503 | The next model is tried, then Genie asks a question |
| The first scorer counted dishes the city lacks, and an edit the budget blocked, as misunderstandings | It scores the reading, and the edit uses a larger budget |

## Evidence

With both keys, Gemini read 12 of 12 unusual requests correctly. Six of them were written after the prompt was settled. “Bump the crepe up so there is a trio” changed one dosa to three and waited for approval. Three unsafe messages changed nothing. Replies using the model took 1.2 to 4.3 seconds.

All 168 tests and five browser checks passed. The evaluation stayed at 35/40 with no violations and no model calls, because its wording is already covered by the rules.

This is a small sample, and the same prompt can be read differently on another day. Run `python tests/model_live.py` to repeat it.
