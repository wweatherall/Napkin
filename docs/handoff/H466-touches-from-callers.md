### H466 — Tooling: Touches suggested from callers and covering tests when a brief is numbered

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H462) | For: small

Kind: tooling
Brief effort: files_read=4 questions=0 revisions=0 full=true

References: `docs/proposals/phase-1-measure.md` (H452); T329; William, 2026-12-11: *"how did the timing probe go to see if we're getting any savings with our architecture changes?"* `docs/proposals/architecture-plan.md` "Beside the phases": *"Touches built by a tool (H263 friction 1, 48% of
jobs): when the integrator writes a brief, dependency_map.py callers and the coverage map suggest the callers and
the covering tests."* H452 section 3: Touches misses rose to 61% of jobs; most missed: `test_tool_context.gd`,
`BOARD.md`, `tool_context.gd`, `test_op_contracts.py`, `main.gd`, `serve.py`, `docs/protocol.md`. H462 makes the
check run before the commit; this makes it suggest better.

Reading path: `docs/proposals/phase-1-measure.md` section 3 → `tools/brief_touches.py` → `tools/dependency_map.py`
(`callers`) → `tests/test_coverage.json`, `tests/test_inventory.json` → `probes/H452-measure-phase-1/friction.py`.

Touches: tools/brief_touches.py, tools/dependency_map.py, tools/handoff.py, probes/H452-measure-phase-1/friction.py

Request:
1. For each code file in a new brief's Touches, suggest its callers (`dependency_map.py callers`) when the brief
   renames or moves something, and the tests that cover it (the coverage map), as "add or say why not" lines.
2. Measure it: run the suggester on the last 40 merged briefs and count how many of their misses it would have
   caught, and how many extra files it suggests (too many is its own failure). Report both in the response.

Checks:
- The 40-brief count; `tools/TEST_YOUR_CODE_FAST.sh` (handoff tests green).
