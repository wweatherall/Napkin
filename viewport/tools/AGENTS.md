# viewport/tools/: the tools

One object per tool (T4). Each owns its state; `main.gd` hands it the cursor, clicks, keys and typed values.

## Adding a tool: one new file
`tools/<name>_tool.gd`, extending `res://tools/tool.gd`, with a `TOOL` constant:
`const TOOL := {"id": "circle", "label": "Circle", "key": KEY_C, "order": 60}`
(`key`: `KEY_NONE` for none; `tip`: only when the tooltip says more than the label; `order`: its place left to right; `"show_links": true` to
tint a linked board's copies while over it). `tool_registry.gd` finds it (from source and in the built app) and
main.gd makes the tool, its toolbar segment, its Tools menu item (`label (key)`) and its key; nothing shared
lists tools. A repeated id or key is reported (`push_error`, and `test_tools.gd`). Then extend the expected lists
in `test_tools.gd` and `tests/quick/registry.gd` (they pin what William sees), and add its quick-test section.
Its toolbar icon is `viewport/icons/<id>.svg` (and `<id>_dark.svg` for the dark bar): a new tool needs only that SVG
(H323; a tool with none shows its text label). `viewport/icons/build_icons.py` writes the set and
`python3 tools/check_icon_contrast.py` checks every outline against the toolbar's backgrounds (3:1).
A key the tool handles only while active stays in its `key(e)`; any other shortcut is a command's `key` in
`../commands.gd`. A hint that names the tool's own key asks `LeftHand.key_of(TOOL)` (T589): never type the letter, it changes with the left-hand keys.
Variants (T290, H354): a tool whose modes you pick before using it declares `const VARIANTS := [{"id", "label", "keys", "icon"}, ...]`
beside `TOOL` (first = default; `{key}` in `keys` stands for the tool's key) and answers `variant()` and `set_variant(id)`. `tool_registry.gd` adds them to the TOOL dictionary
(`t["variants"]`); `ui.gd` puts a down arrow after the tool's button (menu, current one ticked), `menus.gd` a "<Tool> Variants" Tools
submenu (tags `variant:<tool>:<id>`; they ask `refuses_variant(id)` first, so what's held stays held when it can't work that way, H886), and the button wears the current variant's `icon` (`ui.sync_variant_faces`, run with the toolbar hint). Keys
that toggle a mode call `set_variant` so the icon follows. Gesture keys (axis lock, Tab, the fit end) are not variants. Rectangle, Arc, Fillet and
Push/Pull keep the last pick between tools; Move's Copy and Mirror last only while Move is active, as before. Variant icons are made by
`icons/build_icons.py` like the rest.
The viewport guide (`../AGENTS.md`) covers drafts, waves and the rules for drawing.
The solid operations (Union, Subtract, Intersect, Trim) are not tools (no gesture) but have the same arrow, built by `ui._make_solid_group` from the commands listed under "Solid Tools" (H355).

## The interface (`tool.gd`, the base every tool extends)
- `setup_context(ctx)` gives every tool `ctx` (`../tool_context.gd`, T88; the spec is
  `docs/specs/T88-tool-interface.md`): `ctx.pick` (inference: hit, snap, on_grid, point, axis, axis_dest,
  plane_dest, ray, project, cursor, grid), `ctx.model` (boards' triangles, feature edges, faces' triangles and edges, names, profiles, saved lines, drawn regions, stock frames, cuts),
  `ctx.selection` (ids, context, unit_of, set_ids, enter, ...), `ctx.document` (next_id, op, append, remove),
  `ctx.view` (preview, marker, guides, mirror_preview, selection box, face highlight, see-through lines, present_draft: a committed draft's pieces and its wave), `ctx.ui` (typed text and clearing it,
  measurements, tooltip, rejection note, New board, the pick list at the top of the view) and `ctx.paint` (`current_name`, `apply`; owned by `../appearance.gd`). Answers are copies; no adapter gives out
  Main, a node, a material or a cache map. Pure geometry is `Geo` (`../tool_geometry.gd`), preloaded in tool.gd.
- Every tool gets only the context (A40, T88 step 6): no `m`, no `infer`, no Main preload; use only `ctx` and
  pure geometry helpers. Push/Pull (H079) is the worked example of a tool that commits drafts, Move (H083) of one with mirror
  previews and guides. Snap only through inference (`ctx.pick`): one snapping engine for every tool (I03b).
- `mouse_moved`, `click`, `double_click`, `release` (a press-and-drag ends here), `key(e)` (keys the tool handles
  itself; return true when handled), `typed(txt)` (a value from the measurements box, after Return), `reset()`
  (switching tools, Esc). Status: `hint()`, `tip()` (by the cursor), `vcb_label()`, `vcb_value()`. Shared arrow-key
  axis locks (`axis_lock_key`, `axis_lock_label`, `axis_lock_axes`, `axis_lock_plane_normal`, `axis_lock_guides`,
  `AXIS_LOCK_HINT`), for an action under way, live in `tool.gd` and are used by Move, Push/Pull (To a point), Guide, Line and the 2-Point Arc's chord (G05, T314, H617, H630);
  `lock_dir(state, normal)` is the locked axis' direction in a drawing's plane.
- The last action, retyped after finishing (T525, I14, I65), as SketchUp: one record, `last_action` = {id, before},
  the action just made and what the tool held before making it. A tool calls `remember_last(id, before)` when its
  action finishes and `forget_last()` in `reset()` and when the next gesture starts; `retypable()` says the action is
  still the latest. `typed()` with no gesture calls `amend_last(txt)`, which redoes it in its history step, so one Undo
  takes it back: by default the tool says in `retype_op(txt, op)` how a value changes the op (return its new prediction,
  or `{}`; a size goes through `size_ok` first, which says why a 0 can't be), as Rectangle, Circle, Polygon and a dragged Line segment do (not a chain's or a closed outline's). Move,
  Rotate and Push/Pull override `amend_last` and redo through their own commit from `before` (a fitted end changes kind,
  so a pull redone from a fit gets a new ID); Guide removes its guides and places them again. A click in another tool
  forgets the last action too (main.gd `tool_click`), as does switching models.
- The box round boards and its handles (`box_of`, `point_of`, `handles`, `handle_at`) are tool.gd's: Scale's box, and the corners Move
  takes hold of (H878).
- `busy()`: in the middle of an operation, so typed characters go to the measurements box; `accepts(ch)`: which
  characters it takes (digits and arithmetic; letters, spaces and quotes once something is typed, for units).
- `takes()` (H820): what typed text means right now, as a list of forms (degrees, sides, count, share, length with
  pair / `r` / angle / vector; tool.gd lists them). `measure_box.gd` `read` takes the first form that fits; no list of
  tool names anywhere says which tool takes what. Asked afresh each time: Polygon's plain number is sides before a
  gesture and a radius during one.
- `drawing_plane()` (T621): from a shape's first click until it is done, its plane, {points: the shape so far, start first;
  normal; on; round}; grid.gd puts the faint grid there, with no other word from the tool. A new drawing tool answers it.
  `ctx.view.guides` with a plane axis (an arrow's plane lock) is that same grid, tinted.
- For the left-hand keys (T569): `holding()`, an action is under way from its first click (not a lock or tilt chosen
  before it, nor a finished action you can still retype), so WASD locks axes instead of flying; `keys_now()`, what the
  arrows, Tab, Option and the tool's own key do at this moment, which the key overlay draws; `can_count()`, typing x
  now starts a count (Move, Guide).
- A level of its own (H864): a tool that opens something inside a board answers `level()`, and while it does the breadcrumb
  shows it and Esc, Delete and Undo go to its `escape`, `delete_picked` and `take_back` first. `document_changed` says the
  history moved under it; `left` that another tool was picked. `"hidden": true` in `TOOL` keeps it off the toolbar and menus.
- While typing, Shift stays with the text (for `"` and `'`); other tool keys (arrow-key locks) still reach `key()`.
- Press and drag, or click and click (I43): a tool that starts on a press calls `press_started(screen)`, then
  `press_moved(screen)` on every move, and in `release` asks `press_released()`: `drag` true = end the action
  now, false = it was a click and the next click ends it. The thresholds are tool.gd's (tunables DRAG_PT, HOLD_MS).
- Distance policies (T33) are separate values in `tool.gd`: `ACCIDENTAL_DRAG_MM` (0.5 mm) filters
  unsnapped pointer commits; typed values and geometry point/face snaps bypass it. `GEOMETRY_TOLERANCE_MM`
  comes from the worker's `hello` reply. `DISTANCE_DISPLAY_FORMAT` / `DIMENSIONS_DISPLAY_FORMAT`
  preserve whole-mm text only: typed/snapped dimensions are sent without display or three-decimal rounding.
  `snap_to_face_plane(source, normal, point)` (using `point_in_tri`, shared by Push/Pull, Line, and Arc) projects a
  float32 raycast hit onto the nearest aligned face plane within 0.5 mm.
- `typed()` gets lengths already worked out, in mm (`"150.000000000000"`, Rectangle `"w,h"`): main.gd evaluates
  what was typed (units.gd, or FreeCAD for what it declines). Move also gets its count syntax raw (`3x`, `/3`).

## Making an action
1. Build the op with its `type` and geometry references (`{body, normal, point}`, A03). Allocate any new board
   or assembly IDs with `ctx.document.next_id("b")` or `next_id("a")`. The document allocates the op ID.
2. Rectangle, Circle and Polygon pass `{"profile": profile}` to `ctx.document.append`. Line, Curve and Arc pass
   their stroke geometry, with a profile fill for a closed Line chain. Guide passes its point and direction.
   Push/Pull, Move, Rotate, Hole and the Fillet variants pass `{"pieces": pieces, "wave": wave}`; Rotate adds a
   `drawing_transform` for selected drawings. The presenter draws these predictions at once, and the document keeps
   them with the action for redo and Model history restore. Reopen and outside-save reload reconstruct drawings and
   guides from the journal. Other tools can draw by passing the op returned by `ctx.document.append(op)` to
   `ctx.view.present_draft(op, pieces, wave)`. Clear the tool's state and overlays; don't sync. Every op appended
   while handling one input goes to FreeCAD in one sync once the handler returns (T383). FreeCAD confirms it later.
3. The worker needs a matching `op_<type>` (worker/AGENTS.md); the window needs the op's ID prefix in
   `../document.gd` `OP_PREFIXES`, and a tool taking typed values says which in `takes()`. Add a quick-test step in `tests/quick/<section>.gd` (a new section file is picked up by itself; list it in `tests/quick_runner.gd` QUICK_LANES only to pin its lane).
Tools talk to the worker only through `ctx.document` (`append`, `remove`).

## Tests of the interface
`../test_tool_context.gd` (headless, `Godot --headless --path viewport --script res://test_tool_context.gd`):
each capability's public members against an allowlist (the spec's surface, `view.mirror_preview` included), answers are snapshots, id sequences, append
sending one deferred sync, remove's signals, ray/project against the camera's own answers on a tilted view, the moved
geometry and Main's wrappers agreeing, and no main.gd reference in the context, geometry or inference code.
`../test_tools.gd` checks the registry and makes every tool with a ToolContext.

## The tools
- `select_tool.gd` (Space; context-only, H071): click selects boards or drawings (from outside, an assembly or array row whole), Shift-click adds or
  removes, empty space clears; inside a drawing a click takes one line or side (`_side_at`, H884); drag right selects enclosed units, left selects crossing units, Shift adds
  (a loose linked copy by itself, `whole_of`).
  Double-click enters an edit level or isolates the clicked linked instance (I69). Inside a board (I93), a click
  picks an edge within the edge snap radius or the face under the cursor. A second quick click on a face opens the drawing that
  made it (H864; `../open_drawing.gd`), as a double-click on a spun board's dotted centre line does from outside. Quick repeats on an edge pick
  its two faces, then the whole board; with the preference "Double-click a face" on the old way a face grows too. Cmd-click toggles a pick. Esc cancels a box or clears geometry before
  leaving, and a plain click on empty space outside the entered level's screen rectangle clears and leaves: every level it falls outside of at once (T433, `levels_outside`; `leave_outside` does the same for another tool's unused click). Delete acts on the reusable board and drawing selection (T34).
- `paint_tool.gd` (no key yet, Q14; context-only, H065): paints the Wood menu's wood; a linked board paints its family. T turns grain.
- The drawing plane (`drawing.gd`, `../draw_plane.gd`; H877, I166): one plane, shared by every tool that extends
  `drawing.gd` (Rectangle, Circle, Polygon, Line with Curve, Arc). Before the first click, Right / Left / Up lock it
  square to red / green / blue (the axis plane tint at the pointer, "green plane (locked)" in the tip) and Down sticks
  it to the face under the pointer (the face in the hover tint); the same key unlocks. Tab starts "Tilt plane" (routed
  in `before_gui`, `keys.gd`): pick a board edge, drawn line/profile edge, or ground axis as the hinge, drag or type
  degrees (`30`, `30deg`; 15° snap, Shift frees), click or Return sets the amber plane, and the shape starts in it
  (`{origin, normal, xdir}`, `on` empty); Tab again drops the tilt. Until it is set or dropped the measurements box is the
  angle's: a number never reaches the shape (H890; `shape_keep_typed` takes what was typed before Tab). Tilting drops the lock and the reverse. The plane
  stays through finished shapes and a change of drawing tool; Esc with something unfinished ends that and keeps it, Esc
  with nothing unfinished lets it go (only the next Esc goes up a level, I160); a tool that doesn't draw (`chosen`) and
  opening another model let it go. A shape on an axis-locked plane that lies on a board's face is on that board, as if
  drawn there (`board_for` / `stand_on`, said in the tip), so its pull joins (H788). A shape under way can turn off
  its plane (H884, `drawing.gd` `turn_to_lock` / `turn_shape`, `draw_plane.gd` `through` / `turned`): Line and Arc when an
  arrow's axis points straight out of it, Arc also to hold both its ends (the tip: "plane turned to hold ..."). Circle,
  Polygon and Rectangle, after the first click: an arrow stands the shape square to its axis through that point, the same
  arrow or Down puts it back (`turn_by_arrow`, T643; "plane turned square to ..."; a rotated rectangle only until its
  first edge is set). The turn ends with that shape (a Line chain: the whole chain); the plane locked before comes back
  as it was. A plane stuck to
  a face that moves or goes lets go and says so. Two typed sizes are read by `typed_pair`, on the plane's `pair_axes`.
  Inside an entered level Up is the
  lock, not leaving (keys.gd asks the tool first). A new drawing tool extends `drawing.gd`, answers the shape's half
  (`started`, `reset_shape`, `shape_*`; the list is at the top of the file), picks its first point with `start_pick`,
  and gets a row in `tests/quick/drawing_planes.gd`.
- `rect_tool.gd` (R): click a face or the ground, then click or type `width, height` (or press-and-drag, I43). Its
  second corner ignores snaps that would leave a side at zero (I44). A first click a few pixels off the face you were just on
  starts on that face at its edge (`_keep_face`).
- `push_tool.gd` (P, A52/A61, H373): an outward face-profile pull makes a separate board attached to its support face. Option flips Join and Separate; the way a pull off a face is made becomes the next pull's start (I123). A hole's floor (`_hole_depth`: walls all round it) joins up to the
  hole's face, putting the wood back; past it the choice holds, and a separate piece stands on the floor (H863). B makes a free
  board. Outside a row or component the op carries `outside: true` and the preview shows one place. After entering,
  the preview and the definition edit reach the linked copies. Variant Connect (T295): click two or more drawings or
  faces for an amber loft draft, Tab toggles Smooth/Ruled, Return or double-click commits a `loft` op.
  Its mode is one value, `how` (a `VARIANTS` id, static: Join / Separate is also how the next pull starts, and Revolve reads
  it). Separate and Join are this file's pull; Connect, Sweep and To a point are each a `push_way.gd` (`push_connect.gd`,
  `push_sweep.gd`, `push_to_point.gd`; no `TOOL`, so not tools) with its own `state`, empty until the first click. `_way()`
  hands each event to the one picked: a new event for the tool is handed on there too, and a new way is a file in `WAYS`
  and a `VARIANTS` entry. From the pull a way takes only `hover_face` / `hover`, `depths_behind` and `reset`.
- `line_tool.gd` (L, T82): context-only click-click chains and single press-drag-release segments; typed lengths follow the cursor, or the locked axis (arrows: axis, plane, free; a chain keeps its plane, H630), and `along,up` works as Rectangle's pair. An axis that points out of the plane turns it, if one plane holds the chain so far and the axis; else nothing shows or draws (`refused`, H884). Within 3° of an axis the tip says how far off (`off_axis`). Esc ends a chain, clicking its start closes a polygon profile. Each segment is a saved `line` op, with world-mm endpoint and plane; explicit snap flags distinguish edge snaps from free endpoints; the closing op also holds the ordered outline. The closing prediction carries the filled outline; polygon profiles share `target.rect` Push/Pull. `regions.gd` finds the cell under Push/Pull from the source face and coplanar saved lines, including holes; the op carries `target.region` with its outline and holes. Unsplit profiles retain their exact native path. Curved boundary cells are refined against native arcs by FreeCAD.
- Curve (H363, `line_tool.gd` variant, L again or the toolbar arrow): click control points on the plane (Line's snapping), amber dashed control polygon and the cubic B-spline drawn live (`profiles.gd bspline_points`, P21-checked against FreeCAD by `tests/curve_cases.json`); Return (`enter_pressed`, called by measure_box with nothing typed) or a double-click finishes (a last point on the start closes it); Esc finishes too and goes to Select (`esc_finishes`, I160's exception). Two points make a `line` op, three a curve of one bend; with one, Return says so and Esc drops it. From the third point on the start is a snap of its own (H807: within `ctx.pick.snap_radius()` pixels at any zoom, ahead of the grid and any point near it; the no-snap key, `ctx.pick.snapping_off()`, lets a click through): a ring marks it for the whole gesture (larger while it holds the pointer), the tip says "Click to close" and the preview is the closed curve as made. A closed curve is `closed: true` with the poles clicked, one periodic B-spline, smooth all the way round (`profiles.gd periodic_bspline_points`); the preference `view.closed_curves` set to Corner makes the old clamped curve with its start repeated. One `curve` op (`poles`, plane origin = first pole), with a tessellated stroke prediction; worker/curve.py keeps one Sketcher B-spline. L on the active Line tool flips the variant, so a test starts from `m.set_tool("select")`.
- `arc_tool.gd` (A, T83, I60): it catches the ends of drawn lines on any plane (`ctx.pick.drawn_end`, H884) and turns its plane to go through both. A toggles 2-Point (start, end, then the bulge) and Centre (centre, start, then the
  sweep). Typed: chord, then bulge; a radius with `r`; Centre's sweep in degrees (`takes`: degrees). One `arc` op (start
  as the plane's point, `mid`, `end`, snap flags), with a tessellated stroke prediction, so it splits
  faces for Push/Pull; FreeCAD keeps an exact Block-constrained sketch arc (worker/arc.py).
  On a corner (I61, H086, I88, H300, H301): a 2-Point arc from one outline edge to the adjoining one, snaps its equal-setback
  end and tangent bulge within `ARC_TANGENT_PT` (live in `preferences.json`; magenta, "Tangent at corner");
  `50r` there places a 50 mm fillet, moving both ends along their edges. After a corner arc, hovering an edge with a
  corner offers the same radius (`Same as last arc (<radius>)`) within 28 px until the model switches. A tangent arc's
  points go into the op unrounded. While 2-Point mode is on a face with saved corner arcs, amber dashed lines
  (`ctx.view.dashed`) cross that face from each corner arc's tangent points, square to its edges, to the opposite outline.
- `circle_tool.gd` (C, T81): click a face or the ground for the centre, then click or type a radius (or
  press-and-drag, I43). Uses Rectangle's snapping and distance policies; the measurements box accepts the same
  length syntax. Makes a `circle` op with an exact radius. Loose profiles share the existing `rects` presentation,
  `r` IDs and `target.rect` Push/Pull path; FreeCAD stores an exact fully constrained sketch circle.
- `sphere_tool.gd` (no key yet; T605, H845, H848): Circle's gesture (I43, its snaps and distance policies): click where it
  goes, move out, click, or type the diameter (`30r` a radius; a 0 is refused saying why and the gesture goes on). With
  `view.sphere_on_surface` (on by default) it sits on the face or ground clicked and the op carries `normal`, so FreeCAD
  keeps it touching there when its diameter changes (Properties, or a size retyped after); off, the click is its centre.
  On another ball its top is caught first (`ctx.pick.seat_start`, H861); on any curved face it stands straight up from the
  click (hangs from an underside), and an arrow stands it along red, green or blue for one ball. The op's `support` ties it to
  that board (worker/sitting.py), and Properties shows how far it is Sunk.
  One `revolve` op (`kind: "sphere"`, worker/revolve.py); the draft is a UV sphere with no lines (FreeCAD's seam isn't
  drawn). Push/Pull refuses a curved face at the click (`_curved_face`).
- `polygon_tool.gd` (no key yet, Q33; T84, I64): Circle's gesture; a corner follows the cursor (op `x`). `8s` +
  Return sets 3-64 sides (default 6, kept while the window is open), before or during a gesture: the one tool with
  `accepts_idle(ch, typed)` (keys.gd). One `polygon` op; FreeCAD keeps a constrained regular-polygon sketch.
- `push_tool.gd` (P): click a face, rectangle, circle or polygon, move, click or type a distance (minus = cut; a bare number goes the way you pull, I02, H654), or press-and-drag
  (I43). Snaps to faces behind (I23, I45; to the back face = a through-cut, `"through": true`, I24); on a face it
  joins that board, B for a new board (I04b). A pointer cut of a rectangle, circle or region snapped to a face behind
  sends `to_face` (T59, H121): FreeCAD ties its depth to that pocket's floor; a typed depth stays a measured number (I40). Circle profiles use point/back-face depth snaps;
  rectangular-stock plane-fit end conditions remain limited to rectangular profiles.
  /2 (T345) pointing at another board's face, or typed right after a pull ended on one (H619: `accepts_idle` takes the
  `/`, `_amend_share` redoes the pull in its history step, as Move retypes a move), goes that share of the way, linked;
  a whole board's end at a share is a tied `push_pull`, not a fit. A fitted board's other faces tie the same way. An
  end on a curved face can't link: the tip says so, and /2 there says why.
- `revolve_tool.gd` (no key yet; T607, H847): a drawing spun round a centre line. A drawing is every stroke that touches (`../revolve_shape.gd`),
  picked by a click, or selected before; or draw the line first and it's guessed: the one the line starts in, else the first it crosses,
  else the nearest in its plane, and the guess stays while it's as good. The line: click a straight edge, guide, axis or round board to use its
  line whole, or two points (or drag, I43), snapped as Line's and to the drawing's middle; the arrows lock an axis; it counts right
  across the drawing. It splits the drawing into areas: one side closed is used, two are asked about (hover shows, click picks), none says
  "Enclose the area next to the dotted line to complete the revolve", rings the open ends and dashes the lines that would close it: Return
  takes them (`profile.close`), or draw your own, here or with another drawing tool (`_parked` carries on when you come back). All a side's areas
  spin; a click takes one in or out; areas that share no edge become boards of their own (`new_ids`). Return, a click, or a typed angle
  makes it; an angle typed right after changes it; minus turns the other way. ⌥ goes New, Join, Cut where the solid reaches a board (the
  one under the pointer; `into`, `cut`, `outside`); on a board's face it starts as Push/Pull's last pick (`PushTool.how`). The whole drawing
  is used up. One `revolve` op (`kind: "profile"`, worker/revolve.py).
- `edit_drawing_tool.gd` (no button; H864): the drawing a step was made from, open in place with the solid faint round it, the
  level below a board. Drag a point, a side, an arc's middle or the centre line; click a side and type its length; double-click a side
  for a new point; Delete takes one out. Each finished change is one `edit_drawing` op; one that would cross the outline over
  itself or the centre line goes back, saying why. With a side out only the window has the outline (`_open_steps`; Undo takes those back
  first) and the solid stays, with Revolve's hint and closing lines; Return closes it. Esc stops what is unfinished, else leaves.
- `fillet_tool.gd` (F, T108, I94, H310): started with edges, faces or boards selected it takes them all into its list
  (and clears the selection); otherwise a click adds an edge or the face under the cursor, a double-click the whole
  board, and a second click on a listed pick takes it out. The list sits at the top of the view (`ctx.ui.pick_list`:
  "Edge of Board 3", "Top face of Board 3", "Board 3 (12 edges)", each with a remove button); listed edges are blue
  dashes, a hovered row's edges amber through whatever is in front (`ctx.view.see_through`: the line shader with its
  depth test off). A typed radius + Return sends one `fillet` op listing edges (faces and boards expanded with
  `ctx.model.face_edges` / `edges`; a curved edge's pieces all name it, and a click on one picks the whole FreeCAD edge,
  `ctx.model.whole_edge`, T282); edges the radius won't fit (the narrower face
  beside them, halved when the edge across that face is listed too) are left out with a status note, and if none fits
  nothing is made, with a rejection note. The draft (G01, H328) cuts every straight convex edge's corner strip out of the
  board's own triangles first, then adds each rounded strip (`rounded`), as a replacing draft piece: a lone edge ends in
  flat caps, two rounded edges meeting mitre (plane through the corner), three at a square corner stop short and a
  sphere patch closes it; odd corners keep caps.
  Runs (H727, I131): a click on an edge takes the chosen run: Edge (that FreeCAD edge), Tangent run (the default: it and every edge
  tangent to it through roundings, one row, `_tangent_run`) or Between boards (a straight edge from the click to where another board's
  face meets it each way, the stops tied to those faces; this is H717's stop picking, `stop_mode` follows it). Option-click steps
  Edge, Tangent run, Between boards; `current_run()` is kept in settings.cfg (`settings_path`, set by live_preferences outside tests).
  Chamfer (H356, I98) is Fillet's second variant (arrow, or F again; the button wears `chamfer`): the same picks; typed `6` (equal),
  `6,10` (two distances: its `takes` says a pair may come) or `6,30°` (`30d`, `30deg`: the box sends the angle
  as `,30d` after the worked-out distance, `accepts` takes the `°`). The first distance goes on the edge's reference face, the larger
  outward normal by z, then y, then x (the worker uses the same rule and sets FreeCAD's FlipDirection per edge, protocol.md); Tab
  (before_gui, like Push/Pull's) flips it, said in the hint. One `chamfer` op (`kind` equal/distances/angle, `size`, `size2`,
  `flip`). The draft (`chamfered`) cuts the same corner strips and adds a flat bevel, mitred where two bevels meet; only square
  convex edges get one, FreeCAD's answer covers the rest.
  Profile cut and Profile add (H361, T293, I98) are its third and fourth variants (the arrow or Tools menu; F still swaps
  Fillet and Chamfer). The strip at the top right (`ctx.ui.profile_strip`, `ui.show_profile_strip`) lists the presets, which
  come only from the worker's `hello` (`profiles`, `worker/profiles.py` PRESETS, kept in `profile_library.gd` `presets`: never
  copied into GDScript), then the user's library (`~/Library/Application Support/Napkin/profiles.json`, read and written by
  `profile_library.gd`; "+ New profile" waits for the editor, H362). Typed `8` is a uniform size, `12,8` width,depth; Tab rides
  the other face. One op per reference face (`_profile_plan` groups the edges; a face row's edges ride that face), carrying the
  profile's own segments. A pick the worker would refuse (an outside edge for Profile add, outside and inside edges mixed) comes out
  again at once with the worker's words in red (`_refused_at_pick`). Hovering an edge tints the face it rides with an arrow and
  draws the cross-section (violet cut, amber add, through whatever is in front). The draft (`profiled`) sweeps the curve
  (`profile_library.gd points`, spline segments through `profiles.gd bspline_points`) along straight right-angle edges; FreeCAD's answer covers the rest.
- `hole_tool.gd` (no key yet, T311, H414): one click drills a `hole` op (worker/hole.py, one PartDesign::Hole) into the board face
  under the cursor, centred where Circle would snap. The strip at the top right (`ctx.ui.option_strip`, `ui.show_option_strip`: rows of
  toggles) picks the screw (#6, #8, #10, #12 from `hello`'s `holes`, never copied here, or Custom), the head angle (82°, 90°), the cut
  (Countersink, Counterbore, Plain) and the depth (Through, Blind); picks stay between uses. Typed `6` (Custom, plain) or `6,15` (and blind
  15) apply to the next click (`accepts_idle`; `takes`: a pair may come). Hovering draws the hole's mouth in the overlay cut violet and its rings and
  sides through the board (`ctx.view.see_through`); the committed draft is the drilled solid (`hole_solid`, style cut).
  `hole_volume` is the P21 prediction, compared with FreeCAD's mesh in `tests/quick/hole_tool.gd`.
- `guide_tool.gd` (T, I90): drag from a face edge, model axis or saved straight line for a parallel construction line,
  or from a point (including the origin) or along the picked edge (within `ALONG_EDGE_DEG` = 15°) for a guide point.
  Arrows cycle axis lock → plane lock → free (shared `tool.gd` lock, T314).
  A press just outside a board takes the edge or corner beside it, not the ground behind (`ctx.pick.edge_or_point`, H879).
  Use a second click, a drag release or a typed Distance to finish. Double-click an edge to extend it as a guide.
  The tool previews through `ctx.view.preview_guide` and appends one journal op with a guide prediction through `ctx.document`.
- `move_tool.gd` (M), SketchUp style: grabbing a selected board transforms the whole selection (T34; move/copy/mirror
  are each one op); otherwise grab a point on a board (or a hole's wall: the hole), move, click or type a distance,
  or press-and-drag (I43). Tab cycles which point of the moving board meets the target (`grab → inside → middle → outside`,
  `Shift+Tab` back; I107), shifting the board under the cursor; Move/Copy reset to grab after each move, Mirror starts at
  the mirror plane and remembers its choice while Move stays active (cleared on model switch). Cursor shows open hand
  over a grabbable object (`CURSOR_CAN_DROP`), closed hand while held (`CURSOR_DRAG`). Ctrl/Option toggles copy; Shift
  toggles mirror (I12c); arrows cycle axis lock → plane lock → free (mirroring a board: axis lock → free, since the
  lock is the mirror plane's axis and a plane lock would change nothing, T433).
  After a copy: `5x` / `*5` for an array, `/5` to spread copies; a plain number right after a move changes its
  distance (its `amend_last`); an arrow first sends it along that axis, to the pointer's side (H788). Mirroring can use any face's plane (T27).
  A corner of the box round the selection can be grabbed too, where no wood hides it and no real corner is as near (`_box_corner`, H878).
  Its mode is a pair: what is held (`held_kind()`: board, hole, drawing) and how it moves (`how`, a `VARIANTS` id; `copying()`,
  `mirroring()`). Ask those, not `state`'s `cut` or `drawing_ids`. `CANT` is the one table of pairs that aren't allowed, with the
  words said: a held hole can be copied but not mirrored, a held drawing neither; a mode chosen before the grab is dropped (H886).
- `rotate_tool.gd` (Q, T297, H370), SketchUp's protractor: click the centre (Move's snaps; the protractor lies on the
  face under the cursor, else the ground; Tab before the first click cycles the axis face / red / green / blue, the
  ring takes the axis's colour, graphite for a sloped face's), click the start of the angle (a snapped point, or a
  red/green/blue axis in the protractor's plane within 12 px), move to turn: the amber draft turns at once and the
  measurements box shows the angle; click, or type `40`, `40deg`, `-15` (`takes`: degrees, so a bare number is degrees,
  counter-clockwise when the axis points at you). Angles snap to 15° (`SNAP_DEG`); holding Shift frees them. Option
  makes one linked copy (`new_ids`, `groups` for whole assemblies, as Move). What turns: the selection, else the unit
  under the centre click (a row member turns its row; inside an entered row the op carries `detach`). A number typed
  right after a turn changes its angle (`_amend_last_turn`). One `rotate` op (worker/rotate.py). Its prediction carries
  the turned board pieces and, for selected drawings, a `drawing_transform` for `../profiles.gd`.
  The ring is drawn with `ctx.view.see_through`.
- `scale_tool.gd` (S, T606, H846), SketchUp's Scale: handles on the box of the selection (else what a click on a board stands
  for; a click off the handles picks it): one board's own box (its stock frame), several boards' shared one if they turn alike,
  else red, green and blue. A square corner scales evenly, thickness too. A diamond on an edge scales across its two axes.
  A round side handle stretches along one axis. The opposite handle stays put. Press and drag, or click and click.
  The tip shows the factor, new sizes, which size typing sets, and when thickness or linked copies change.
  Typed (`takes`: factor, then length): `2x`, `x2`, `50%`, or the finished size (along the side, or the longest affected side from an edge
  or corner). A value typed right after redoes it (`retype_op`). The draft (`scaled_points`) keeps later cuts and pulls
  together at their distance from the nearer end
  (P21, `tests/quick/scale_tool.gd`). Rectangular stock keeps its edge details. Other shapes scale whole
  (`ctx.model.scale_facts`, `_scaled_shape`, H858, `tests/quick/scale_anything.gd`), and the tip says beforehand when the stretch will be FreeCAD's own Scale; a ball tied to what it sits on (H861) grows from its seat; the preference `view.scale_features`
  ("Scale holes and roundings as well", off) scales everything and goes in the op as `features`. One `scale` op. The box and
  handles are drawn with `ctx.view.see_through`.
