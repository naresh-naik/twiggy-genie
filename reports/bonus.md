# Bonus audit · Voice, Hinglish, group orders and meal ideas

**Prompt** — Use each bonus feature as a customer would. Do not rely on the earlier report. Fix what fails.

## Failures found and fixed

| Input | Before | After |
|---|---|---|
| “ek hata do” with two portions in the cart | Removed both portions | Leaves one |
| “kuch meetha chahiye” | Asked for a dish | Finds a dessert |
| “इसे जोड़ दो” after a suggestion | Not understood | Adds it and shows a preview |
| “dosa order do” | Risked reading “do” as two | One portion |
| Meal-time idea | 59 of 132 idea, city and diet combinations had no direct match | Offers only dishes available to the signed-in profile |
| Speech service error | “Voice unavailable” | Explains that the browser has no speech service and suggests Chrome |

The Hindi vocabulary also gained common dish and ordering words, and accepts both Unicode forms of letters such as ड़.

## Evidence

- Hinglish: 17 live conversations were read by hand, then tests were added for each fix. A full Hindi conversation from suggestion to confirmed order now completes.
- Meal ideas: tests/ui_ideas.py checks five meal periods for six cities and two diets in Chrome.
- Group orders: two separate Chrome accounts, a shared link, a guest adding two portions, invalidated host approval and a revoked link.
- Voice: Chrome's real recognition service returned a transcript from a real microphone, and a spoken reply started and finished. Accuracy with food phrases was not measured, because Chrome ignored the synthetic audio file intended for the test. The repeatable test simulates speech events.

## Limits

Suggestions use the time of day. Weather is not used, and the brief accepts either. Hindi input covers a fixed vocabulary and replies are in English. A group link works across devices only when the app has a public address.
