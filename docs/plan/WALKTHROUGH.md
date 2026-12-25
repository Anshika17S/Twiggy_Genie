# WALKTHROUGH (say in your own words; check each answer matches the final code)

**Project in short**
"I built Twiggy Genie. A user can order food from any AI assistant using MCP, or from my web chat. Both use the same tools, so the same safety rules apply."

**Why is the confirmation id in code?**
"An AI model can make mistakes or be tricked by text. So I do not trust the prompt for this. My code creates a confirmation id in preview_order. place_order works only if the id is valid, not expired, not used, and belongs to the same user. It is claimed atomically, so two calls cannot create two orders."

**How does the agent decide to ask or act?**
"The profile already has diet, allergens, budget and city, so usually the agent acts. It asks one question only when it is really unclear, for example two dishes have the same name. Before ordering it always shows a preview and waits for yes."

**How do you stop prompt injection?**
"Restaurant descriptions are treated as data, not instructions. I flag or remove instruction-like text in code. Also, text cannot skip the checks, because allergen, diet and confirmation checks are in code."

**How are passwords and tokens stored?**
"Passwords are hashed with scrypt and a salt. Tokens are stored only as SHA-256 hashes and they expire."

**How is ETA calculated?**
"Preparation time plus travel time. Distance uses the haversine formula, about 3 minutes per km. For test users without location I use the city centre."

**How does order status change?**
"I have no background worker. When the order is read, the status is calculated from the time passed."

**One eval failure and the fix** (fill only from a real run)
Intent: ____  What happened: ____  Cause: ____  Fix: ____  Result after rerun: ____
