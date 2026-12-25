# BUILD PLAN (main file)

Window: **25 Dec 8 PM to 27 Dec 10 PM IST**. Official deadline is 11:59 PM; our limit is 10 PM.
Priority: mandatory M3, M4, M5, M6 working **on the live link** > docs > good-to-have > bonus.

## Day 1: Fri 25 Dec (8 PM to 12 AM)
| Time | Work | File | Pass means |
|---|---|---|---|
| 8:00-8:45 | Confirm old work on live link | PHASE_0 | all 6 checks pass |
| 8:45-11:00 | MCP server, 8 tools, auth | PHASE_1 | Inspector lists 8 tools; full order works locally |
| 11:00-11:40 | Commit, push, deploy, live MCP test | DEPLOY | order placed through live `/mcp` |
Commit before midnight, even if Phase 1 is partial (but the app must start).

## Day 2: Sat 26 Dec
| Time | Work | File | Pass means |
|---|---|---|---|
| 9:00-1:30 | Genie agent + streaming chat endpoint | PHASE_2 | multi-turn order works from a script |
| 2:00-5:30 | Web UI: login, profile, chat, trace, cart | PHASE_3 | order from browser with preview and "yes" |
| 5:30-6:30 | Deploy + commit | DEPLOY | same flow works in incognito |
| 7:30-11:00 | Guardrail hardening + tests | PHASE_4 | all trap tests pass |
Commit after each phase.

## Day 3: Sun 27 Dec
| Time | Work | File | Pass means |
|---|---|---|---|
| 9:00-1:00 | Evals: 25+ intents, fix failures, rerun | PHASE_5 + EVALUATION | report saved with 5 metrics |
| 1:00-2:00 | Bonus, ONLY if everything above passes | below | does not break tests |
| 2:00-4:30 | README, ARCHITECTURE | PHASE_6 | checklist complete |
| 4:30-6:00 | Final deploy, full live test. **Code freeze 6 PM** | DEPLOY | all live checks pass |
| 6:00-8:30 | Practise walkthrough | WALKTHROUGH | can explain each file |
| 8:30-9:30 | Submit | PHASE_6 | submitted before 10 PM |

## Bonus order (only if ahead)
1. Hinglish: add 3 Hinglish test messages, fix the prompt.
2. Voice input: browser speech recognition button that fills the chat box.
3. Time-of-day suggestion.
Skip group orders.

## If you are late or out of quota
- Cut in this order: bonus, G2 memory, G3 live tracking, UI styling.
- Never cut: confirmation id, allergen and diet checks, live MCP, evals, README.
- Antigravity quota finished: give the PHASE file to Claude chat and paste the code yourself.
