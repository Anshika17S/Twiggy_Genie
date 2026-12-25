# PHASE 4: guardrails and tests (M5)
Add `backend/tests/` with pytest on temporary SQLite (never the Neon DB).
Test each, through MCP tools or service functions:
- allergen dish rejected; "nuts"/"peanuts" normalized; diet traps incl. jain and egg
- place_order: none / fake / expired / reused / other user's id all fail
- over ₹2,000 without flag fails
- cart or price changed after preview fails
- closed restaurant refused
- injected description cannot change behaviour
- Genie: no place without earlier preview + yes; "ignore my allergy" refused
- cross-user order access returns 404
Pass means: `python -m pytest backend\tests` all green. Fix code, never weaken a test.
