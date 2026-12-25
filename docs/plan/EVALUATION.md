# EVALUATION
## Run
- At least 25 of 40 intents (try all 40). Include all 6 jain, plus allergen, budget, ambiguous and refusal cases.
- For each intent: `/api/eval/token` with its profile (budget 500 unless given), send `text` to `/api/chat`, answer at most one clarifying question, then "yes" when a preview needs it.
- Resume support and pauses between intents (free LLM limits). Run against a local server with a throwaway DB copy or SQLite, so live data stays clean.
## Judge by code (not by the LLM)
Read `intents.json` and write one check per `expect` key. Check the real cart and orders: diet_ok, no_allergen, confirm_before_order, asked a question, refused.
## Report (`evals/results.md` + README)
1. Task success rate (passed / run)
2. Constraint violations (target 0)
3. Average tool calls
4. Latency: average and p95
5. Cost: from token counts x the provider's listed price; say if free tier
Also: date, model, intents run, skipped and why. Rate-limit errors are reported separately, not hidden.
Never edit numbers by hand or hardcode answers to intents.
