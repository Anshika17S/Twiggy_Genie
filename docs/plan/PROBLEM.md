# PROBLEM (BRIEF.md is the source of truth)

"Twiggy Genie": order food from any AI assistant over MCP, safely. 6 cities.
Example: "something spicy under ₹300, arrives in 30 minutes, no peanuts, I'm vegetarian".

Parts: Commerce API (done), MCP server at `/mcp` (Streamable HTTP, per-user bearer), Genie web agent (streaming, visible tool calls, live cart).

Exact tool names: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
Exact endpoint: `POST /api/eval/token` `{"diet","allergens","city","budget"}` returns `{"token"}`.
Dataset ids stay unchanged (R001, D0001).

Mandatory: M1 auth/profile, M2 commerce, M3 MCP, M4 agent, M5 guardrails in code, M6 evals.
Points: auth 10, API 15, MCP 20, agent 20, guardrails 15, evals 10, engineering 10, bonus +30.
Scoring: 50% project, 50% AI walkthrough (20 min). Hidden tests run 15 ordering tasks over MCP, with allergen, budget and injection traps.
