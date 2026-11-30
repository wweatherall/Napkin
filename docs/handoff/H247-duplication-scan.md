### H247 — T197: a duplication scan of the app

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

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
