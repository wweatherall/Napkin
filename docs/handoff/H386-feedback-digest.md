### H386 — William's app feedback from 2026-12-08 evening: reproduce, small fixes, To-dos

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: medium

Kind: feedback digest
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William's feedback bundles below, all on `04_Napkin_Drawings/wall mount.FCStd`, app b6ad69eb. Already
handled by the integrator, so not listed here: `204843` (lost board: its own job, H385), `211216`, `210831`,
`211543`, `205735`, `210230` (praise, passed on), `211935` (countersunk screw holes: a Work list item for William).

Touches: viewport/ (small fixes only, each named), 03_Past_Decisions/ (To-dos)

Request:
1. Read each bundle with `python3 tools/READ_WILLIAMS_FEEDBACK.py "<name>" --no-mark` (the merge marks them read). Look
   at its screenshot.png; its state, replay and godot.log say what tool he was in and what he did.
2. Sort each into one of three, in the response, one line per bundle:
   - **Bug, small fix** (P22: nothing he'd notice beyond the bug going away, ~30 lines, no protocol, file format or
     saving): reproduce it in a quick test or feature test, fix it on your branch, name the file under `Changed from
     the brief:`.
   - **Bug, bigger**: reproduce it if you can and write a Work list item (`python3 tools/RECORD_A_DECISION.py`, kind T)
     saying what you saw, where the code is, and what a fix would take.
   - **Idea or design question**: write a Work list item in William's words with your recommendation and, where he
     asked, what SketchUp (and Blender/FreeCAD, where he named them) does (G03). Don't build it.
   Don't ask William one question per bundle: he reads the To-dos. Ask (`job.py wait`) only if a small fix can't go on
   without his answer.
3. Notes from the integrator, to save you reading:
   - `210807` and `211323`: a highlighted line left over from an earlier pull stays on screen and gets in the way of
     the fillet; likely one bug, reported twice.
   - `211033` has two points: the fillet draft needs a larger circle so it reads as round, and Cmd-Shift-F (feedback)
     doesn't fire while a toolbar menu is open; `211055` is the same as the second ("feedback can't be triggered from
     menu items"), so one fix for both if it is small.
   - `205545` ("I can't push this face") and `204957` (no parallel guide line): reproduce from the replay before
     deciding they're bugs.
   - `210132` (click blank space to leave a group): SketchUp does close the group when you click outside it; say how.
   - `211818` (push/pull on a filleted edge; should fillets always come last in FreeCAD's order?) and `211704` (edit a
     fillet's radius afterwards, per corner) are design questions for one Work list item each, with a recommendation
     that fits G02 (ordinary editable FreeCAD features).

Checks: `tools/TEST_YOUR_CODE_FAST.sh` if you change code; none otherwise (G15).

Result line: how many bundles, how many small fixes, how many Work list items written.

William's feedback
- bundle: 2026-12-08 204745
- bundle: 2026-12-08 204957
- bundle: 2026-12-08 205031
- bundle: 2026-12-08 205545
- bundle: 2026-12-08 205949
- bundle: 2026-12-08 210132
- bundle: 2026-12-08 210445
- bundle: 2026-12-08 210547
- bundle: 2026-12-08 210647
- bundle: 2026-12-08 210807
- bundle: 2026-12-08 211033
- bundle: 2026-12-08 211055
- bundle: 2026-12-08 211323
- bundle: 2026-12-08 211704
- bundle: 2026-12-08 211818
