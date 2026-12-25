# DEPLOY (Render free + Neon)
Build: `pip install -r backend/requirements.txt`
Start: `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`
Env (Render > Environment; type values there only):
`DATABASE_URL` (starts with postgresql://), `PYTHON_VERSION=3.13.1`, `SIM_SPEED=5`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`
SIM_SPEED=5: status visibly moves, and there is still time to test cancel. Very high values close the cancel window in seconds.

## Commit and push (cmd)
    git status
    git add .
    git status
    git commit -m "Phase N: short message"
    git push
Check the second `git status`: no `.env`, `BRIEF.md`, `context.md`, `*.db`.

## After push
Render > service > Events: wait for "Live" (else Manual Deploy > Deploy latest commit). Read Logs for errors.
Never screenshot logs that contain connection strings.
## Live checks
/health, eval token, one order through MCP Inspector on `https://twiggy-genie-mzum.onrender.com/mcp`, and (from Phase 3) one order in the browser.
## Errors
421 = host security setting. 401 = header. 404 on /mcp = mount order. 500 at start = env var or lifespan.
## Monitor
UptimeRobot: Keyword monitor, GET `/health`, keyword `ok`, alert when missing, 5 min.
