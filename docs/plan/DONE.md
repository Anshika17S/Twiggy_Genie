# DONE (do not rebuild)
- Repo github.com/Anshika17S/Twiggy_Genie, branch main
- FastAPI + SQLAlchemy + psycopg3 + Neon Postgres, Python 3.13.1, code in `backend/`
- 9 tables, seed script, signup/login (scrypt), profile, `/api/eval/token`
- `safety.py` (`dish_allowed`), `delivery.py` (ETA), search, menu, cart
- `order_service.py`: preview, confirm, place (atomic, single-use, 10 min), track, cancel, simulator
- `/health`, CORS; live: https://twiggy-genie-mzum.onrender.com
- All tested locally in `/docs`. Live data NOT yet confirmed (Phase 0).
## Not done
MCP, Genie, web UI, guardrail hardening, evals, ARCHITECTURE.md, full README, automated tests
