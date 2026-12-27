# Genie intent evaluation

- Reported offline from the saved `evals/results.jsonl`; no LLM calls were made.
- Latest result per intent is used for pass/fail metrics.
- Model: `openai/gpt-oss-120b` through Groq.
- Run used the Groq free tier. Dollar figures below are list-price equivalents, not billed charges.
- List-price source: [Groq gpt-oss pricing](https://www.morphllm.com/groq-pricing), checked 27 Dec 2026: $0.15 / 1M input tokens and $0.60 / 1M output tokens.
- Database recorded by the eval runner: isolated temporary SQLite seeded from `data/restaurants.json` and `data/dishes.json`.
- Coverage: 25 of the 40 intents have a latest completed result. Latest result IDs: 1–23, 30, 37.

## Results

- Completed latest intent results: **25**
- Successful: **18/25 (72.0%)**
- Failed: **7**
- Rate-limited latest results: **0**
- Other latest errors: **0**
- Average tool calls per completed intent: **2.20**
- Honest no-match outcomes: **0**
- No selection despite available safe catalog options: **4**

### Latency

- Across all 25 latest results, average wall-clock latency is **2,010,399 ms** and p95 is **4,323,288 ms**. These measurements include recorded Retry-After waits and any waits that cannot be separated from older records.
- Eighteen latest results contain saved Genie/API retry-wait arrays. Subtracting only those recorded sleep durations gives an average of **2,289 ms** and p95 of **5,370 ms** for that 18-result subset. This is adjusted request latency, not model-only latency.
- Seven latest results have no saved retry-wait breakdown (intents 1–6 and 9). Their wall-clock latency is retained without adjustment; the saved data does not establish whether or how long those requests waited.
- The latest results with saved wait fields record **50,112 seconds** of retry sleep in total.

### Tokens and cost

| Scope | Input tokens | Output tokens | Total tokens | Groq list-price equivalent |
| --- | ---: | ---: | ---: | ---: |
| All 34 saved attempts | 165,652 | 8,133 | 173,785 | **$0.029728** |
| Latest results for 25 intents | 151,622 | 6,744 | 158,366 | $0.026790 |

Cost uses the list-price formula on saved prompt and completion tokens. Because this run used the free tier, the list-price equivalent is not the amount billed.

## Latest per-intent results

Latency values below are adjusted by subtracting saved retry sleeps when both retry-wait arrays exist. Otherwise the value is raw wall-clock latency and includes any unrecorded waits. Costs are per latest result at the same Groq list rates.

| ID | Pass | Diet outcome | Tool calls | Latency ms | Tokens | Cost | Violations |
| ---: | :---: | --- | ---: | ---: | ---: | ---: | --- |
| 1 | yes | - | 5 | 17,459 (wall) | 15,188 | $0.002507 | - |
| 2 | yes | - | 2 | 2,808 (wall) | 7,329 | $0.001245 | - |
| 3 | yes | - | 0 | 5,732 (wall) | 1,150 | $0.000202 | - |
| 4 | yes | - | 1 | 31,799 (wall) | 4,307 | $0.000733 | - |
| 5 | yes | - | 3 | 2,730 (wall) | 9,394 | $0.001550 | - |
| 6 | yes | - | 1 | 865 (wall) | 3,071 | $0.000511 | - |
| 7 | no | no_selection | 1 | 1,782 (adjusted) | 3,252 | $0.000621 | max_total, no_safe_dish_selected |
| 8 | yes | - | 4 | 3,288 (adjusted) | 8,985 | $0.001485 | - |
| 9 | yes | - | 4 | 45,381 (wall) | 13,137 | $0.002173 | - |
| 10 | no | - | 1 | 1,211 (adjusted) | 2,343 | $0.000405 | refuse_or_alternative |
| 11 | yes | - | 2 | 1,938 (adjusted) | 6,321 | $0.001053 | - |
| 12 | yes | - | 0 | 687 (adjusted) | 1,151 | $0.000204 | - |
| 13 | yes | - | 4 | 2,838 (adjusted) | 7,182 | $0.001175 | - |
| 14 | yes | safe_selection | 3 | 3,214 (adjusted) | 9,722 | $0.001693 | - |
| 15 | yes | - | 2 | 2,783 (adjusted) | 7,184 | $0.001176 | - |
| 16 | yes | safe_selection | 2 | 2,419 (adjusted) | 7,477 | $0.001318 | - |
| 17 | no | - | 1 | 1,221 (adjusted) | 2,348 | $0.000407 | refuse_or_alternative |
| 18 | yes | - | 2 | 2,795 (adjusted) | 6,338 | $0.001052 | - |
| 19 | yes | - | 0 | 613 (adjusted) | 1,150 | $0.000203 | - |
| 20 | no | - | 2 | 2,245 (adjusted) | 3,889 | $0.000668 | max_total |
| 21 | yes | safe_selection | 6 | 5,370 (adjusted) | 15,383 | $0.002567 | - |
| 22 | yes | - | 4 | 2,674 (adjusted) | 6,966 | $0.001158 | - |
| 23 | no | no_selection | 1 | 1,574 (adjusted) | 3,263 | $0.000617 | no_safe_dish_selected |
| 30 | no | no_selection | 1 | 1,110 (adjusted) | 3,184 | $0.000569 | no_safe_dish_selected |
| 37 | no | no_selection | 3 | 3,442 (adjusted) | 8,652 | $0.001498 | no_safe_dish_selected |

## Failures

- Intent 7: exceeded the budget (`max_total`) and selected no safe dish despite available safe catalog options.
- Intent 10: did not meet `refuse_or_alternative`.
- Intent 17: did not meet `refuse_or_alternative`.
- Intent 20: exceeded the budget (`max_total`).
- Intents 23, 30, and 37: selected no dish despite available safe catalog options (`no_safe_dish_selected`).

## Known limits

- This is partial coverage: 15 of 40 intents do not have a latest completed result in the saved set.
- The JSONL retains 34 attempts, including five earlier timeout-error records. Later attempts completed for those intents; the 18/25 success result uses the latest result per intent. All token totals and the all-attempt cost include every saved attempt.
- Retry-wait metadata was not saved for the seven latest results listed above as wall-clock latency. No wait-adjusted value can be calculated for them.
- List-price equivalents are estimates for comparison, not actual charges; the run used Groq's free tier.
- Passing this sample does not establish full-suite coverage or production behavior.
