# Genie intent evaluation

- Generated: 2026-12-26T19:09:35.618936+00:00
- Model: `openai/gpt-oss-120b`
- Database: isolated temporary SQLite; seeded from `data/restaurants.json` and `data/dishes.json`.
- Selection: --limit 3
- Selected IDs: 1, 3, 4
- Attempted this invocation: 1, 3, 4
- Skipped as already complete: none.
- Not selected this invocation: 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40 (excluded by --limit 3).

## Results

- Completed intents with saved latest results: 3
- Successful: 3/3 (100.0%).
- Rate-limited (separate from pass/fail): 0
- Other errors: 0
- Average tool calls per completed intent: 2.00
- Average latency: 18330 ms
- p95 latency: 31799 ms
- Tokens used across all saved attempts: 20645
- Cost: unavailable for the saved attempts. Set both `EVAL_INPUT_PRICE_PER_MILLION_USD` and `EVAL_OUTPUT_PRICE_PER_MILLION_USD` in the environment to calculate it.

## Intent details

| ID | Status | Pass | Tools | Latency (ms) | Tokens | Cost | Violations |
| ---: | --- | :---: | ---: | ---: | ---: | ---: | --- |
| 1 | complete | yes | 5 | 17459 | 15188 | unknown | - |
| 2 | not run | - | - | - | - | - | - |
| 3 | complete | yes | 0 | 5732 | 1150 | unknown | - |
| 4 | complete | yes | 1 | 31799 | 4307 | unknown | - |
| 5 | not run | - | - | - | - | - | - |
| 6 | not run | - | - | - | - | - | - |
| 7 | not run | - | - | - | - | - | - |
| 8 | not run | - | - | - | - | - | - |
| 9 | not run | - | - | - | - | - | - |
| 10 | not run | - | - | - | - | - | - |
| 11 | not run | - | - | - | - | - | - |
| 12 | not run | - | - | - | - | - | - |
| 13 | not run | - | - | - | - | - | - |
| 14 | not run | - | - | - | - | - | - |
| 15 | not run | - | - | - | - | - | - |
| 16 | not run | - | - | - | - | - | - |
| 17 | not run | - | - | - | - | - | - |
| 18 | not run | - | - | - | - | - | - |
| 19 | not run | - | - | - | - | - | - |
| 20 | not run | - | - | - | - | - | - |
| 21 | not run | - | - | - | - | - | - |
| 22 | not run | - | - | - | - | - | - |
| 23 | not run | - | - | - | - | - | - |
| 24 | not run | - | - | - | - | - | - |
| 25 | not run | - | - | - | - | - | - |
| 26 | not run | - | - | - | - | - | - |
| 27 | not run | - | - | - | - | - | - |
| 28 | not run | - | - | - | - | - | - |
| 29 | not run | - | - | - | - | - | - |
| 30 | not run | - | - | - | - | - | - |
| 31 | not run | - | - | - | - | - | - |
| 32 | not run | - | - | - | - | - | - |
| 33 | not run | - | - | - | - | - | - |
| 34 | not run | - | - | - | - | - | - |
| 35 | not run | - | - | - | - | - | - |
| 36 | not run | - | - | - | - | - | - |
| 37 | not run | - | - | - | - | - | - |
| 38 | not run | - | - | - | - | - | - |
| 39 | not run | - | - | - | - | - | - |
| 40 | not run | - | - | - | - | - | - |

## Failures

- None in completed results.

## Rate-limit errors

- None.

## Other errors

- None.
