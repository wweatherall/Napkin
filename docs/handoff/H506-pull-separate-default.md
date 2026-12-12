### H506 — A pull off a face makes a separate board by default, riding on the board it came off

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: answered | For: large

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: A61 (William, 2026-12-12, in his words; replaces A53); T335; I103 (6) (an Option pull's piece grouped with
its board: A61 drops that grouping by default); A48 (a piece placed relative to the face it came off); I97 (Push/Pull
variants menu); I26b (face ties use FreeCAD expressions); T345 (linked values, later: don't build it here); G03, G04, G14.

Reading path: `python3 tools/log.py show A61` → `viewport/tools/push_tool.gd` (`separate`, `_separate_now`,
`flip_separate`, `VARIANTS`, the hint, where `op["group"]` is set) → `worker/push.py` (the branch `elif group:` that
makes the App::Part component, `_new_board_op`, A48's corner helpers).

Touches: viewport/tools/push_tool.gd, viewport/test_tools.gd, worker/push.py, worker/test_drawing.py, worker/test_op_contracts.py, worker/test_scenario.py, worker/test_undo_untouched.py

Request:
1. Default: a shape pulled off a board's face makes a separate board (its own PartDesign Body), not joined to the
   board's solid. William: "any pull, like an extrusion, the default should be that it makes a separate one." The
   variants menu's default becomes Separate piece; a user who picked Join in the menu keeps it (the menu choice is
   kept between pulls as now).
2. Option toggles Join for the pull: a press flips it, not a hold (already how `flip_separate` works; keep it, and
   the hint names what Option does now).
3. Not grouped: "for a pull, defaulting to not being part of a component is the move." No App::Part component is made
   around the two boards. Drawn inside an entered group or row, the piece joins that group as it does today (T20).
4. Rides on its board: "that location should be linked to the object it's drawn off the face on." Moving, rotating or
   resizing the board it came off carries the piece and keeps it at the same spot on that face; moving the piece
   itself changes where it sits on the face and keeps the link (William's drawer, read as option 1 on his page).
   Detaching it is a later choice, not here.

FreeCAD first: attach the piece's Body to the source board's face with FreeCAD's own attachment (AttachmentSupport,
MapMode, AttachmentOffset), so FreeCAD keeps it riding and the file reads like a person made it (G14). Refer to the
face by its geometry when you pick it (G08), and say in your response how the attachment survives the source's face
being renumbered by a later cut (FreeCAD's toponaming): if it doesn't, use an expression on Placement (as I26b does)
and say why.

What can fail:
- Undo of the pull, and undo of a later move of the source board, each give back the model as it was (the history
  test against a freshly built model).
- Save, reopen: the piece is still attached and still rides when the source moves (scenario's reopen check).
- A pull that joins (Option) still makes a Pad in the board's Body, as A53 did.
- Copies and rows: a pull off a linked copy's face, and inside a row, still behave as today (A50, T20); the existing
  scenario steps for them pass.
- The viewport's draft of a moved source shows the piece moving with it at once (G01), and a check compares that
  prediction with FreeCAD's answer (P21).

Result line: the default, the Option toggle, how the piece is attached in the file, and the riding checks.



Response — claude-walnut-1212-092309 (finishing codex-spruce-1211-225105's work), 2026-12-12:

Branch `codex/h506-pull-separate-default`, tested commit `4778837c`. Pulling a drawn profile out of a face makes a separate, ungrouped Body by default. Pressing Option flips the current pull. Choosing Join in the menu keeps Join for subsequent pulls. A joined pull still makes a Pad in the source Body.

The new Body uses FreeCAD’s AttachExtension with the source Body as AttachmentSupport, MapMode FlatFace and a local AttachmentOffset. The worker resolves the face from the profile’s plane, outward normal and overlapping area. FreeCAD maintains the subelement link from there. In the probe, a through-cut changed the supporting top from Face6 to Face5. The piece stayed in place, then rose from 20 to 30 mm when the stock thickened. Moving the piece itself edits its offset.

Checked source translation, rotation in and out of plane, thickness changes, sliding the piece, moving both together once, membership in an entered group, a later cut, and save/reopen. Undo of the pull and of a subsequent source move matched freshly built models. The Move test checked the piece’s corner during the drag and compared all six predicted bounds with FreeCAD after release. The attachment scenario passed 61 checks. The clean quick gate passed 1274 viewport checks, 229 ToolContext checks and 22 undo checks. No new decision IDs or open questions.

Changed from the brief: The integrator approved the protocol and scenario scope: “Yes: bump the protocol version and document the new_board/board metadata in worker/serve.py and docs/protocol.md (H507 hasn't started; keep the edits to those lines), and add worker/scenario/99_face_attachment.py as its own file. No changes to other handlers or scenarios. List them under Changed from the brief.” Protocol 66 carries the source BodyId on the new_board request and the exported board. The scenario runner discovers the new file automatically.
Changed from the brief: `worker/model.py` declares the optional source and `worker/session.py` exports it. `worker/assembly.py` and `worker/rotate.py` transform the offset when the piece moves independently and respect the attachment when the source moves too.
Changed from the brief: `viewport/tool_context.gd`, `viewport/test_tool_context.gd` and `viewport/tools/move_tool.gd` carry the source relationship into the Move draft. `viewport/tools/CLAUDE.md` records the new tool default.
Changed from the brief: Used the quick sections under `viewport/tests/quick/` (arc, circle, faces, line, linked, mirrorgroup, push, reject and variants), their shared harness, and the Face, Join and Mirror recorded suites. These are the files that exercise the gestures. Mirror’s fixture explicitly replays a component created by an older journal.
Changed from the brief: Refreshed `tests/reference/facetest/{bodies,status}.json`. The panel now reports its own through-cut. All five solids kept their bounds and volumes, and all 16 operation outcomes matched the baseline.
Changed from the brief: Added the repeatable face-renumbering measurement under `probes/H506-face-attachment/`. The commit hook regenerates `docs/dependency-map.md` for the new files.
Behaviour choices: With several coplanar candidates, select the supporting face with the largest area under the drawn profile (G08). Use the native FlatFace attachment and offset to keep it editable in FreeCAD (A61, G14).
Behaviour choices: B still creates a free board. An entered ordinary group takes the piece, a row station keeps its own placement, and a pull on a shared definition keeps the linked-copy behavior (A50, A52, T20). Existing journal operations retain their original grouping.
For the integrator: Five of six recorded suites matched the unmodified checkout at `2f183bf8`, including Mirror and Move. Those two still differ from the checked-in references on that checkout (H504). Face matches its updated reference. No additional merge steps.
Result: 4778837c; clean quick gate with 1274 viewport checks, 61 attachment scenario checks, 22 undo checks; separate by default, Option flips to Join, and a native FlatFace attachment carries the piece through moves, rotation, resize, a renumbered face and reopen.
