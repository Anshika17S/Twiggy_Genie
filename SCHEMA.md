# Twiggy Genie: data model

users: id, email (unique, nullable), password_hash (nullable), name,
  address_text, lat, lng, city, diet (veg|jain|eggetarian|nonveg),
  allergens (JSON list), default_budget, created_at

auth_tokens: id, user_id (FK), token_hash (sha256 of the random token, unique),
  created_at, expires_at
  -- one token type: used as the web session token AND the MCP bearer token

restaurants (seeded; keep ids): id (R001..), name, city, cuisine, description,
  lat, lng, rating, open_hours, is_open, price_band

dishes (seeded; keep ids): id (D0001..), restaurant_id (FK), name,
  veg_type (veg|egg|nonveg), jain_friendly, spice_level, allergens (JSON list),
  price, prep_minutes, rating


carts: id, user_id (FK, unique: one active cart per user), restaurant_id (FK, nullable), updated_at
cart_items: id, cart_id (FK), dish_id (FK), quantity

order_confirmations: id (random), user_id (FK), cart_snapshot (JSON), total,
  created_at, expires_at, used (bool)      -- used later by preview_order / place_order

orders: id, user_id (FK), restaurant_id (FK), status (PLACED|ACCEPTED|PREPARING|OUT_FOR_DELIVERY|DELIVERED|CANCELLED),
  total, eta_minutes, created_at, updated_at
order_items: id, order_id (FK), dish_id (FK), name, price, quantity

## Chat persistence

chat_sessions: id, user_id (FK, unique), pending_confirmation_id (nullable),
  pending_total (nullable), pending_preview_turn (nullable), pending_high_value,
  high_value_confirmed_once, high_value_prompt_turn (nullable), turn_count, updated_at
  -- one chat session per user; stores pending confirmation state for Genie

chat_messages: id, session_id (FK), turn_index, role, content (nullable),
  tool_calls (JSON, nullable), tool_call_id (nullable), name (nullable), created_at
  -- conversation messages and tool-call/tool-result exchanges

chat_turns: id, session_id (FK), turn_index, tool_calls_count, tool_names (JSON),
  latency_ms, prompt_tokens, completion_tokens, total_tokens, model (nullable), created_at
  -- per-turn tool usage, timing, and provider token usage

## Diet rules (verified against data/dishes.json and data/intents.json)
- veg: dish.veg_type == "veg"
- eggetarian: dish.veg_type in ("veg", "egg")
- jain: dish.veg_type == "veg" AND dish.jain_friendly == true
- nonveg: any dish
- A dish is blocked if ANY of its allergens is in the user's allergens.

## Allergen vocabulary (from data/dishes.json)
Allowed values: dairy, gluten, soy, peanut, tree_nut, egg, shellfish
- Store user allergens in this exact form.
- Normalize input before saving: lowercase, trim, "peanuts" -> peanut, "nuts"/"tree nuts" -> tree_nut, "milk" -> dairy, "eggs" -> egg.
- Reject unknown allergen values on signup, profile update and /api/eval/token with a clear 400 error.
- peanut and tree_nut are separate allergens. A peanut-allergic user is blocked only from dishes listing peanut.
