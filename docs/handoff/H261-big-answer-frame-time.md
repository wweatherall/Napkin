### H261 — T212: does the window stutter while it takes in a large answer?

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T212; G01 (input never waits on FreeCAD); your review, docs/proposals/architecture-review-codex.md,
"What I would rank first" 3; H257 (the boards now travel in the reply: 361 KB on 200 boards). William, 2026-11-30:
exploratory; if you run out partway, write what you have.

The question. `viewport/worker_client.gd` decodes the whole reply and calls its handler in one frame, and the
presenter may then build every new mesh node before input gets another turn. On a large model, how long is that
frame, and would a person feel it?

Touches: docs/proposals/big-answer-frame-time.md (new).

No app code: timing hooks and scripts stay in your
worktree's scratch/ (a temporary print in a copy of the viewport is fine; don't commit it).

Request:
- A 200-board model: the snapshot probe's scripts build one (comitatus/04_Personal_Space/opus-coder/
  Code_Experiments/h254-snapshot-probe/); `--heavytest --model=<file>` and `--perftest` (viewport/tests/suites/)
  are the existing timing suites.
- Measure, three runs each, with the load average: the longest frame and the time to first draft for (1) opening
  the model, (2) one Push/Pull confirmed, (3) a reload after FreeCAD saved it, (4) undo shown from the cache and
  undo past it. Split the long frame into: JSON decode, the reply handler, mesh loading, node building.
- Say which of those would be felt (a frame over ~50 ms is a visible hitch; over ~100 ms input feels stuck), and
  the cheapest fix for the worst (decode off the main thread, build nodes over several frames, smaller replies).

Result line: the worst frame, where its time goes, and whether it needs fixing.

**Response (Claude, Sonnet 5.5, 2026-11-30, session claude-birch-1130-194810).** Branch codex/h261-big-answer-frame-time,
commit c6bea58. The report is docs/proposals/big-answer-frame-time.md. 200 boards, nine runs (three as now, three with
materials warmed, three with one push), load 9 to 21. Worst answer frame 247 ms on open (176 ms of it drawing); the
first Push/Pull draft of a launch takes 200 ms (13 ms with the shaders warmed, tried in a scratch copy); reload 89 ms;
undo past the cache 61 ms; cached undo 45 ms; JSON decode 6 ms. Codex built the model script and most timing points.
No app code changed; `job.py test` passed (tools scope). Not found: what the open frame's one-time draw is.

Changed from the brief: run `--heavytest --model=<file>`; not run (its script clicks places on one holed panel), the
probe drove its own suite on the 200-board model and `--perftest` ran once; the brief named it as an existing timing suite.
The empty draft docs/proposals/T212-big-answer-frame-time.md is left as it was (not on Touches).

Follow-up: warm the wave shaders and a board material in `_warm_up_previews` (first Push/Pull draft 200 -> 13 ms; launch's first frame 365 -> 646 ms).
Follow-up: name mesh files by content, not `Shape.hashCode()` (worker/export.py:shape_key): a reload or rebuild renames all 200 and the window rebuilds them (about 35 of 89 ms, estimate).

Result: c6bea58; quick test (tools scope) passed; report: worst answer frame 247 ms (open, mostly one-time drawing), first Push/Pull draft 200 ms and fixable by warming shaders, reload 89 ms
