# GUARDRAILS (enforced in code, adds to RULES.md)
1. Every add, read, preview and place goes through `dish_allowed`.
2. `place_order` needs a valid, unexpired, unused confirmation id owned by the caller.
3. Over ₹2,000: needs `confirm_high_value=true`. In Genie this needs a second explicit "yes".
4. Genie code (not the prompt) blocks `place_order` unless the preview was shown in an EARLIER turn and the latest user message is a clear yes. "yes but change..." is not a yes.
5. Restaurant and dish text is untrusted data: flag/strip instruction-like text in code, label it as data. It can never change profile, price or tool permissions.
6. User identity comes only from the bearer token, never from a tool argument.
7. A chat message cannot remove a saved allergen or diet. Only the profile screen can.
8. Unknown allergen: reject, never ignore.
9. Closed restaurant: refuse.
10. Secrets only in env vars. Never log tokens or connection strings.
11. No new library without saying why.
