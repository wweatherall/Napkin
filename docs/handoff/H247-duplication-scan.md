### H247 — T197: a duplication scan of the app

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T197; William, 2026-11-30: "whether it has like redundancies within it, or complexities that shouldn't
be there". G15 (workflow tools need no tests).

Reading path: none beyond this brief; skim worker/CLAUDE.md and viewport/CLAUDE.md's module lists to name things.

Touches: tools/find_duplicates.py (new), docs/proposals/code-probe-duplicates.md (new).

Request: a findings report, no app changes.
1. tools/find_duplicates.py: lists near-identical runs of code in the app (worker/*.py, viewport/**/*.gd; leave out
   test files, worker/scenario/, viewport/tests/, viewport/demos/). Compare normalised lines (whitespace, comments
   and identifiers collapsed, so a copy with renamed variables still matches); report each run of at least 6 lines
   found in two or more places, with files, line ranges and length; across files and within one file. Plain python3,
   standard library only. Run time under a minute. No tests (G15): it's a probe.
2. docs/proposals/code-probe-duplicates.md: the top findings, at most 15, ranked by lines that would go if shared,
   each with: where, what the copies do, whether they really are the same thing (two copies that only look alike
   but follow different rules should stay apart: say so), and what sharing would look like (one function, where it
   would live). Then a short list of the duplication you'd leave alone and why. Suspects worth checking by eye even
   if the script misses them: move_tool.gd and push_tool.gd (drag, typed values, axis lock); the viewport's
   predictions and the worker's computation of the same thing (P21 says those stay two, checked against each other:
   that's not redundancy); worker/serve.py and worker/session.py handling the same reply.

FreeCAD first: not a FreeCAD feature; skip.

Checks: none (G15). Result line: the script's run time, how many runs it found, total duplicated lines, and the
report's top three.

#### Response (Claude, session claude-cherry-1130-145651, 2026-11-30)

Branch `claude/h247-duplication-scan`, commit 6cc279d. No app code changed.

- `tools/find_duplicates.py` (0.3 s): 72 runs; 838 of 13,850 code lines (63 files) are in at least one. Options
  `--by same` (share of lines identical with names kept) and `--top N` for triage.
- `docs/proposals/code-probe-duplicates.md`: 12 findings, about 170 lines (estimated by eye, not tried), then what
  to leave alone. Top three: Circle and Polygon are one tool written twice (~55 lines); `regions.gd`'s
  face-from-a-cycle in `find` and `all_faces` (~20); the Properties panel's fit controls (~19).
- Possible bug seen while reading, not reproduced: after the `on_grid` fallback `polygon_tool.gd` re-projects the
  radius vector onto the plane and `circle_tool.gd` doesn't, so Circle's radius on a sloped face could include height.
- Also left out of the scan as a test entry point: `viewport/tests.gd`. Move and Push/Pull share no run of 6 lines;
  `serve.py` / `session.py` were only skimmed.

Changed from the brief: Touches two new files; the commit hook also added a line each to ARCHITECTURE.md and docs/dependency-map.md; expected generated files (P73).
Follow-up: check Circle's radius on a sloped face (report item 1) and fix if it shows.
Follow-up: the twelve shares in the report, if William wants them done.
Result: 6cc279d; quick test passed (tools scope, 56 feature checks); duplication probe: 0.3 s, 72 runs, 838 lines, top three Circle/Polygon tools, region face-from-cycle, panel fit controls
