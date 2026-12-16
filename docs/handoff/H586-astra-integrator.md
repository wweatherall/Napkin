### H586 — Give Astra a personal integrator space (T373)

Author: cedar | Date: 2026-12-15 | Status: open | For: medium, gemini
Kind: tooling
Item: T373
Completes: T373
References: T156, T150, docs/proposals/T373-astra-integrator.md
Brief effort: files_read=6 questions=0 revisions=0 full=true

Today (2026-12-15): The current lock already reports holder_agent codex, model gpt-6.3-astra. Startup, launch and log_note still use opus-integrator. Cedar handles the separate comitatus entry script, space creation and moving just cedar's three earlier entries. Work only in Napkin.
Reading path: tools/integrator.py take and log_note, tools/startup.py INTEGRATOR_SPACE and --space, tools/launch.py space_of and launch, tools/personal_space.py template and add.
Touches: tools/integrator.py, tools/launch.py, tools/personal_space.py, tools/startup.py, tools/test_integrate.py, tools/test_integrator.py

Request:
- Provide one resolver in tools/personal_space.py named integrator_space(root), where root is the main checkout. Read the existing lock's holder_agent and model. Give all GPT Astra versions the exact name astra-integrator. Keep Opus at opus-integrator, Gemini families as in the draft, and use stable separate names for other families. Never use session names as paths. Preserve a safe legacy fallback for missing records.
- Use it for log_note (including automatic merge notes) and the integrator startup brief. Keep explicit --space. Avoid displaying a Claude usage annotation for another model. Leave worker spaces and lock semantics alone.
- A hopper launch builds its brief before taking the lock. Resolve its intended model via the same family mapping and pass its space in NAPKIN_SPACE to the organization's --no-lock subprocess and the launched session. Today's launcher uses Claude. Do not change providers or routes.
- No edits in comitatus or real personal logs. Tell cedar the resolver's calling convention. No changes to brief length or priorities in this job.

Checks: Exercise temporary locks for the draft cases, independent reads/writes, missing metadata and launch before lock transfer without changing the live lock. Run tools/TEST_YOUR_CODE_FAST.sh.

Response — Gemini, 2026-12-15:

Resolution:
