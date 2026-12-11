### H444 — A through screw hole goes through material a pull added in front of it (investigate, then fix)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: fix
Brief effort: files_read=4 questions=0 revisions=0 full=true

References: William's feedback bundle `2026-12-10 224951` (*"I think the last screw hole should have applied after
the pull. is this possible?"*); H414 (`worker/hole.py`: one PartDesign::Hole on a placed point sketch); H408 (an
edit made while stepped back goes in before the later steps); G14 (FreeCAD first).

What the bundle shows (ops.json): a board with screw holes, through, on its front face; William stepped back to step 9
of 10, pulled a line profile out of the front face 207 mm (it went in before the later step), then went to the
latest step. The last screw hole (step 11, after the pull in the list) didn't go through the new material in front
of it. Two likely causes, to tell apart first: the Hole's sketch sits on the old front face, so it starts inside the
new material; or "through" is a fixed depth worked out when it was made rather than FreeCAD's Through all.

Reading path: `worker/hole.py` (`op_hole`, depth and placement) → FreeCAD's PartDesign::Hole (`DepthType`
"ThroughAll", its sketch's placement and reversed direction) → `worker/naming.py` (`shape_chain`) → the bundle's
ops.json (`python3 tools/READ_WILLIAMS_FEEDBACK.py "2026-12-10 224951"`; replay its ops in a scenario).

Touches: worker/hole.py, worker/scenario/87_hole_tool.py

Request:
1. Replay the bundle's ops and say which cause it is (or what else), with the FreeCAD properties that show it.
2. Fix it so a through hole goes through the whole board as it is now, whichever steps came before it, using
   FreeCAD's own Through all if it does the job (G14). A blind hole keeps its depth from the face it was drilled on.
3. If the hole's sketch must move when an earlier step adds material in front of it, say how it is found again
   (by geometry, A03), and what happens when the face it was on is gone.

What can fail:
- Hole through a board, then step back and pull material out in front of it: forward again, the hole goes
  through the new material too (`Check: worker/scenario/87_hole_tool.py`). Plant the fault first: today's code
  must fail this check.
- A blind hole keeps its depth (`Check: worker/scenario/87_hole_tool.py`).
- Save and reopen: the same (`Check: worker/scenario/87_hole_tool.py` under `--deep`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; `worker/scenario/87_hole_tool.py` with `NAPKIN_SCENARIO_DEEP=1`.

Response (sonnet-coder, claude-maple-1211-005843, 2026-12-11):
- **1. The cause: the sketch.** I replayed the bundle's ops (`probes/H444-hole-after-pull`). The last hole
  (`Hole008`, *Hole 304.8 mm*) is `DepthType = ThroughAll`, so "through" was not a fixed depth. Its sketch
  (`Sketch009`) stayed at `Placement.Base = (160, 0, 220)` with its normal along −y: that is the old front face, y = 0.
  The pull (`Pad001`, Length 207, Direction −y) went in before it and filled y = −207…0. A Hole drills from its
  sketch plane along minus the sketch normal (+y), so it went back through the board and left the 207 mm in front
  untouched. (Side note: FreeCAD's plain `BoundBox` of that shape is loose around the 24" countersink cone and looks
  wider than the board; `optimalBoundingBox` sits inside it.)
- **2. The fix.** FreeCAD's Through all does the job once the sketch is on the surface. `hole.reseat_through_holes()`
  runs after every native op in `model.apply`, beside H415's dress-up re-find and before it, so a later fillet's
  edges are found on the moved hole. For each Napkin through Hole, two `isInside` tests 0.01 mm either side of the
  sketch point show whether it sits on the surface (material behind, air in front), which is the usual case and
  costs nothing more. If it doesn't, the sketch moves along its own axis (the hole's direction stays, the
  countersink or counterbore goes on the new face), in chain order, recomputing after each move. The move happens
  inside the op's transaction, so undo takes it back. Blind holes don't move (their depth stays measured from the
  face they were drilled on).
- **3. Found again by geometry (A03).** A line along the hole's axis is intersected with the hole's base shape
  (`BaseFeature`). If the sketch is buried, it moves out to the far end of the run of material it sits in. If a
  cut has taken its face away (air in front and behind), it moves back to the next surface behind it, along the
  drilling direction, so the head cut lands on the new floor. If there is no material on the axis at all, the
  sketch stays where it is and the hole removes nothing; FreeCAD keeps it valid. Nothing is refused.
- **Tests.** `87_hole_tool.py` has two new steps. A #8 countersunk through hole, then a step back and a 12 mm pull
  of the top: the volume drops by a 30 mm hole with its countersink, and the sketch is at z = 30. A 10 mm blind hole
  in the same sequence keeps its sketch at z = 18 and its volume. Plant: with the hook taken out of
  `model.apply`, the through step fails twice (308.53 mm³ removed instead of 491.00; sketch at 18.0). 87_hole_tool
  deep (`NAPKIN_SCENARIO_DEEP=1`) passes 165/0. In the quick test, everything passes: scenario lanes 1013/0 and
  1483/0, link composite 130/0, viewport 1114/0. The bundle replayed with the fix puts the sketch at y = −207 and
  leaves no material on the hole's axis.

Changed from the brief: `worker/model.py` gets three lines in `apply` to call the re-seat. That call is the
mechanical consequence: no op in hole.py runs when another op inserts a step (P73). Also `probes/README.md` (one
row) and the new probe folder.
Behaviour choices: a blind hole buried by a later-inserted pull stays where it was drilled, so it is now a hidden
pocket inside the board. That is my reading of "keeps its depth from the face it was drilled on". If William would
rather it follow the new face, keeping its depth from there, it's one condition in `reseat_through_holes`.
Result: 3b53799d; quick test green; William's bundle: the last hole now goes through the pull in front of it.
