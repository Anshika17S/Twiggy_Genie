# Genie intent evaluation

- Generated: 2026-12-26T20:01:15.267116+00:00
- Model: `openai/gpt-oss-120b`
- Database: isolated temporary SQLite; seeded from `data/restaurants.json` and `data/dishes.json`.
- Selection: --ids
- Selected IDs: 16, 23, 30, 37
- Attempted this invocation: 16, 23, 30, 37.
- Skipped as already complete: none.
- Not selected this invocation: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18, 19, 20, 21, 22, 24, 25, 26, 27, 28, 29, 31, 32, 33, 34, 35, 36, 38, 39, 40 (excluded by --ids).

## Results

- Completed intents with saved latest results: 7
- Successful: 7/7 (100.0%).
- Rate-limited (separate from pass/fail): 0
- Other errors: 5
- Average tool calls per completed intent: 2.29
- Average latency: 15253 ms
- p95 latency: 45381 ms
- Tokens used across all saved attempts: 68995
- Honest no-match outcomes (not diet violations): 0
- No selection despite available safe catalog options: 0
- Cost across priced attempts: $0.002473.
- Saved per-attempt pricing: $0.03/M input, $0.15/M output (lowest listed OpenRouter route for openai/gpt-oss-120b; actual routed provider may cost more (https://openrouter.ai/openai/gpt-oss-120b)).

## Intent details

| ID | Status | Pass | Diet outcome | Tools | Latency (ms) | Tokens | Cost | Violations |
| ---: | --- | :---: | --- | ---: | ---: | ---: | ---: | --- |
| 1 | complete | yes | - | 5 | 17459 | 15188 | $0.000517 | - |
| 2 | complete | yes | - | 2 | 2808 | 7329 | $0.000259 | - |
| 3 | complete | yes | - | 0 | 5732 | 1150 | $0.000042 | - |
| 4 | complete | yes | - | 1 | 31799 | 4307 | $0.000152 | - |
| 5 | complete | yes | - | 3 | 2730 | 9394 | $0.000320 | - |
| 6 | complete | yes | - | 1 | 865 | 3071 | $0.000105 | - |
| 7 | error | - | - | 0 | 0 | 0 | $0.000000 | - |
| 8 | not run | - | - | - | - | - | - | - |
| 9 | complete | yes | - | 4 | 45381 | 13137 | $0.000448 | - |
| 10 | not run | - | - | - | - | - | - | - |
| 11 | not run | - | - | - | - | - | - | - |
| 12 | not run | - | - | - | - | - | - | - |
| 13 | not run | - | - | - | - | - | - | - |
| 14 | not run | - | - | - | - | - | - | - |
| 15 | not run | - | - | - | - | - | - | - |
| 16 | error | - | - | 0 | 0 | 0 | $0.000000 | - |
| 17 | not run | - | - | - | - | - | - | - |
| 18 | not run | - | - | - | - | - | - | - |
| 19 | not run | - | - | - | - | - | - | - |
| 20 | not run | - | - | - | - | - | - | - |
| 21 | not run | - | - | - | - | - | - | - |
| 22 | not run | - | - | - | - | - | - | - |
| 23 | error | - | - | 0 | 0 | 0 | $0.000000 | - |
| 24 | not run | - | - | - | - | - | - | - |
| 25 | not run | - | - | - | - | - | - | - |
| 26 | not run | - | - | - | - | - | - | - |
| 27 | not run | - | - | - | - | - | - | - |
| 28 | not run | - | - | - | - | - | - | - |
| 29 | not run | - | - | - | - | - | - | - |
| 30 | error | - | - | 0 | 0 | 0 | $0.000000 | - |
| 31 | not run | - | - | - | - | - | - | - |
| 32 | not run | - | - | - | - | - | - | - |
| 33 | not run | - | - | - | - | - | - | - |
| 34 | not run | - | - | - | - | - | - | - |
| 35 | not run | - | - | - | - | - | - | - |
| 36 | not run | - | - | - | - | - | - | - |
| 37 | error | - | - | 0 | 0 | 0 | $0.000000 | - |
| 38 | not run | - | - | - | - | - | - | - |
| 39 | not run | - | - | - | - | - | - | - |
| 40 | not run | - | - | - | - | - | - | - |

## Failures

- None in completed results.

## Rate-limit errors

- None.

## Other errors

- Intent 16: Request timed out.
- Intent 23: Request timed out.
- Intent 30: Request timed out.
- Intent 37: Request timed out.
- Intent 7: Request timed out.
