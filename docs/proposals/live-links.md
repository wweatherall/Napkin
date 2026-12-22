# Live links get their own module

2026-12-17, Claude. William agreed (Napkin channel, 13:24Z) that "make this follow that, live" deserves its own logic
in the worker, because there will be several kinds of link and the rules may get complex. This note maps every live
link the worker writes today, says what `worker/links.py` owns after the first move, and lists what is left for later
jobs. Behaviour did not change in the first move.

## What a live link is

One object's placement or length follows another object, so editing the second moves the first. In FreeCAD that is
a native expression (`setExpression`); where FreeCAD can't follow (a face on a pocketed board), Napkin sets the value
after each edit. Before this move the worker wrote 62 expressions (38 set, 24 cleared) in nine files, and the same
idea was written separately in several of them.

## Map of the links (before the first move)

| Kind | What follows what | Where it was written | Breaks how |
|---|---|---|---|
| **frame** | A placement follows a frame and keeps its offset in it: `frame.Placement * SSLocalPlacement` | `push._bind_outside_placement` (used by push, rows, solid_tools); re-pointed inline in `rows.rebind_outside_row`; two hand-written scans for followers in rows | Not broken: the frame is re-pointed when a row changes kind |
| frame (variants) | `SSFrame * tool.Placement`, `SSOffset * source.Placement`, `href(...)` chains | `solid_tools._solid_pd`, `solid_tools._solid_placed_link`, `mirror.bind_placed_mirror_link` | Removed with the feature |
| **row slot** | A copy's position follows its slot in a native row (gap × index + nudge) | `rows._bind_external_to_draft_row` (used by rows, move, mirror, push, solid_tools); `rows._bind_station_to_spacing` for Draft Point stations | Detach keeps the position (`move._detach_row_expressions`) |
| row slot (legacy rows) | Same, for `App::Placement` rows | `rows.array_follow`, `rows.new_array` | Same |
| assembly pose | A member's position follows its assembly's pose, keeping `SSAssemblyOffset` | `assembly.follow_assembly`, `place_assembly`, `bind_assembly_member` | `assembly.clear_motion` keeps the position |
| row values | A row's own numbers follow each other: `Step = Span / Count`, `IntervalX = Span / (NumberX − 1)`; one row's Count/Step/Span follow a master row | rows (5 places), move, assembly (the IntervalX formula is copied five times) | Cleared and set to the current value |
| **through** | A cutter's two lengths follow the picked board's stock extent, so it stays through (I24) | `push._outside_limits`, `push._outside_through`, inline in `push._push_partdesign` for a Pocket after a pattern; re-pointed by `rows.rebind_outside_through` | Not broken: re-pointed |
| **floor** | A cutter's length follows an earlier cutter's floor (T59, I26b) | `push.tie_pd_pocket_to_floor`; `floor.LengthFwd + offset` written three times (push ×2, rows) | Pushing the tied end detaches it, keeping the length |
| **face** | A pull's or cut's end follows another board's face (T334, I40, H600) | `push._tie_to_face`, `push.tie_plane`, `push._refresh_pd_cut_stops`; break written twice | Becomes a plain number; the window plays the crumble |
| fit | A fitted board's end follows a face (plane fits, I95-era fits) | `plane_fit._fit_length`, `_update_native_fit` datum offsets, `freeze_native_fit`, `_restore` | `freeze_native_fit` keeps the last stop |
| user value | An expression typed in Properties | `object_properties.apply` | Typing a plain value clears it |
| **tape** | A Properties length follows a tape reading between two points, each its board's placement plus offsets from its sizes (William, 2026-12-17) | `links.tape_link`, `refresh_tape_links`; written by `object_properties.apply` | Becomes a plain number; the window plays the crumble |
| attachment | A pulled piece is attached to the face it came off (A61, H506) | FreeCAD `AttachmentSupport`, not an expression | FreeCAD's own |

Kinds in **bold** moved in the first move.

## What `worker/links.py` owns now

`LinkActions`, auto-discovered like the other mixins, so callers write `self.follow_frame(...)`. One public method
per job:

- frame: `follow_frame(obj, frame, world_pose)`, `refollow_frame(obj, frame)`, `frame_followers(frame)`
- row slot: `follow_row_slot(obj, arr, index, station_name, extra_offset, nudge)`, `follow_spacing(vertex, spacing,
  index, nudge)`
- through: `through_limits`, `follow_through` (Part extrusion), `follow_through_pocket` (PartDesign Pocket after a
  pattern), `repoint_through`
- floor: `follow_floor` (Part extrusion), `follow_pocket_floor` (PartDesign Pocket)
- face: `tie_to_face`, `tie_plane`, `refresh_face_ties`
- the break rule: `break_length_link(feat, value)`

The bodies are the old ones, moved as they were, so the expressions in a saved file are the same strings. The two
copies of the face-tie break and the three copies of the floor expression are now one each.

Not moved, on purpose: `_outside_input`, `_stack_outside_tool`, `_stack_outside_piece`, `_tag_outside_scope` and
`_outside_frame` stay in push.py. They build A52's outside feature stack (a Part Cut or Fuse over the row), which is
not a link; rows and solid_tools borrowing them is a separate coupling, worth a public "outside stack" API of its own,
like the public "make a row" for Move and Rotate.

## One break rule

William's rule for face links (2026-12-17): a link that can't be kept becomes a plain number at its last value, and
the window plays the existing breaking-link animation. Today every break site already does the first half by hand
(clear the expression, set the value); `break_length_link` is that rule for lengths. The animation comes from the
session: it lists live ties before and after each sync (`Session._collect_ties`, from `plane_fit.live_ties` and
`pocket_ties`) and reports the ones that disappeared, so the window crumbles them (H343). A link kind only gets the
animation if it appears in that list.

## Tape links

Click a length cell in Properties, pick the tape (T), measure: the first reading goes into that cell as a live value
(`property_edit` with `tape`). The worker keeps one `App::VarSet` per link (`SSRole` = tape-link) holding the two
ends, the reading and the share; the cell's expression is `TapeLinkN.Distance * TapeLinkN.Share`, so ÷2 and the other
T345 shares work on it, and only ÷0 is refused. Each end is stored per axis of its board's box: a share of the size
(0, ½ or 1, within 0.01 mm) or else millimetres from the near side. A point on nothing is a world point. A reading
from an edge (parallel), an axis lock or a face normal is measured along that direction, as the tape shows it now.
A board's box is its own shape now, along its first solid's axes: a pull, a resize or a fit that grows it is
followed, and a row made from it is read board by board, never as the row's box. An op that rebuilds a board on
other axes (a Solid Tools trim of a turned or wall-drawn board) breaks its links, because the stored shares would
name other points. After every op the readings are recomputed; when an end's board, or the board a reading's direction
turns with, is deleted the cell keeps its last value and the window crumbles the tie. Typing a value while armed enters a plain number.

A tool that changes a tape-linked value itself (a pull, a move, grouping a board whose position is linked) keeps the
tool's number and breaks the link, as typing does; a tool that only moves the boards the tape reads keeps it. The
worker takes the expressions off around every op that reaches the linked object (the board, its linked copies, its
group) and settles them after. A value stays a length: an expression in a length cell must work out to a length
(both answers of a condition are checked), so an area, a volume or a length over a length is refused, and a share is
a plain number. Only the cell the tape filled reads its link; another cell's formula can't name it.

## How a linked field should look (William's reference, 2026-12-17)

![Apple Numbers editing a formula](T345-numbers-reference.jpg)

William's picture of Apple Numbers, the model for every linked text box (T345): "this is what I want the text boxes
to pull inspiration from".
- Each reference in the formula is a coloured token (`B2`, `B3`), and the cell it points at is outlined in the same
  colour, with handles, while you edit. In Napkin, a token names a board's face or a tape link, and that face (or the
  tape's two ends) lights up in the token's colour in the model.
- Plain maths sits between the tokens as ordinary text (`− … ÷2`).
- The edit bar has cancel (✗) and accept (✓) at its ends; Esc and Return do the same.
- Today (PRs #10, #12): a linked Length shows `=` [Board top face] `÷ 2` and a tape chip, without the matching
  colour in the model. That's the gap to close.

## Next jobs, in the order I'd do them

1. **One list of live links.** Move `pocket_ties` and `plane_fit.live_ties` behind one `live_links()` in links.py,
   so a new kind that reports itself there gets the break animation for free. Needed before T345.
2. **Linked Move** (William, 04:47: "this should work for move as well"): done (H743) with H699's board ties
   (`plane_fit.py`, `SSTies`), which already are the placement version of the face tie: the board's end, the target and
   its face in the target's frame, and Napkin setting the value after each edit. A Move's single contact is `follow`,
   so the board rides the face and keeps its size.
3. **T345 linked values**: a typed value that refers to a face or another value (÷2 of the distance to a face). The
   Properties cell would read and write through links.py, not `object_properties.apply` directly. A pull's ÷2 already
   sits on the face tie's `SSTie*` properties (`SSTieFactor`); a board tie's ÷2 (halfway to a face) would be the same
   `factor` on its `SSTies` entry, applied where `_refresh_one` reads the target's plane, so a typed share means one
   thing for a pull and a Move.
4. **Assembly pose and legacy row slots**: move `follow_assembly`, `clear_motion`, `array_follow` and
   `_detach_row_expressions` in, and use one freeze for positions next to `break_length_link`.
5. **Fits**: `plane_fit`'s fit links are the largest remaining set (8 sites). Fold them in once face ties and fits
   share `tie_plane`.
6. Row values (`Span / Count` and the like, copied in rows, move and assembly) are a row's own arithmetic. They should get one helper
   in rows.py, not a link kind.

## Tests

The worker suite on FreeCAD 1.1.3 gives the same results on main and on this branch; the PR lists them. The viewport
was not involved: no wire format, op, file property or expression string changed.
