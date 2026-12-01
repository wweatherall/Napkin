### H261 — T212: does the window stutter while it takes in a large answer?

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: codex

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
