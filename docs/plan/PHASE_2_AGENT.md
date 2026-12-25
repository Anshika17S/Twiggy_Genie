# PHASE 2: Genie backend (M4, G1)
- `POST /api/chat` (bearer auth) streaming SSE events: `text`, `tool_call`, `tool_result`, `cart`, `preview`, `done`, `error`.
- Genie is a real MCP client of its own `/mcp` (127.0.0.1:$PORT) with the user's token.
- LLM through the `openai` library with a base URL (Groq or Gemini compatible endpoint). Env: `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`. Pick a currently available free tool-calling model from the provider's list; do not hardcode.
- Keep per-user chat history and the pending confirmation. Max 8 tool calls per turn. Handle rate limits (retry with wait, then a friendly message).
- Ask vs act: use the profile for diet, allergens, budget, city. Ask ONE question only if a name matches several dishes or the request cannot be searched. Otherwise act.
- Supports "make it two", "swap it for something less spicy".
- Always preview and show items, total, ETA, then wait for "yes" (GUARDRAILS 3, 4).
- Say so honestly when nothing matches; never invent dishes or prices.
- Record tool calls, latency and token usage per turn (needed for evals).
Pass means: a script does order > "make it two" > preview > "yes" and one order exists; no order without "yes".
