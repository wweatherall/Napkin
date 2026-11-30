# Code probe: duplication in the app (T197, H247, 2026-11-30)

**Answer:** there is little real redundancy. The twelve things worth sharing below would remove about 170 lines
of some 13,850 lines of code, a little over 1%. The biggest by far is that Circle and Polygon are one tool
written twice. One pair of copies has already drifted apart (item 1).

`python3 tools/find_duplicates.py` finds 72 runs of 6 or more near-identical lines, covering 838 code lines
(6.1%), in 0.3 s. That figure overstates the problem: names, strings and numbers are collapsed, so declaration
tables and rows of forwarding properties match each other. `--by same` puts the plain copies first.

Line counts below are estimates by eye of what would go, not measured by making the change. No app code was
changed.

## Worth sharing, most lines first

1. **Circle and Polygon tools (~55 lines).** `viewport/tools/circle_tool.gd:17-105`, `polygon_tool.gd:36-145`.
   Both do centre-then-radius: hover marker, click, release, drag the radius on the plane, build `plane`, append.
   The same thing: Polygon's guide says it is Circle's gesture (I64). Share: a base `viewport/tools/radial.gd`
   (the registry skips a script with no `TOOL`) that both extend; Polygon keeps sides, `x` and its typed `8s`,
   and each supplies its preview and extra op fields.
   **They have drifted:** after the fallback to `on_grid`, Polygon removes the off-plane part of `v` again and
   Circle does not. `on_grid` rounds in world axes, so on a sloped face Circle's radius could include a little
   height. Read from the code, not reproduced; worth a small fix whether or not they are shared.
2. **Region face from a cycle (~20 lines).** `viewport/regions.gd:265-286` (`find`) and `311-333`
   (`all_faces`). Both pick the holes nested directly in a cycle, bridge, triangulate, reject on an area
   mismatch and map back to world points. Same rule, same tolerance. Share: a static `_face(cycle, cycles, world)`
   returning the face or `{}`.
3. **The Properties panel's fit controls (~19 lines).** `viewport/property_panel.gd:279-297` and `361-379`:
   the mode picker, "Apply fit" button, the `fit` op it sends and the result label, for non-rectangular and
   rectangular stock. Same thing (one reads `board.get("result", "")`, the other `board.result`). Share:
   `_add_fit_controls(board)` in the same file.
4. **A stock face's plane (~17 lines).** `_target_face_plane` and `_vec` in `viewport/property_panel.gd:393-409`
   and `viewport/tools/push_tool.gd:299-316`. Identical rules for turning `bodies.json`'s board and a face number
   into a point and normal. The clearest case: a change to face numbering has to be made twice. Share: a static
   `Geo.stock_face_plane(board, face)` in `viewport/tool_geometry.gd`.
5. **Rectangle's and Arc's variant key (~12 lines).** `rect_tool.gd:44-61`, `arc_tool.gd:44-61`: the same
   "R / A toggles the variant unless typing" handler. Share: a helper in `tools/tool.gd` that answers whether
   this key press toggles; each tool flips its own flag.
6. **Adopting a file's units (~11 lines).** `viewport/measure_box.gd:161-173` and `176-188` (`on_opened`,
   `on_reloaded`). Same thing. Share: `_adopt_units(resp)`; each caller keeps its own opening lines.
7. **World placement of a profile (~10 lines).** `worker/model.py` `rect_world` (380-387), `circle.py`
   `circle_world`, `polygon.py` `polygon_world` each walk the parent groups multiplying placements. Same thing.
   Share: `world_placement(obj)` in `worker/common.py`.
8. **Finding a board's cutters (~9 lines).** `worker/push.py:112-125` and `135-148`: loop over the `Part::Cut`s,
   unwrap arrays, skip anything without a usable extrusion. The filters after that differ (through-cuts and
   expressions in one, `SSTiedTo` in the other) and must stay in the callers. Share: only the walk, as a
   generator `_cutters(container)` yielding `(tool, source)`.
9. **Pulling a clicked point onto the face (~6 lines).** `line_tool.gd:35-38`, `arc_tool.gd:117-122` (whose
   comment says "Reuse Line's plane correction"). Same Float32 correction. Share: `Geo.onto_triangles(point,
   normal, triangles, tolerance)`.
10. **Walking down to the underlying feature (~6 lines).** `worker/plane_fit.py:157-171`, `174-190`, `615-630`.
    The `Base` / `MultiFuse.Shapes[0]` step is the same in all three; what each does at a mirror differs on
    purpose (one stops, one follows its `Tip`, one recurses). Share: only `_down(obj)`, the next feature or None.
11. **Circle and Polygon in the worker (~6 lines).** `op_circle` and `op_polygon`: the duplicate-id check and
    radius check. Same rules; `op_rect` has the id check too. Share: `self.new_profile_id(op)` beside
    `plane_from`. The sketches themselves are different and stay apart.
12. **Finding the worker's files (~4 lines).** `viewport/worker_process.gd:171-176` repeats `_worker_files()`
    (60-65) line for line. Share: call it.

## Leave alone

- **`CONTRACT` tables** (`worker/model.py`, `move.py`, `paint.py`, `push.py` and others): the biggest block in
  the script's list. Each is one op's declared fields, read one at a time; a builder would save lines and make
  each contract harder to read.
- **`main.gd`'s forwarding properties and functions** (0% the same with names kept): only the shape repeats.
  Whether the forwarding should exist at all is a design question (H248's kind), not duplication.
- **Move and Push/Pull.** The script finds no run the two share. By eye: press-and-drag and the commit
  threshold are already shared in `tool.gd`; axis locks and array counts are Move's alone; typed values mean
  different things (Move: a length along the drag or a count; Push: a signed depth). Push's drag and
  `inference.axis_dest` both find the nearest point on a line to the cursor ray, but follow different rules
  (any normal and whole mm, against a world axis and the grid).
- **Predictions against the worker** (`plane_basis`, `plane_from`, typed lengths, circle and polygon geometry,
  the 3–64 sides range, `worker_identity`): two languages on purpose, checked against each other (P21).
- **`worker/serve.py` and `session.py`:** the script finds no shared run, and on a skim `serve.py` wraps what
  `Session` returns rather than computing it again.
- **`worker/update_old_files.py`** (its hashing like `session.py`'s, and its two atomic writes): a one-time
  updater. Its XML strip also removes the old key, and it is better deleted one day than joined to saving.
- **Line and Arc handlers** (`op_line`, `op_arc`): the on-face projection is a few lines each and their checks
  differ.
- **`history.gd:124-145`'s reply dispatch:** repeated `if` blocks, each one line of its own. A `match` would
  read better but is a tidy-up, not a shared function.
