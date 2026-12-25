# PHASE 6: docs and submit
## README.md
Live URL on top; what it does; setup (Windows); `.env.example` variables; how to get a test token (example request); how to connect an MCP client (URL + header); test logins (a demo account made only for this); feature status table (honest); eval results; AI usage log.
## ARCHITECTURE.md
Mermaid diagram (browser, Genie, /mcp, services, Neon, LLM); data model from SCHEMA.md; order flow; trade-offs (one service, simulator without worker, code guardrails, free tiers, plain HTML UI); known limits.
## Final checklist
- [ ] Repo public, created after 21 Dec; commits on 25, 26, 27
- [ ] No secrets in code or history
- [ ] Live link, `/api/eval/token`, `/mcp` work in incognito
- [ ] Exact tool names
- [ ] README + ARCHITECTURE complete
- [ ] Keyword monitor on `/health` active (stays up to 31 Jan)
- [ ] 3-line summary under 600 characters, true to what works
- [ ] Submit only after all checks (links lock)
