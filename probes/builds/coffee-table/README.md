A coffee table in inches built in Napkin by mouse and keyboard only (H781, 2026-12-22): the log, what followed when resizing 36" → 40", the export check, and what would have made it shorter.

Built with `../drive/`. No app code changed. Every step sent in the final session is in `steps.log`.

## Result

`coffee-table.FCStd`, `bodies.json`, `pictures/finished-side-1.png`, `pictures/finished-side-2.png`, and `pictures/mortise-check.png`.

All 9 parts are exact to the hundredth of a millimetre (from `bodies.json`, exported by `File > Export > Drawing and cut list`):

| Part | Count | Should be (in) | Exported `bodies.json` (mm) | Is (in) |
|---|---|---|---|---|
| Legs (`b1`, `b2`, `b11`, `b12`) | 4 | 1-1/2 × 1-1/2 × 16-1/4 | 38.1 × 38.1 × 412.75 | 1.500 × 1.500 × 16.250 |
| Long aprons (`b13`, `b14`) | 2 | 3/4 × 3 × 32-1/4 (31 shoulder + two 5/8 tenons) | 19.05 × 76.2 × 819.15 | 0.750 × 3.000 × 32.250 |
| Short aprons (`b18`, `b20`) | 2 | 3/4 × 3 × 16-1/4 (15 shoulder + two 5/8 tenons) | 19.05 × 76.2 × 412.75 | 0.750 × 3.000 × 16.250 |
| Tabletop (`b21`) | 1 | 3/4 × 20 × 36 (1" overhang all round, 1/4" fillet) | 19.05 × 508.0 × 914.4 | 0.750 × 20.000 × 36.000 |

- Total height: 16-1/4" legs + 3/4" top = **17.000"**.
- Apron setback: **1/4"** from the outer faces of the legs on all four sides.
- Mortise-and-tenon joints (8×): each tenon is **1/4" thick × 2" tall × 5/8" long**, centered on the 3/4" × 3" apron end (1/4" shoulder front/back, 1/2" shoulder top/bottom). Inside each 1-1/2" square leg, perpendicular tenons have **1/8" corner clearance** (no overlap). All 8 mortises were cut from the tenons in one `Tools > Solid Tools > Trim` operation (`pictures/mortise-check.png`).

## Log

| # | Step | What happened | Mark |
|---|---|---|---|
| 1 | `Units > Inches as fractions (99 1/4")` | Switched cleanly; persisted across restarts. | |
| 2 | First leg: Rectangle `1 1/2,1 1/2` at origin, Push/Pull `16 1/4` | First try; fractional inch input works nicely. | |
| 3 | Copy FL → FR (`32 1/2` along +X) | First try; yellow `+` badge and `changes 2 linked boards` tip. | |
| 4 | Box-select FL+FR, Move-Copy with `left` arrow lock, type `16 1/2` | **Went along −X (red axis) instead of +Y (green axis)**, lining all 4 legs up in a row (`50 1/16"` span). Undid and copied by gliding directly along the green axis (`on green axis` inference line), which worked. | bug |
| 5 | Properties on the 4 linked legs | Showed `Overall size: X ~50 1/16", Y 1 1/2", Z ~20 1/16"` before undo (expected). Even with 2 legs selected, Properties said "Select a piece or a compound to inspect its properties." | confusing |
| 6 | Draw front apron on FL's inner `+X` face with `View > New board on faces (B)` ON | Tooltip **still said `changes 4 linked boards`** even with `B` ticked. Clicking the top-front corner picked the **top** face (refused, same as H780). Locking with `↓` picked the right face, but typed `3/4,3` oriented `(Z, Y)` and stuck out in midair. Switched to drawing aprons freestanding on the ground and placing them via Properties. | confusing |
| 7 | Front apron: `31,3/4`, Pull `3`, guides + tenons on both ends (`1/4,2` pulled `5/8` joined) | Worked on both ends. However, Properties showed `Y on face: 1/2"` on the left tenon and `0"` on the right tenon (not centered); fixed both to `1/4"` and `Z on face: 1/2"` in Properties. Also, Properties' `Dimensions` header showed the **last addition's** box (`1/4" × 2" × 5/8"`) instead of the board's full size. | confusing |
| 8 | Position front apron (`X = 1 1/2", Y = 1/4", Z = 13 1/4"`) and Copy `16 3/4"` along +Y for back apron | Both aprons landed flush with the legs, set back 1/4", linked as 2 instances. | |
| 9 | Side apron (`3/4,15`, Pull `3`): draw tenon #1 on one end, then draw tenon #2 on the opposite end | **Rejected on both tries (`Board 15` and `Board 18`)**: after adding a joined tenon on one end of a Y-oriented board, FreeCAD rejects **any** Rect or Push/Pull on the opposite end face with raw vector coordinates: `Rect: no face of 'Board 18' faces [0.0, 1.0, 0.0] through [387.366, -382.5, 62.246]` (`pictures/stuck-board15-no-face.png`, `pictures/stuck-side-apron-second-tenon-rejected.png`). | bug |
| 10 | Workaround for side apron tenon #2 | Drew a freestanding `1/4" × 5/8" × 2"` tenon, placed it at `X = 1/2", Y = 16 1/2", Z = 13 3/4"`, hid the legs, and joined it with `Tools > Solid Tools > Union`. First try succeeded once enclosed cleanly. | |
| 11 | Copy left apron `32 3/4"` along +X for right apron | First try. All 4 aprons form a clean, zero-overlap ring (`pictures/note-trim-check.png`). | |
| 12 | Orbiting around the apron ends | Easy to lose the model near top view; **no Zoom to Fit or standard views (Top/Front/Iso)** in any menu. Had to restart `drive.py` twice to reset the camera to the saved model. | missing |
| 13 | Cut all 8 mortises: box-select all 8 boards, `Tools > Solid Tools > Trim`, drag 4 legs to `Loses material`, press Enter | **Excellent UI and worked in one shot** (`2937 ms`). Clean 1/4" × 2" × 5/8" mortise cut into each leg face (`pictures/mortise-check.png`). | |
| 14 | Check leg and apron Properties after `Trim` | **`Trim` turned all 4 legs and all 4 aprons into static `BaseFeature` solids**: legs lost their 4-instance link, long aprons lost their 2-instance link, and all 8 lost their editable `Rectangle & Pull` lengths and `Pick face...` tie buttons. | bug |
| 15 | Tabletop: `36,20`, Pull `3/4`, position at `(-1", -1", 16 1/4")`, Fillet `1/4"` | First try. Note: clicking the top face rounded all **12 edges** of the tabletop (`12 edges`, not just the 4 top edges). | confusing |
| 16 | `File > Export > Drawing and cut list` | Driver window stops with: `no drawing script to write the PDF (--drawing=<path to drawing.py>)`. Only raw `bodies.json`, `views.json`, and `part_views.json` are written. | missing |
| 17 | Change length 36" → 40": edit tabletop `Rectangle Length` | **Refused**: `Property Edit: FreeCAD couldn't recompute: Fillet 6.35 mm` (`pictures/stuck-top-40-refused-fillet.png`). Same class of bug as H780; also prints metric `6.35 mm` even though units are fractional inches. | bug |

## Step 3: Changing 36" → 40"

- **What followed:** Nothing.
- **Why:**
  - The tabletop refused `36"` → `40"` because of the later `1/4"` fillet (`FreeCAD couldn't recompute: Fillet 6.35 mm`).
  - Rolling back to Step 1 (`Rectangle & Pull`) in Board history did not make `Dimensions X` editable.
  - All 4 legs and all 4 aprons had been converted to static **`BaseFeature`** solids by `Trim`, so they had neither editable dimensions nor links nor `Pick face...` tie buttons left.
- To make this table 40" long, a user would have to undo back past `Trim` and `Fillet`, lengthen the aprons and tabletop, reposition the right legs and apron, and re-run `Trim` and `Fillet`.

## Step 4: Export Drawing and Cut List

`File > Export > Drawing and cut list` could **not** write a PDF in this test window because `--drawing=<path to drawing.py>` is not passed by `drive.py`. It wrote `bodies.json`, `views.json`, and `part_views.json` to `scratch/drive/`.

- **Could you build the table from the exported files alone?** **No.** Without the PDF drawing, there are no dimensioned views, no joinery details (mortise depth, tenon offsets, shoulder setbacks), and no edge-rounding callout.
- **Is the part list in `bodies.json` accurate?** **Yes.** Every single count and outside dimension matches the design exactly (4 legs at 1.500" × 1.500" × 16.250", 2 long aprons at 0.750" × 3.000" × 32.250", 2 short aprons at 0.750" × 3.000" × 16.250", 1 top at 0.750" × 20.000" × 36.000"). Materials are empty (`""`).

## What would most shorten the build, worst first

1. Keep `Solid Tools > Trim` parametric so trimmed legs and aprons keep their links, editable lengths, and face ties instead of flattening to static `BaseFeature` solids. — bug
2. Fix Y-oriented boards rejecting `Rect` and `Push/Pull` on the opposite end face after adding a joined pad (`no face of 'Board 18' faces [0.0, 1.0, 0.0]`). — bug
3. Allow resizing a board's length when a later `Fillet` is still completely valid (top `36"` → `40"` with `1/4"` fillet), and format the error in the active units instead of `6.35 mm`. — bug
4. Fix `Move` + left-arrow lock so it locks the green (+Y) axis instead of moving along the red (−X) axis. — bug
5. Pass `--drawing=<path to drawing.py>` in `drive.py` (or default it inside `main.gd`) so `File > Export > Drawing and cut list` produces the PDF in test windows too. — missing
6. Add Zoom to Fit and standard views (Top / Front / Iso) to the View menu and shortcuts. — missing
7. Show the full board bounding box in Properties' `Dimensions` header instead of only the last addition's box, and make `Rectangle Length` editable when viewing Step 1 of Board history. — confusing
8. Make `Rectangle`'s tooltip honor `View > New board on faces (B)` instead of still warning `changes 4 linked boards`. — confusing
9. Explain in the `Trim` popup when clicking a leg/apron in a linked set brings all linked instances into the selection. — confusing

What worked first time and should stay: fractional inch typing everywhere (`1 1/2`, `16 1/4`, `32 3/4`, `5/8`), `Move` + `Option` linked copying with inference lines, the `Trim` drag-between-lists UI cutting all 8 mortises in one shot, `Solid Tools > Union` joining the workaround tenon cleanly, and `bodies.json` reporting exact dimensions for every single part.

## Honest feedback: what made this slow

- **Napkin:**
  - `Solid Tools > Trim` flattened all 4 legs and all 4 aprons into static `BaseFeature` solids, silently breaking their links, editable dimensions, and `Pick face...` ties.
  - Y-oriented side aprons rejected `Rect` / `Push/Pull` on the opposite end face after adding one joined tenon (`no face of 'Board 18' faces [0.0, 1.0, 0.0] ...`), costing two full attempts and a separate-piece + `Union` workaround.
  - `Fillet` blocked a completely valid tabletop length edit (`36"` → `40"`) with metric `6.35 mm` instead of inches.
  - `Move` + left-arrow lock moved along −X instead of +Y; `Rectangle` on a side face oriented `width, height` as `(Z, Y)` and still warned `changes 4 linked boards` with `New board on faces (B)` ON; Properties' `Dimensions` header showed only the last addition's box.
  - `File > Export > Drawing and cut list` had no `--drawing=` script in the driver window, so no PDF was produced.
  - No Zoom to Fit or standard views (Top/Front/Iso).
- **Driver:**
  - Aiming narrow end faces (`3/4"` wide) and tiny Properties fields (`Y on face`, `Z on face`) from screenshots led to several mis-clicks and wrong-row edits.
  - Orbiting with `right-drag` had no view-reset command, so getting twisted near top view forced restarting `drive.py` twice just to recover a clean camera angle.
  - Every `do` command is a full round-trip + image read, which adds up fast when doing fine positioning or multi-step orbiting.
- **Brief / me:**
  - I spent too many turns trying to orbit around the apron ends instead of planning the view angles up front, and I initially tried placing tenons with guides on tiny end faces when drawing them inside the face and centering via Properties was much faster and exact.
- **Tried more than twice:**
  - Orbiting to expose the far end face of both the front and side aprons (4–5 drags each time).
  - Drawing the second tenon on the side apron (`Board 15` and `Board 18`) before switching to the freestanding + `Union` workaround.
  - Selecting the narrow front apron and legs for `Trim` before realizing the old `Trim` popup stayed open.
- **What I'd do differently:**
  - Never rely on guides on tiny `3/4"` end faces — draw tenons anywhere inside the face and center them in Properties immediately.
  - Restart/reset view only once if lost, and batch camera drags cautiously.
- **One change that would have helped most:**
  - Standard views + Zoom to Fit (so you can snap straight to Front / Right / Back / Top / Iso instead of fighting orbit drags) — and on the Napkin modeling side, keeping `Trim` parametric so cut mortises don't destroy links and dimensions.
