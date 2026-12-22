\# Twiggy Genie: data model



users: id, email (unique, nullable), password\_hash (nullable), name,

&#x20; address\_text, lat, lng, city, diet (veg|jain|eggetarian|nonveg),

&#x20; allergens (JSON list), default\_budget, created\_at



auth\_tokens: id, user\_id (FK), token\_hash (sha256 of the random token, unique),

&#x20; created\_at, expires\_at

&#x20; -- one token type: used as the web session token AND the MCP bearer token



restaurants (seeded; keep ids): id (R001..), name, city, cuisine, description,

&#x20; lat, lng, rating, open\_hours, is\_open, price\_band



dishes (seeded; keep ids): id (D0001..), restaurant\_id (FK), name,

&#x20; veg\_type (veg|egg|nonveg), jain\_friendly, spice\_level, allergens (JSON list),

&#x20; price, prep\_minutes, rating



carts: id, user\_id (FK, unique: one active cart per user), restaurant\_id (FK, nullable), updated\_at

cart\_items: id, cart\_id (FK), dish\_id (FK), quantity



order\_confirmations: id (random), user\_id (FK), cart\_snapshot (JSON), total,

&#x20; created\_at, expires\_at, used (bool)      -- used later by preview\_order / place\_order



orders: id, user\_id (FK), restaurant\_id (FK), status (PLACED|ACCEPTED|PREPARING|OUT\_FOR\_DELIVERY|DELIVERED|CANCELLED),

&#x20; total, eta\_minutes, created\_at, updated\_at

order\_items: id, order\_id (FK), dish\_id (FK), name, price, quantity



\## Diet rules (verified against data/dishes.json and data/intents.json)

\- veg: dish.veg\_type == "veg"

\- eggetarian: dish.veg\_type in ("veg", "egg")

\- jain: dish.veg\_type == "veg" AND dish.jain\_friendly == true

\- nonveg: any dish

\- A dish is blocked if ANY of its allergens is in the user's allergens.



\## Allergen vocabulary (from data/dishes.json)

Allowed values: dairy, gluten, soy, peanut, tree\_nut, egg, shellfish

\- Store user allergens in this exact form.

\- Normalize input before saving: lowercase, trim, "peanuts" -> peanut, "nuts"/"tree nuts" -> tree\_nut, "milk" -> dairy, "eggs" -> egg.

\- Reject unknown allergen values on signup, profile update and /api/eval/token with a clear 400 error.

\- peanut and tree\_nut are separate allergens. A peanut-allergic user is blocked only from dishes listing peanut.

