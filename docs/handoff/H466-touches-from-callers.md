### H466 — Tooling: Touches suggested from callers and covering tests when a brief is numbered

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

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

Response — sonnet-coder (claude-walnut-1211-085109), 2026-12-11: branch claude/h466-touches-from-callers.
- `brief_touches.suggest_touches(root, paths, text)` returns {path: reason}. For each code file in Touches it gives
  the tests covering it: `test_<stem>`, a quick test named after it (`viewport/tests/quick/<stem>.gd`, a tool's
  without `_tool`), and the coverage map's *closest* tests (the ones running the most of its functions). "Covers it at
  all" named half the worker suite for serve.py, so it isn't used. For each file the brief renames, moves or splits
  (`renamed_files`), it gives the files that use it (dependency_map's used-by) and the tests that load it (`res://` or
  `import`). A moved file with more than 8 users becomes one line pointing at `dependency_map.py callers <file>:<name>`
  rather than a list.
- `renamed_files` reads the brief only, cut where its response starts (an archived brief carries both). A sentence
  with rename/move/split/extract/"out of"/"its own file" gives the .gd and .py files it names. If it names none,
  it gives Touches' code files, but only when the sentence talks about code (a file, function, class, signal or a
  `name`), since "Rename" is usually Napkin's own Rename op.
- `handoff.py check` (H462's notes, so numbering prints it too) adds `H466-x.md: Touches: tests and callers to
  consider, add or say why not: tools/test_handoff.py (test covering tools/handoff.py), ...`, leaving out what
  missing_touches already names, plus `renames or moves <file> (N files use it: ...)` lines. A `(not <path>: why)`
  aside answers a suggestion. These are notes only: fill_staged doesn't write them in, because an extra Touches path
  holds other jobs back (P45 overlaps). It fails open.
- Measure (`probes/H452-measure-phase-1/friction.py --suggest`, section 4): the last 40 merged briefs with a predicted
  Touches, each run on its merge's first parent (the tree the brief was written against), from the Touches it
  predicted:
  - **Caught: 3 of 75 missed files, in 3 of the 24 briefs that missed any** (H408 and H446
    `worker/test_op_contracts.py`, H438 `viewport/test_document.gd`).
  - **Suggested: 64 files (1.6 a brief), 61 not changed by the job**, in 24 briefs. Most often worker/test_scenario.py
    (9) and viewport/test_document.gd (6). These tests ran anyway, since a merge runs the tests covering what changed.
  - Why so few: the misses are 38 code, 22 test and 15 doc files, and only 19 of the 75 (all code) are even one import
    step from a listed file. Behaviour tests (quick tests that change because a string or a gesture did), guides and
    protocol.md aren't in any graph.
  - The looser versions I tried were worse. The first draft (every coverage-map test, rename on any word) caught 12
    for 265 extra: H438's rename named main.gd, which 79 files load. Used-by callers for every listed file, not just
    renamed ones: 2/70, 4/99 and 7/170 (caught/extra) with caps of 3, 5 and 8 users.
  - So it keeps the brief's rule (callers only on a rename) and the tight test list.
- On H466's own brief it suggests tools/test_handoff.py, which this job did change. It also raises a false
  "renames dependency_map.py", because this brief is about renames.
- Tests: test_handoff.py §3c (the notes line through the CLI in the scratch repo: suggestion, not repeating
  missing_touches, the many-users line, the aside) and §8 (the real suggester on a small tree). Six planted faults
  (aside ignored, no cap, Rename op counted, response counted, `_tool` kept, callers always) each fail one check.
  test_handoff 38/0.
Behaviour choices: suggestions are notes, never filled in (see above); 8 users is the cap (`MANY_USERS`).
Changed from the brief: tools/test_handoff.py (its tests, P73). dependency_map.py untouched: used-by and
`repo_code_and_test_files` already do what's needed.
Follow-up: the misses a graph can't see (behaviour tests, guides, protocol.md) want another source. One candidate:
co-change history (files changed together in past merges, from jobs.jsonl), measured the same way.
Result: quick (tools) green (handoff 38/0, integrate 129/0, number_ids 56/0); measure 3 of 75 misses caught for 61 extra in 40 briefs
