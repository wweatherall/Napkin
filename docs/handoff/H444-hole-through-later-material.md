### H444 — A through screw hole goes through material a pull added in front of it (investigate, then fix)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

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
