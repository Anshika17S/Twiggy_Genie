# PHASE 1: MCP server (M3)
## Build
- If search/menu/cart logic is inside `main.py` routes, move it to service modules first. Retest old endpoints.
- `requirements.txt`: `mcp>=2,<3`. **SDK v2**: class is `MCPServer` (`from mcp.server.mcpserver import MCPServer`), not FastMCP. Check the installed package and the migration guide (py.sdk.modelcontextprotocol.io/migration) before coding.
- File `backend/app/mcp_server.py`. Stateless streamable HTTP, served at `/mcp` in the same FastAPI app. Run `mcp.session_manager.run()` in the app lifespan. Mount after all other routes.
- Set the SDK's transport security / host so the Render domain is accepted (default localhost protection can return 421 Invalid Host).
- Bearer auth using `auth_tokens`: no or bad token = 401. Get the user per request; never share between requests.
- 8 tools with exact names, typed input and output schemas, clear descriptions, readable errors.
  - search_restaurants(filters) / get_menu(restaurant_id) / add_to_cart(dish_id, quantity) / view_cart()
  - preview_order() returns confirmation_id / place_order(confirmation_id, confirm_high_value=false)
  - track_order(order_id) / cancel_order(order_id)
- If BRIEF.md gives different arguments, BRIEF.md wins.
- add_to_cart from another restaurant: keep existing cart behaviour and return a clear message. quantity 0 or a way to remove an item: support it for "swap", without adding a new tool name.
- Untrusted description handling (GUARDRAILS 5).
## Test
Run: `uvicorn app.main:app --app-dir backend --reload`
Second cmd: `npx @modelcontextprotocol/inspector`
Choose Streamable HTTP, URL `http://localhost:8000/mcp`, header `Authorization: Bearer <token>`.
Pass means: 8 tools listed; full order works; no token = 401; fake and reused confirmation fail; two users see separate carts; old `/docs` endpoints still work.
