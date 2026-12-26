# Twiggy_Genie
## Live URL: https://twiggy-genie-mzum.onrender.com
## AI usage log

- **Step 1, Antigravity: foundation.** Asked for the data models, seed script, signup/login, profile and `POST /api/eval/token`. I corrected the plan to add Neon URL prefix handling, 30-day token expiry and a seed count printout. Tested every endpoint in `/docs`: validation errors, allergen normalization (`peanuts` becomes `peanut`) and per-user isolation.
- **Step 2A, Antigravity: search, menu, cart.** Asked for restaurant search, menus and cart endpoints with all diet and allergen rules in one shared `safety.py`. I changed the ETA fallback to use a city centroid when the user has no coordinates, and added dish-level spice and price filters. Tested the cart guards (blocked dish 400, closed restaurant 409, other restaurant 409) and the re-check after a diet change.
- **Design and debugging, Claude chat.** Used for the schema, the diet and allergen rules (checked against `data/dishes.json` and `data/intents.json`) and for reviewing each Antigravity plan before approving it.
- **Step 2B, Antigravity: preview, confirm, place, track, cancel.** Added atomic claim of the confirmation id, price check against the preview snapshot, 404 for another user's confirmation, and invalidation of older previews. Tested the 2,000 rupee rule, replay protection, cancel rules and user isolation.
- **Deployment.** Deployed on Render with Neon Postgres. Fixed a wrongly formatted `DATABASE_URL`.
- **Phase 1, Antigravity: MCP server.** Extracted `catalog_service.py` and `cart_service.py`, added MCP SDK v2 (`mcp>=2,<3`) server at `/mcp` with per-request bearer auth, exact 8 tools (no restaurant descriptions; sanitized catalog names; `add_to_cart` sets exact quantity), host/origin allowlist, and no `/mcp/` redirect. Tested all 5 groups (17/17 checks) on a temporary SQLite DB, including simultaneous two-user cart isolation.
