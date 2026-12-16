### H586 — Give Astra a personal integrator space (T373)

Author: cedar | Date: 2026-12-15 | Status: answered | For: medium, gemini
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
Implemented family-based integrator personal space resolution for Astra and other integrator models (T373):

- `tools/personal_space.py`: added `integrator_space_of(agent=None, model=None)` and `integrator_space(root=None)`.
  - Calling convention for cedar (`IM_THE_INTEGRATOR.py`): `personal_space.integrator_space(root)` takes `root` (the main checkout path, or `None` to resolve via `main_root()`), reads the lock's `holder_agent` and `model` (never `holder` session names), and returns the space name string (e.g. `astra-integrator` for any GPT Astra version, `opus-integrator` for Opus or missing/legacy records, `gemini-<variant>-integrator` for Gemini Hydrogen/Neon, and `<family>-integrator` / `<agent>-integrator` for other families). `integrator_space_of(agent=None, model=None)` is also available when resolving an intended model before the lock is taken.
- `tools/integrator.py`: updated `log_note` (used by `integrator.py note` and `job.record_journal` for automatic merge/answer/return notes) to resolve the target space via `personal_space.integrator_space(main)`.
- `tools/startup.py`: updated `role == "integrator"` to use `space or os.environ.get("NAPKIN_SPACE") or personal_space.integrator_space(main_repo or root)`, and added `is_claude_integrator_space()` so Claude 5h usage annotations (`fetch_log_claude_5h` / `annotate_integrator_log_lines`) are only shown for Claude integrator spaces.
- `tools/launch.py`: updated `space_of("integrator", model)` to use `personal_space.integrator_space_of(...)`, and updated `launch_agent("integrator", ...)` to pass `NAPKIN_SPACE` in `env` to the `IM_THE_INTEGRATOR.py ... --no-lock` subprocess as well as the launched session command.
- `tools/test_integrator.py` and `tools/test_integrate.py`: added tests covering temporary locks for all draft cases, versioned Astra models, other families, missing/legacy metadata, independent `log_note` reads/writes, skipping Claude 5h tags for non-Claude integrators, `--space` and `NAPKIN_SPACE` precedence, and `launch_agent("integrator", ...)` before lock transfer.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed all 16 tools feature suites (`LOCK TESTS: 30 passed, 0 failed`, `INTEGRATE TESTS: 211 passed, 0 failed`; viewport skipped, tools-only).

Resolution:
