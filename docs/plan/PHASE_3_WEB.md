# PHASE 3: web UI
- Plain HTML/CSS/JS served by FastAPI at `/` (no React, no build step, no CORS problem). Keep `/mcp` mounted last.
- Screens: signup/login; profile (address, diet, allergens, budget, city); chat.
- Chat shows streaming text, a tool-call trace (name, args, result summary), live cart panel, preview card with Yes / No buttons.
- Render all dish and restaurant text with textContent, never innerHTML.
- Works on mobile width. Show loading and error states (first request may be slow).
- Optional if quick: order status refresh every 5 s (G3).
Pass means: new user can sign up and order in incognito; cart panel matches `view_cart`.
