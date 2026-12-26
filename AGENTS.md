# AGENTS.md: start here (Antigravity)

Project: **Twiggy Genie** (India AI Open R2). Solo builder: Anshika. Windows, use **cmd** commands.

## Read in this order
1. `BRIEF.md` (local only, company brief), `RULES.md`, `SCHEMA.md`
2. `docs/plan/BUILD_PLAN.md`
3. `docs/plan/DONE.md`
4. Only the PHASE file you are working on, plus files it names (saves quota)

If files conflict: BRIEF.md > RULES.md > SCHEMA.md > docs/plan. Tell the user about the conflict.

## How to work
- One phase at a time. First reply with a short plan (files to change, tests) and wait for "yes".
- Do not rebuild anything listed in DONE.md. Reuse it.
- After the phase: run the tests, report pass/fail honestly, explain each changed file in simple English, add one AI-usage-log line to README.md, give the git commands.
- Never say something works unless you ran it. If blocked, say so.
- Never open, print or commit `backend/.env` or any secret. You may read `BRIEF.md` locally, but never print or commit its contents. Never rewrite or backdate git history.
- Follow `docs/plan/GUARDRAILS.md` in every phase.
- The user does all dashboard clicks and enters all keys herself.
