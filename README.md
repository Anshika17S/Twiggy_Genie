# Twiggy_Genie
## Live URL: https://twiggy-genie-mzum.onrender.com

> Twiggy Genie is a food-ordering app with diet- and allergen-aware restaurant search.<br>
> Genie uses an OpenAI-compatible language model and authenticated MCP tools to manage a cart and preview an order.<br>
> Code checks confirmation before placing orders; order progress is simulated from elapsed time.

## What it does

- Provides signup, login, and an editable profile for city, delivery address, diet, allergens, and budget.
- Searches the seeded restaurant and dish catalog, shows a live cart, and streams Genie replies and tool activity in the browser.
- Previews orders before placement, applies server-side diet/allergen and confirmation checks, and tracks order status.
- Serves the browser UI, REST API, and MCP endpoint from one FastAPI application.

## Feature status

| Feature | Code status | Current evidence |
| --- | --- | --- |
| Signup, login, and profile | Implemented | `/api/auth/signup`, `/api/auth/login`, `/api/me` |
| Restaurant search, menus, and cart | Implemented | REST routes and authenticated MCP tools |
| Genie chat and tool trace | Implemented | `/api/chat` streams server-sent events; provider settings are required for live LLM replies |
| Order preview, confirmation, placement, cancellation | Implemented | API and MCP paths share the order service |
| Live order status | Implemented | Authenticated `/api/orders/{order_id}/events` SSE endpoint; status progression is simulated |
| Evaluation scores | **Pending** | No final score or aggregate is published here |
| Public deployment availability | Not checked for this documentation update | URL above is the configured project URL |

There is no pre-created demo login in the repository. Create an account through **Create account**, or issue a test bearer token with the endpoint below.

## Windows setup

Run these commands from the repository root in Command Prompt:

```bat
py -3.13 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if not exist backend\.env copy .env.example backend\.env
```

Edit `backend\.env` before starting the app:

- For local development, set `DATABASE_URL=sqlite:///./twiggy.db`. The SQLite file is relative to the working directory (the repository root in the commands below).
- Set `LLM_API_KEY` and `LLM_MODEL` if you want Genie to call an LLM. `LLM_BASE_URL` may be blank for the SDK default endpoint or set to an OpenAI-compatible provider URL. Chat reports that it is not configured when the API key or model is missing.
- Keep `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` appropriate for the host and browser origin you use.
- `INTERNAL_MCP_URL` is optional; when blank, the app derives its internal `/mcp` URL from `PORT`.

| `.env.example` variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy database URL. The example is a placeholder PostgreSQL URL; replace it with a real URL or local SQLite URL. |
| `MCP_ALLOWED_HOSTS` | Host allowlist for the MCP endpoint. |
| `MCP_ALLOWED_ORIGINS` | Origin allowlist for the MCP endpoint. |
| `LLM_API_KEY` | API key for the configured LLM provider. |
| `LLM_BASE_URL` | OpenAI-compatible provider base URL. |
| `LLM_MODEL` | Provider model name. |
| `INTERNAL_MCP_URL` | Optional URL used by Genie to call this app's MCP endpoint. |

Seed the catalog and start the server:

```bat
backend\.venv\Scripts\python.exe backend\seed.py
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

Open `http://localhost:8000/`. The app creates database tables during FastAPI startup; `backend\seed.py` loads the restaurant and dish rows from `data\restaurants.json` and `data\dishes.json`. Check `http://localhost:8000/health` for the health route.

## Login and test token

The browser signup form creates a normal account; passwords must contain at least six characters. There are no shared demo credentials. `POST /api/eval/token` creates a new user without email/password and returns a bearer token; each call creates a separate user. Tokens are stored hashed and expire after 30 days.

Example from Command Prompt against the local server:

```bat
curl.exe -X POST "http://localhost:8000/api/eval/token" ^
  -H "Content-Type: application/json" ^
  -d "{\"diet\":\"veg\",\"allergens\":[],\"city\":\"Bengaluru\",\"budget\":500}"
```

The response contains `{"token":"..."}`. Treat that token as a credential. Send it in the `Authorization: Bearer <token>` header; do not put it in a URL.

## MCP client connection

Use an MCP client's **Streamable HTTP** transport and set the HTTP bearer header:

| Environment | MCP URL |
| --- | --- |
| Local | `http://localhost:8000/mcp` |
| Project deployment | `https://twiggy-genie-mzum.onrender.com/mcp` |

Header: `Authorization: Bearer <token>`. The token from `/api/eval/token` can be used for a test MCP session. The server authenticates each request and scopes tools to that token's user.

The registered tool names are exactly: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`.

## Main API routes

- `POST /api/auth/signup` and `POST /api/auth/login` create an account or session and return a bearer token.
- `GET /api/me` and `PUT /api/me` read and update the authenticated user's profile.
- `GET /api/restaurants`, `GET /api/restaurants/{restaurant_id}/menu`, and `/api/cart` routes provide catalog and cart access.
- `POST /api/orders/preview`, `POST /api/orders`, `GET /api/orders`, and order-specific GET/cancel routes manage orders.
- `POST /api/chat` streams chat events; `/api/chat/history` reads or clears the authenticated user's history.
- `GET /api/orders/{order_id}/events` streams status changes for that user's order.
- `GET /health` returns the service health response.

## Evaluation

**Evaluation metrics: pending.** Do not treat saved partial attempts as final scores; publish aggregate numbers after the intended final eval run.

## Architecture

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the component, data-model, and order-flow diagrams, plus implementation trade-offs and known limits.

## AI usage log

- **Phase 6, Copilot SDK: documentation.** Wrote README and architecture documentation after checking implementation and schema sources. Evaluation metrics remain pending; no tests or evals were run for this documentation-only change.
- **Phase 5 follow-up, Copilot SDK: eval rate-limit timeouts.** Extended the eval request deadline to cover configured Genie retries, logged and saved Retry-After values, and stopped the run for cooldowns of at least one hour. Verified with fake-provider rate-limit tests; no real LLM calls were made.
- **Phase 5 follow-up, Copilot SDK: Jain eval diagnosis.** Corrected empty-cart diet scoring while preserving failures for actual disallowed dishes, added no-match/no-selection evidence, and recalculated saved-result costs offline. Verified with the fake LLM; no real LLM calls were made.
- **Phase 5, Copilot SDK: resumable intent evals.** Added `evals/run_evals.py` with code-based expectation checks, temporary seeded SQLite, rate-limit handling, resumable JSONL results, and cost/token/latency reporting. Validated end-to-end with a fake LLM; the real-provider run remains for the user.
- **Step 1, Antigravity: foundation.** Asked for the data models, seed script, signup/login, profile and `POST /api/eval/token`. I corrected the plan to add Neon URL prefix handling, 30-day token expiry and a seed count printout. Tested every endpoint in `/docs`: validation errors, allergen normalization (`peanuts` becomes `peanut`) and per-user isolation.
- **Step 2A, Antigravity: search, menu, cart.** Asked for restaurant search, menus and cart endpoints with all diet and allergen rules in one shared `safety.py`. I changed the ETA fallback to use a city centroid when the user has no coordinates, and added dish-level spice and price filters. Tested the cart guards (blocked dish 400, closed restaurant 409, other restaurant 409) and the re-check after a diet change.
- **Design and debugging, Claude chat.** Used for the schema, the diet and allergen rules (checked against `data/dishes.json` and `data/intents.json`) and for reviewing each Antigravity plan before approving it.
- **Step 2B, Antigravity: preview, confirm, place, track, cancel.** Added atomic claim of the confirmation id, price check against the preview snapshot, 404 for another user's confirmation, and invalidation of older previews. Tested the 2,000 rupee rule, replay protection, cancel rules and user isolation.
- **Deployment.** Deployed on Render with Neon Postgres. Fixed a wrongly formatted `DATABASE_URL`.
- **Phase 1, Antigravity: MCP server.** Extracted `catalog_service.py` and `cart_service.py`, added MCP SDK v2 (`mcp>=2,<3`) server at `/mcp` with per-request bearer auth, exact 8 tools (no restaurant descriptions; sanitized catalog names; `add_to_cart` sets exact quantity), host/origin allowlist, and no `/mcp/` redirect. Tested all 5 groups (17/17 checks) on a temporary SQLite DB, including simultaneous two-user cart isolation.
- **Phase 2, Copilot SDK: Genie verification fixes.** Corrected the high-value first-yes `requires_second_yes` state, added SQLite busy timeout and WAL configuration, and made the Windows test output UTF-8 safe. Ran `backend/tests/test_phase2_agent.py` with the project virtual environment: 16/16 checks passed.
- **Phase 2 follow-up, Copilot SDK: compact real-chat context.** Reduced LLM history and tool-result payloads, added current-cart context and low reasoning-effort requests, made no-pending `yes` preview the cart, and made 429 retries honor `Retry-After`. Ran `backend/tests/test_phase2_agent.py` with the project virtual environment: 16/16 checks passed.
- **Phase 2 search fix, Copilot SDK.** Normalized spicy requests into the spice filter, clarified MCP search parameter descriptions, and added one-time relaxed-query search with duplicate suppression. Verified using the fake-LLM Phase 2 suite: 17/17 checks passed.
- **Phase 3, Copilot SDK: web UI.** Added the plain HTML/CSS/JS app at `/` with auth, profile, streamed chat and tool trace, live cart, and order preview controls. Validated against temporary SQLite; signup/login/profile/cart/chat and static asset smoke checks passed.
- **Phase 2 search efficiency, Copilot SDK.** Added compact safe dish candidates to restaurant search results sent to Genie and short-circuited identical repeated searches without another LLM turn. Verified with the fake-LLM suite: 17/17 checks passed.
- **Phase 3 follow-up, Copilot SDK: live tracking.** Added bearer-authenticated SSE order tracking with owner checks and a short-lived database session per poll, a chat status card, plain-text reply guidance, and expanded tool activity. Validated in the Phase 3 smoke test with temporary SQLite.
- **Phase 3 follow-up, Copilot SDK: restore tracking after refresh.** Reused the authenticated, owner-scoped orders API to restore the latest order card on app entry and reconnect SSE only for nonterminal orders. Added latest-order isolation coverage to the temporary-SQLite web test.
- **Phase 4, Copilot SDK: hardening trap coverage.** Added missing temporary-SQLite MCP and fake-LLM cases for normalized allergen aliases, Jain/egg restrictions, missing/expired confirmations, changed cart/prices, cross-user order access, catalog injection, and “ignore my allergy.” Existing guardrail implementations passed without code changes.
