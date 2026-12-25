# PHASE 0: confirm old work (no new features)
User does these on https://twiggy-genie-mzum.onrender.com (incognito):
1. `/health` returns ok
2. `/docs`: POST `/api/eval/token` returns a token
3. Authorize; GET `/api/restaurants` returns data (empty = run `python backend\seed.py` with the new Neon string in `backend\.env`)
4. Add item, preview, place, track: all work
5. Render > Settings > Health Check Path = `/health`
6. Delete the old Neon project whose password leaked, only after 1-4 pass and Render uses the new one

Agent: run `git status` and `git log --oneline`; confirm no `.env`, `BRIEF.md` or `context.md` is tracked. Report only.
