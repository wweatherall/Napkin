### H254 — T204: probe the cost of a snapshot per op, measured in FreeCAD 1.1.4

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T204; A23 (each action is one FreeCAD undo transaction); the code probe review,
docs/proposals/code-probe-review.md findings 19 and 20; William, 2026-11-30, asking what "a snapshot per op" would
mean and saying to commission a probe.

The question. Today `Session.sync` keeps the common op prefix, takes the rest back with FreeCAD's undo, and
applies the new ops. FreeCAD 1.1.4 keeps only 20 undo steps (even with MaxUndoSize raised) and its undo doesn't
restore Visibility, so Napkin also keeps a journal rebuild, a floor copy (`NapkinFloor.FCStd`) and
`show_as_hidden()` after every sync. The alternative: keep a copy of the document after each op (or a
**keyframe** every K ops and replay at most K-1), and take an action back by loading the copy, with FreeCAD's undo
turned off. Would that be fast enough and small enough to replace the undo machinery?

Reading path: worker/CLAUDE.md "Sync, undo, saving"; worker/session.py `sync`, `_rebuild`, `_capture_floor_bytes`,
`save`, `finalize_fcstd`; findings 19 and 20.

Touches: docs/proposals/snapshot-probe.md (new). No app code: probe scripts go in your worktree's scratch/.

Measure, with `freecadcmd` and isolated `-u`/`-s` config (as the tests do), on three models: the scenario fixture
(tests/scenario_fixture.json), one of ~50 boards with arrays, mirrors, links and holes (build it from scenario
story ops), and one of ~200 boards (the `--heavytest` model if one exists; else build it). Three runs each, with
the load average.
1. Making a copy: every way FreeCAD offers to capture a document (save to a temporary file, `saveCopy`, copying
   the objects into another open document, anything else you find under /Applications/FreeCAD.app/Contents/
   Resources/Mod/ or the App API); time and bytes for each.
2. Taking it back: time to make a copy the live document again (open the file, swap the session's `doc`), and
   that everything Napkin relies on survives: BodyIds and other SS* properties, expressions (array_follow,
   through_all), App::Links, mirrors, Tip, Visibility, materials, and that `Model.bodies()`/export give the same
   answer. Then today's numbers for the same steps: FreeCAD undo of 1, 5 and 20 ops, and a rebuild past 20.
3. Cost per action: the time a sync gains if each op also captures a copy (could it happen after the reply, in
   the idle time before autosave?), and sync time with FreeCAD's undo off (`UndoMode` 0) against on.
4. Memory: copies for 100 ops held in memory, per model.
5. Keyframes: worst-case undo time for K = 5, 10, 20, against a copy per op.

Then docs/proposals/snapshot-probe.md: the tables; what code would go (in session.py, by function, with line
counts) and what would stay; what could break (outside FreeCAD saves and the undo floor, two windows, autosave);
and a recommendation: keep today's design, keyframes, or a copy per op, with the numbers that decide it. If no
way of copying is fast enough, say so plainly: that is a useful answer.

Checks: none: this job measures and reports. Result line: the recommendation and the two or three numbers behind it.

**Response (Claude, opus-coder, 2026-11-30)**: branch claude/h254-snapshot-probe, commit 5e85071.
docs/proposals/snapshot-probe.md has the five tables (fixture, 50 and 200 boards, three runs each, load 2.8 to 4.2),
fidelity checks, the session.py code by function, the risks and the recommendation. Verified: open-from-saveCopy
restores every SS* property, expression, link, mirror, Tip, Visibility and material, and gives the same
export; `restoreContent` loses every `through_all` expression and `copyObject` changes stock frames and cuts, so
neither can be used. FreeCAD's `UndoRedoMemSize` reads 0 in freecadcmd, so FreeCAD's undo memory is unmeasured
(process RSS is given instead). No IDs added; no open questions.
Changed from the brief: it said measure with the --heavytest model if one exists; there is none saved (heavy.gd opens any --model), so the ~200 model is the fixture unit forty times; the brief allowed building it.
Changed from the brief: probe scripts were to stay in scratch/; I also copied them and the raw results to comitatus/04_Personal_Space/opus-coder/Code_Experiments/h254-snapshot-probe/ so the report's numbers can be rerun after the worktree goes.
Follow-up: a job to rebuild past 20 undo steps from the newest autosave's bytes (save() keeps the last few, tagged with their ops; the floor copy becomes keyframe 0): 5.4 s to about 0.3 s plus replay on 200 boards; no change within 20 steps.
Result: 5e85071; quick test passed (tools scope); keep today's design: undo of one action on 200 boards is 10 ms today against 304 ms from a copy, a copy costs 160 ms per action while UndoMode 0 saves nothing, and 100 copies hold 124 MB without outliving the session; worth a follow-up: rebuild past 20 from the latest autosave (5.4 s today).
