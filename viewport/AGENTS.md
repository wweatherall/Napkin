# viewport/: the Godot side

Godot 4.6, Compatibility renderer (on a Mac it draws through Metal; Forward+ hatches edges on thin faces, Q5).
Everything you see and touch: tools, instant drafts, the confirmation wave, typed values, panels. FreeCAD is the
evaluator; this side predicts. The top-level AGENTS.md has the overview; docs/protocol.md the protocol
(update it in the same commit when you change it). Tools have their own guide in `tools/AGENTS.md`.

## Files
- `main.gd` (~890 lines; split in T39 / T41 / T75 / T113 / H177 / H187): setup, materials (`_lines` still forwards to the presenter for callers that want a node),
  worker process and lifecycle, input dispatch (camera input to `camera_rig.gd`, menus in `menus.gd`, the interface built by `ui.gd`).
  When one module starts depending on another, check `main.gd`'s set-up order so the dependency is wired before the caller initializes (H536).
- `live_preferences.gd` (H177): loads, watches and applies `user://preferences.json` to live tunables and default units, `m.live_prefs`; main forwards its properties and entry points for menus and tests.
- `model_files.gd` (H187, H457): settings, last model, output folders, window title, switching models and handling an open refusal, `m.files`; main forwards `SETTINGS` and `_beside_project`.
- `rejections.gd` (H187, H458): rejection notes and cleanup, `m.rejections`. It marks refused actions and removes
  them with their dependents when a red wave finishes. The forced-rejection test hook belongs to the presenter's draft recorder.
- `status.gd` (H436): owns the status line text, colours and message priority. While an export runs its line is amber with a `bar` (fraction < 0 slides it), the Export button pulses amber through `working_changed`, and sync lines wait (H521). A line too long for its place wraps and the bar grows upwards (H880). Only `exports.gd` turns that on and off. Main forwards read access to `ui_sync` for tests.
- `exports.gd` (H887), `m.exports`: the one record of the exports running: what, which model, and whether it still waits for FreeCAD. A new kind of export calls `start`, `send` (its reply comes to `then(resp, run)`, matched by `seq`), `working` with its counts, then `done` or `failed`; never `status.export_*` or `client.send` itself. Losing the worker ends what waits for it, says so, and nothing starts again by itself; what runs beside the window (Blender, drawing.py, FreeCAD's window) goes on. After a change of model an export carries on without the line, and its last words start with its model's name; one not sent yet is dropped. The worker's `export_progress` event reaches it through `menus.on_export_progress`. A drawing waits for the sync that carries it (`doc.drawing_sent`), fills the first half by the parts FreeCAD draws (`drawing_parts`) and the second by the PDF's sheets (`drawing_sheets`, from drawing.py's `SHEET done/total` lines), and slides between them (H793).
- `keys.gd` (T75): the keyboard, `m.keys`: shortcuts, tool keys (`m.tool_keys`, from each tool's `TOOL`), Esc, Enter, Delete / Backspace (I48), typed
  characters, Tab / ⌥ (to the tool before the GUI). main's `_input` / `_unhandled_input` stay the entry points (tests call
  `m._unhandled_input`) and hand it key presses.
- `computer.gd` (H894): what this computer calls its keys and file browser. Write a hint as `Computer.words("{alt} = copy")`: Option on a Mac,
  Alt elsewhere (`{alt_sign}` ⌥, `{cmd}` ⌘ or Ctrl+, `{files}` Finder or Files, `{computer}`); fill the words in before a name goes in with %.
  A const may hold the {name} if what shows it asks. `test_computer.gd` fails on a Mac's word anywhere else. Tests read a Mac's words on every computer.
- `programs.gd` (H894): finds another program (slicer, Blender, FreeCAD) and opens a file with it: an .app on a Mac; on Linux its command,
  its desktop file (a Flatpak has one) or an AppImage. `find`, `open`, `open_default`, `start`; `freecadcmd` for the worker.
- `left_hand.gd`, `key_overlay.gd` (T569, I151): the left-hand keys (off by default). `left_hand.gd` is the one table of places,
  the layout's labels, and `key_of(entry)`, the one answer to "which key runs this tool or command now?" (whatever names a key asks it); `keys.gd` routes
  the places, tracks held keys and answers `now()`; the overlay only draws that. Flying re-picks under the still pointer.
- `camera_rig.gd` (T113): the camera, `m.camera_rig`: orbit, pan, zoom (mouse and trackpad), the live trackpad and
  wheel tunables, and Zoom to fit (H787: View menu, Shift+Z; the selection, else everything shown, between the toolbar and the status bar, H880; a model opens
  fitted, except in test mode, where `fit_on_open` is off). main dispatches camera input to it and owns the scene Camera3D (`m.cam`); tests set a view through
  `m.camera_rig` (`target`, `yaw`, `pitch`, `dist`, then `update_camera()`).
- `measure_box.gd` (T75): the measurements box, `m.measure`: typed text (`vcb`), `typing`, the box itself, typed
  values (`apply`) and `length` requests FreeCAD works out. tests and tools read `m.measure.vcb`, `.typing`, `.length_pending`; main keeps `m.apply_vcb()`,
  `m._update_vcb()`, ...).
- `document.gd` (T39, A31, T113): the document controller, `m.doc`. Owns the op list, `add_op`, ID reservations and `next_id` (the only ID allocator, T67),
  what each answer changes and what follows it (`_after_answer`), confirmed ids, undo floor, redo stack, open / reset, save revisions, and rejection
  bookkeeping (`reject`, `rejected_ids`, `REJECT_WINDOW_MS`, cleared on `reset`); reports by signals and knows
  nothing of meshes. callers read `m.doc.ops`, `m.doc.seq`, `m.doc.model_path`, ... (main no longer forwards them, nor `can_redo`,
  `remove_ops`, `remove_op`, `_restore_counters`, `_consumed_rects` or `_op_of`: callers use `m.doc.*`). Undo, redo
  and branch selection go through it. On open it adopts the journal and signals units and drawing before sync.
  On reload it adopts the outside save, keeps actions drawn while it was loading, and signals the accepted answer before syncing those actions.
- `selection.gd` (T41, A33b): selection and context, `m.sel`. Owns `selection`, `context`, each board's assembly /
  row / family / array / mirror plane, the hidden/deleted sets, `show_hidden`, `hover_body`; deletion (T34, I46); Select All (H878: `everything`
  that `can_pick`); the queries (`unit_of`, what a click takes; `whole_of`, what goes along when a box or Group takes many;
  `in_context`, `is_hidden`, ...) and the actions that add hide / assembly / unlink ops. Draws nothing: main.gd
  and the presenter draw on its signals. callers read `m.sel.selection`, `m.sel.context`, ... (H479); its methods are
  called as `m.sel.*` (H114).
- `presenter.gd` (T41, A33b): geometry on screen, `m.pres`. Owns `body_tris` / `body_verts` / `body_edges` /
  `body_cuts`, `drafts`, and through `profiles` / `waves` / `selection_view` the drawn profiles (`rects`, `loose_lines`), the waves (`step_waves` each frame) and the
  selection / context highlights. Also owns a unit's joined triangles (`m.pres.unit_tris`), Select's drag box (T88 step 2), the mesh / line / collision /
  marker helpers (`tri_mesh`, `line_mesh` (a mesh for a node already in the scene: previews, outlines, guides), `lines` (a new node), `add_collision` (from the mesh's own vertices: Godot's `create_trimesh_collision` rounds them to 0.1 mm, past the worker's `PICK_TOL`, H788; held 1024 times bigger, or rays pass through small facets, H865), `show_marker`), Push/Pull's face highlight, Move's guides (`draw_guides` / `clear_guides`) and
  `mirror_preview` (T88 step 6), and `present_draft` (a committed draft and its wave, Push/Pull's and Move's);
  `draft_tests` (was `push_tests`) is the test recorder of new boards' draft bounds and the rejection filter. callers read `m.pres.body_tris`, `m.pres.drafts`, ... (H479). main routes the document's signals to it.
- `board_view.gd` (H490), `m.pres.board_view`: the confirmed board nodes, the remembered states, and applying FreeCAD's answer, a
  reload or an undo. The presenter forwards `apply_sync`, `apply_reload`, `show_answer`, `show_state`, `reconcile`, `on_removed`,
  `shown_key`, ... The order inside `apply_sync` and `show_answer` is the contract; `test_reconcile.gd` pins it.
  `reconcile()` (H264) squares the screen with the confirmed boards plus the live drafts: a board a live draft
  replaces (Move, Flip) is hidden, every other shown; picking data from the newest live draft of a board, else the
  board; then `apply_context` and the selection's tint, which is drawn from that picking data (H793). It runs when confirmed boards are shown, after ops are removed (undo, rejection) and in
  `apply_sync`. An accepted sync first updates the waves, then shows the boards, drops the ties its drafts guessed (`ties.drop_answered`) and the confirmed drafts, removes
  rejected ops without waves in one `remove_ops`, and reconciles. Main updates the status and emits `confirmed` afterward.
  `apply_reload` prepares waves, shows the outside save, and redraws guides and profiles.
- `profiles.gd` (H188): drawn profiles (rectangles, circles, polygons, lines and arcs), `pres.profiles`: owns `rects`
  and `loose_lines`, their drafts, closed ground-loop fills, and their prediction from Move and Delete ops. The presenter forwards `rects`,
  `loose_lines`, `CIRCLE_SEGMENTS`, `arc_points`, `polyline_segments`, `lines_on`, `drawn_region`,
  `register_rect`, `circle_geometry`, `polygon_geometry`, `rebuild_rect_drafts`, `forget_op`, `drop_confirmed_drafts`.
- `revolve_shape.gd` (H847): what Revolve works out from drawings, pure functions: the strokes that make one drawing (touching, one
  plane, one board), the closed areas a centre line splits it into, the lines that would close an open one, and the spun solid
  and its volume. worker/revolve.py splits the same way with FreeCAD's edges (P21, `tests/quick/revolve_tool.gd`).
- `open_drawing.gd` (H864), `m.open_drawing`: the one way into the drawing a step was made from (a double-clicked face, the
  dotted centre line, "Edit outline"): it asks the worker (`drawing_at`), then hands the answer to `tools/edit_drawing_tool.gd`.
- `step_deletion.gd` (H867): Delete step's draft. The worker is asked what the boards would be when a step's right-click menu
  opens (`without_step`), so the click draws FreeCAD's own answer at once, or says why the step can't go.
- `outline_edit.gd` (H864): an outline while it is edited, pure functions on the worker's `[u, v]` lines, kept as 64-bit numbers.
  It makes the checks worker/edit_drawing.py makes (P21, `tests/quick/edit_drawing.gd`).
- `centre_lines.gd` (H864), `pres.centre_lines`: a spun board's dotted centre line, while the board is selected or hovered.
- `in_wood.gd` (H884), `pres.in_wood`: drawings inside a board, faint through its wood while a drawing tool is on: the stroke
  being drawn always, saved ones only where they run inside a board (`Geo.inside`), so one that merely lies behind a board
  stays hidden. What shows can be snapped to: inference.gd asks `board_of`.
- `waves.gd` (H181, H458): the confirmation and rejection waves (W01-W09), `pres.waves`. It accepts or rejects each
  wave and signals `rejection_finished` to Rejections after the red wave plays. The presenter forwards `op_waves`,
  `trace_wave`, `trace_rows`, `begin_wave`, `step_waves`.
- `light.gd` (T578), `pres.light`: how highlights light up: a hover from the pointer, a selection from the click, a live pull's
  colour from its footprint. Only `overlay.gdshader`'s parameters move; `overlay.mesh`, outlines and `_sel_overlay` are whole
  (or null) at once, so tools and tests read them as ever. `ctx.view.preview(…, "hover")`, `clear_preview` and `ctx.view.pull` drive
  it. It steps nothing once settled. `Highlights: Instant` or the Mac's Reduce motion gives the end colours at once. A check
  that needs it still sets `Engine.time_scale` 0, waits out that frame and calls `light.step`.
- `selection_view.gd` (H181, A33b): selection, how each board looks (context, hiding), the mirror plane and linked-sibling overlays,
  `pres.selection_view`; the presenter forwards `apply_context`, `show_selection`, `show_siblings`, `forget_siblings`, `plane_node`, `_sel_overlay`.
  `show_board(node)` is the one place a board's look and picking are decided (H821): gone, outside (grey), a linked
  sibling (teal), hidden but shown (pale), else wood, with a running wave or a gesture's fade on top; anything that
  changes one of those reasons calls it (waves, the fade, drafts that stand in for a board, `apply_context`).
  "Ghost" means one thing: a stepped-back board's later shape (`ghosts.gd`, T312).
  Its `FaceRegions` are a board's faces and edges for picking: FreeCAD's own faces and edges when the mesh file carries
  their runs (T282, `pres.mesh_runs`: a hole's wall or a circle picks whole), else coplanar triangles grouped (drafts).
  `pres.face_regions(bid)` is the one place they are kept (H810): a confirmed board's by its mesh file's name (freed with the
  mesh by `board_view`), a draft's by its arrays. A hit's `tri` names its face at once, but not after a snap, which moves the point.
- `grid.gd`, `pres.grid`: the ground grid and axes, and the surface grid: a patch on the face under the cursor, or, while a
  shape is drawn off the ground or a plane is locked, over that plane (T621). Its lines and the grid snap both run along
  `Geo.grid_axes(normal)`, so a crossing is a point you can hit, on a tilted plane too.
- `inference.gd`: the one snapping engine (pick; endpoint > midpoint > on edge; axis inference). Every tool uses it.
  A ball has a top, a bottom and a centre (`_ball_points`, H861), the last two caught through its own front. The snaps that are one
  exact point are listed once, `Geo.POINT_SNAPS`.
  Point snaps are gathered only from boards near the pointer (`_drop_far_boards`, H810), which must never change a snap.
- `tools/`: one object per tool (see its guide); `tool_registry.gd` finds them (each declares a `TOOL`), and the
  toolbar, Tools menu and tool keys come from that.
- `properties_controller.gd` (H459), `m.properties`, sends inspections through the worker link, matches replies by
  request and document sequence, and applies edits and Board history actions through Document and Selection.
  The panel (`property_panel.gd`, T46, I36) shows the snapshot, step line and waves, previews fits, and signals edits
  and clicks. UI owns the panel and connects its highlights to the Model history panel.
- `appearance.gd` (T88 step 1, T113): wood: the library, each board's material, the wood shader material presenter.gd
  asks for (`wood_material`), the current Paint wood, and the Paint and T (grain) commands. Made with the document
  and a texture-path callable, not Main.
- `save_prompts.gd` (T113, H513): the one way out of a model, `request_leave(then)` (Close, Quit, New, Open and recent files: send what's unsent, wait for the save, ask on failure, then `then`), and the outside-save questions, `m.prompts` (a Node, main's child): their dialogs,
  state, deadlines and choices; document.gd decides when to save or reload, main connects its signals here.
- `worker_process.gd` (T113): the FreeCAD worker's process, `m.worker`: finds, probes, picks, starts, restarts, watches
  and stops the worker, and writes worker.log. The document sends the open request and handles reconnects
  (`send_open`, `on_link_up`); `worker_client.gd` owns the socket.
- `ui.gd` (T113): the interface, `m.ui`: the theme and palette (`c`, `box`), toolbar, Properties panel, status bar,
  tooltip, toggle buttons and the save indicator. Toolbar buttons show icons from `icons/` (H323: `<id>.svg`, `<id>_dark.svg`; `ui.icon_for`, `set_button_face`; the name and key stay in the tooltip, the text label only where an icon is missing). Main keeps the label nodes (`ui_hint`, `ui_tip`,
  `ui_saved`); MeasureBox styles its box through `m.ui`.
- `commands.gd` (T589): every command that isn't a tool, one entry each: name, key, icon, tooltip, why it's greyed, which menus list it
  and where, and what to call. The menu bar, toolbar, right-click menu and `keys.gd` read it; nothing else lists commands, so a new one is one
  entry (its key also goes in `test_tools.gd`'s typed list). `named` and `tip` take a tool's `TOOL` too. What a command does stays code.
- `menus.gd` (T113): the native menus, `m.menus`: builds them (the Tools menu from the registry, Units, Wood, Help), keeps
  their check marks and shows New / Open's dialogs. Toolbar buttons, menu items and keys.gd's shortcuts all call
  `m.menus.run(tag)`; model switching and new windows stay in main.
- `render_export.gd` (H509), Export > Render: asks the worker for a fresh `model.glb`, then runs Blender on
  `tools/render.py` beside the window; a second render of the same model replaces the first. `menus.gd` greys the item without Blender.
- `feedback.gd` (T302, H366): in-memory ring buffers for the last 60 s / 300 key presses and ~20 Hz mouse path + clicks/wheel,
  `m.feedback`; Help > Send feedback…, toolbar Feedback button, or `⌘⇧F` freezes the buffers, captures the screenshot before
  opening the dialog, and Send writes the local bundle under `~/Documents/Napkin/Feedback/<YYYY-MM-DD HHMMSS>/` (full journal, op statuses, branches, and selection); replay any bundle in FreeCAD with `python3 tools/replay_bundle.py "<bundle>"`.
- `frame_meter.gd` (H803), `m.frames`: how long each drawn frame took (first input or `process_frame` to `frame_post_draw`, so idle time isn't counted) and, over 100 ms, the tool and timed steps (`start` / `stop`: hover, snap, grid, click, mesh, waves, overlay, draw). Feedback writes the last minute as `frames.json`; the status bar shows it with the `view.frame_rate` preference. Time a new heavy step by name.
- `preferences_window.gd` (H700): the Preferences window (Napkin > Preferences…, ⌘,): one tab per `# group:` in DEFAULTS, each key its control (switch, slider + number, units field, slicers list) built from `Preferences.layout()`; a change goes through `live_prefs.write_preference` (one key of the file, applied at once). "Open the file" opens the raw JSON.
- `preferences.gd` (I63, T111): reads, checks and watches the preferences JSON (the default units and the feel
  tunables); standalone, the caller passes the path; tests make their own file. main.gd loads and watches it outside
  test mode (H103); code reads the live tunables (`TOOLBAR_ICON_PT` is redrawn by `ui.set_icon_px`, H327) (`Inference.snap_px`, `Tool.drag_pt` (× `Inference.px`), ...), never the constants,
  which stay the built-in defaults. A test that changes them puts back only the keys it changed (pass a partial dict to `_apply_preferences`, not `DEFAULTS`, which would reset trackpad/zoom/etc. for the next step).
- `profile_library.gd` (H361): the edge profiles Fillet's Profile cut / add offer: presets (from `hello`'s `profiles`), the user library file, a profile's curve as points (`points`, `reflect`).
- `profile_editor.gd` (H362): the docked graph-paper editor for a profile (`ui.profile_editor`, opened by `ctx.ui.profile_editor` from the strip's New / Edit): Line, 2-Point Arc, Curve, snaps, Mirror 45, Save / Use now into `profile_library.gd`. Arcs are saved from their three points at full precision: rounding them leaves gaps FreeCAD's pipe refuses (probes/H362-drawn-ogee). `main._unhandled_input` offers it keys first (`handle_key`).
- `units.gd`: lengths. `evaluate_length` / `evaluate_pair` give FreeCAD's answer for a typed length at once (a
  port of `worker/length_input.py`; what it declines goes to FreeCAD); `format_length` for showing lengths.
  Keeps the formats, typed-length vocabulary, polygon limits and geometry tolerance from the worker's `hello` reply
  in memory. Submitted lengths wait in the measurements box during startup and use the opened model's units.
  What a hyphen before a fraction means (I143) is `hyphens_join`: the preference rules, else the model's style
  (`model_hyphens`), which the measurements box sets from the file, the first measure typed that shows one, or the
  Units menu, and saves with the units (`set_units` `hyphens`).
- `requests.gd` (T384), `m.doc.requests`: the only place that numbers (`seq`), sends and matches the document's requests
  (sync, open, flush, reload, keep_mine): `want_sync` / `send`, `in_flight` / `dirty` (one sync out; edits meanwhile go
  together once it returns), `awaiting` (cmd -> the seq whose answer counts), `current(cmd, resp)`, `ours(resp)` (the
  model), `forget` (switching models), `waited_ms`. Document builds the fields and takes the answers; callers ask
  `m.doc.busy()` and read `m.doc.seq`. It also carries the window's asks: inspect_properties (Properties), face_grid (the
  presenter), length (the measurements box, and the mismatch log's checks beside it) and set_units. `ask(cmd, fields, then)`
  numbers each by `request_id`; `on_reply`, the one place that matches them, calls `then(resp, counts)`, where `counts`
  says whether the seq and model are unchanged and, for a question about the model, nothing is on its way to FreeCAD.
  `waiting(cmd)`, `drop(cmd)`; `forget` ends them all. An ask waits for the link (H746): made while it is down, or lost
  when it drops, it goes on the new one, a question about the model after the first sync, the others at once.
  What a person does goes in through `m.doc.add_action(type, fields, prediction)`: it queues one sync for all the ops
  the handler adds, and the document is busy from then on. An action that writes its own status line calls
  `flush_sync()` first, because a starting sync writes "FreeCAD catching up" over whatever is there. `add_op(..., false)`
  only records: its caller syncs.
- `worker_client.gd`: TCP framing, reconnect, protocol checks at the socket (H282), and reply dispatch by `cmd`
  (H458). Main binds the window's replies and adds the document's own (`doc.reply_handlers()`). `message_check.gd`
  uses the in-memory spec from `hello` and checks the pipelined startup requests when it arrives. A mismatch
  fails a test and goes to `user://mismatches.jsonl` in the app, where the message still goes through.
- `tests.gd`: small test-mode dispatcher (main.gd's `_read_args` turns
  `--<name>test` into `m.suite`; `suite_path` finds its script); `tests/harness.gd`: shared input, timing and assertions;
  `tests/suites/`: one script per UI suite; `tests/quick/`: one script per quick section (T51).
- Shaders: `confirm_wave*.gdshader` (the wave; `wave_board.gdshaderinc` is what its two board versions share), `overlay.gdshader` (highlights on faces, and the light
  over them), `wave_edge.gdshaderinc` (the soft edge the waves and that light share), `line.gdshader` /
  `line.gdshaderinc` (lines), `board.gdshader` (plain boards), `wood.gdshader` (painted boards). Every shader that draws a
  board takes its slope tone from `carved.gdshaderinc` (T577), so a wave ends on the colour the board keeps.
- `outline.gd` (H855): a round board's outline. It lists the edges between a curved face's facets; `presenter.board_lines`
  puts them in the same mesh as the board's edges, and `line_rim_position` in `line.gdshaderinc` shows those that turn
  away from the camera. A shader that draws board edges calls it. A big mesh's are found on a background thread, which
  `presenter._join_outlines` collects: a pool task left uncollected crashes the app as it quits.

## How it works
- The viewport draws each draft and starts its wave before the action's sync goes out (see Making an action in
  [the tool guide](tools/AGENTS.md)). FreeCAD catches up and the real mesh replaces the draft (W01–W09).
- Confirmed boards: the worker writes `bodies.json` plus `meshes/<board>-<key>.bin` (triangles, normals, FreeCAD's
  exact edges and corners, as PackedVector3Array bytes); `board_view.gd` `show_answer` builds only files it
  hasn't seen (A29). The last `STATE_CACHE_MAX` confirmed states are remembered (`_remember_state`), so undo shows at once (A28).
- Model history (U01, U07, H438; a selection's own steps in Properties are its board history): `document.gd` keeps each action in `model_history_tree.gd`; the worker still receives the
  selected path as a linear op list. `model_history_panel.gd` formats the action labels for the panel and rail.
  Right-click or Control-click a branch tick or row to replay the range from its split (U09). Board history shows
  the selected board’s abandoned steps and offers the same branch range as the rail. Copies are ordinary ops with fresh IDs,
  for what they make too, and the steps after them follow the new ones (`_with_ids`, H862).
  Their `history_apply` metadata gives the source node and batch. Both trees keep the source (`from`) and draw one
  return stream per batch on the current path. Reapplying further down skips sources already on that path.
  Properties displays its own Board history labels from the worker's inspection. Undo goes to the parent, redo follows the preferred child and new edits can
  fork. Rejections and merged board history clicks delete their steps. The left rail (`model_history_rail.gd`) restores
  a step or enters a side branch through its spur. The worker records the tree from the syncs and saves it with the model (H431, `journal_file.record_sync`); this one mirrors it: it predicts by the same rules, sends what it took out for another reason as `oplog.removed` (`model_history_tree.erased`), and takes the worker's tree as is on open and reload (`reset(ops, floor, saved)`). `test_document.gd` compares the two at every step (P21). Trees from before a FreeCAD edit come back `archived`: one closed branch row, never restorable. Esc cancels the tool's
  gesture (`in_gesture()`) first, then the selection, then the assembly you're in.
- Worker (W13): a window uses the worker on port 7878 if `hello` reports a protocol at least `MIN_PROTOCOL`
  (worker_process.gd; the worker's `PROTOCOL_VERSION` in serve.py is the only version, docs/protocol.md; `m.worker.worker_of`) and the same hash (`worker_identity()`: every worker .py except tests),
  else starts one there (an older one gets a private worker on a free port). Each
  window has its own FreeCAD document; a model is open in one window at a time (`already_open`, the owner gets
  `focus`; a window launched on a taken model closes itself). Closing a window sends `bye`. If the worker dies,
  whichever window notices restarts it. File > New Window (⌘⇧N). Files beside the viewport: `_beside_project()`.
- Typed values (`measure_box.gd`): `apply_vcb` keeps Move's count syntax (`3x`, `/3`) for the tool; a length is worked out by
  `units.gd` at once and handed to the tool in mm; only what it declines waits for a `length` reply.
- Context: from outside, a board stands for its assembly or array row (`unit_of`); double-click with Select enters
  one (`enter_context_of`, the rest greyed and unpickable), Esc leaves. A plain click on empty space outside the
  entered level leaves every level whose boards' screen rectangle it falls outside of (T433, SketchUp): in Select,
  and in any tool the click did nothing in (main.gd `tool_click`: no op, no selection change, no gesture started);
  a drawing tool's click on empty space starts drawing, so it stays inside. Inside an entered array a moved copy leaves
  the row (op `"detach": true`, I32); a board pushed out inside an assembly joins it (op `"assembly"`). Inside a
  mirror group the plane shows and moving the copy moves the original reflected.
- Inside a drawing (H884): entering one line, arc or outline opens everything that touches it (`profiles.gd` `touching`, the
  drawing Revolve would take), kept in `sel._drawing` so it outlives the line it was entered by. A click takes one line, or
  one side of a rectangle or polygon as an `edges()` reference whose `body` is the drawing; deleting that side leaves the
  others as lines, one undo step (`_delete_sides`).
- Geometric selection (I93): inside a board, `ctx.selection.edges()` returns `{body, a, b}` references and
  `ctx.selection.faces()` returns `{body, normal, point}` references. Points are Vector3 in model mm. These are
  independent of the board and drawing IDs read by `ctx.selection.ids()`. The presenter resolves them against
  the current tessellation and uses blue line strips and the selection tint. Face regions follow connected planar
  triangles. Curved boundaries use the segments in the mesh export.
- Selection (T34): Select drags right for enclosed units, left for crossing units; Shift adds. Move on a selected board uses the whole selection (copy/mirror too); a copy of every board of an assembly makes a new assembly (`whole_groups`, outer ones too); 3x / /3 makes a row of linked assemblies with editable spacing (T58, I52). Enter the row, then an assembly; moving a copied assembly inside the row detaches all its positions while keeping shape links (I53). Delete / Backspace (I48): once the measurements box is clicked or typed in (`typing`), they edit it, even emptied, until a click in the view or a new selection; otherwise they delete in one op, in any tool: mid-move what's being moved, else the selection (Edit > Delete has no menu key), and the status says what went and that ⌘Z brings it back (T433). Deleted IDs follow ops immediately, suppressing confirmed and draft collisions even with Hidden geometry on. Deleting an entered row's original promotes a survivor and keeps the entered context with it (I46). Cached undo/redo states restore relationship metadata as well as geometry.
- Right-click in the view (T433, `menus.view_right_button` / `open_view_menu`): a right press and release with no
  motion between opens a small menu (Hide, Delete, Unhide all, Leave this level); a right drag still orbits. Over an
  unselected board it first selects what a Select click would; its items run the same `menus.run` commands as the keys.
- Hide (T28, I37): H hides the selection (else the board under the cursor), Shift+H unhides all; Edit > Unhide
  selected / last; View > Hidden geometry ghosts hidden boards (pickable, to unhide one). The hidden set comes
  from `ops` (`hidden_boards()`, applied in the presenter's `apply_context`), so hide and its undo show at once; `is_hidden`
  boards aren't picked or snapped to.
- Wood: painted boards use `wood.gdshader` (no UVs: laid out from world position along grain / across; end grain
  mirror-repeated). Board nodes are cached by mesh + material + grain, so a repaint rebuilds the look.
- Tools and tests `preload("res://main.gd")` for typing; main.gd `load()`s them at runtime (no preload cycle).
  No `class_name`: Godot run from the command line doesn't register new global class names.

The toolbar's Solid button (H355; after the tool segments, before Group) runs `menus.solid_last` (Union at first) on the selection; its down arrow lists the same commands as Tools > Solid Tools, runs the pick at once and the pick becomes the button's face (`solid_<kind>` icons). Both grey under two boards (`ui.update_solid_button`, on every selection change).

The toolbar's Group button (H378; after Solid, before Undo) groups the selection (`⌘G`); a mirrored pair, a row or a group goes in whole and stays one, and Ungroup gives it back (`apart` in the op, H878); its down arrow lists Group (`⌘G`), Ungroup (`⇧⌘G`) and Make unique (`U`: every linked board of the selection, else the one pointed at), each greyed with its G10 reason in the tooltip when it can't apply (`menus.group_menu_items`). A selected group shows a dashed blue outline round its members (`selection_view.gd`), and the breadcrumb (`level_trail.gd`) shows each group's name with a small group icon.

A tool with `"apart": true` in its `TOOL` (Paint) stands at the toolbar's right end. Where there is no menu bar (a page, `docs/web-preview.md`), the toolbar also has a Units button and an arrow beside Paint; both menus' rows come from `menus.units_rows` / `wood_rows`, which fill the menu bar too.

Tools > Solid Tools (I95) enables Union, Subtract, Intersect and Trim with at least two boards selected.
Pick order sets the cutter or the surviving ID. Union outlines the result for two axis-aligned boxes and outlines the inputs for other shapes. Subtract and Trim
preview the remaining stock when both meshes are axis-aligned boxes. FreeCAD confirms the geometry.

Construction guides (I90): the presenter draws the active `guide` entries after the latest `delete_guides`
on every document sync, including open, undo, redo and rejection. The saved lines extend 10 m to either side.
Inference gives guide points endpoint priority. After edge midpoints and face centres come guide crossings and
straight edges meeting another board’s flat face, then the middle of a guide across a face, then edges.
An ordinary on-edge snap wins over an on-guide snap. Guides stay in the model journal for Napkin to draw.

## Rules
- Colours come from `palette.gd` (one meaning each, G07): blue selected/hover/box (strong when selected, faint when hovered; edges and outlines `SELECTED_LINE`), teal linked, graphite drawings, violet cuts, green the step a board's Board history shows.
- A lit material that isn't a shader comes from `SelectionView.see_through` (H895): it asks for Lambert, as the boards' shaders do.
  Godot's default there, Burley, leaves pixels unlit on an Intel HD 3000. An unlit one sets `SHADING_MODE_UNSHADED` where it's made.
- Overlays lying on faces use `overlay.gdshader` (depth bias in the shader). Never offset node transforms: that
  broke rectangle picking. Lines get the same bias in `line.gdshaderinc`; the grid has none and draws first.
  A tool preview lying on a face uses `cut_highlight`, not `cut` (`mat_cut` has no bias and z-fights).
- Never draw with PRIMITIVE_LINES: 1-pixel GL lines get no anti-aliasing and vanish. Use `pres.lines()` or a tool's `ctx.view.preview()` (W12).
- Godot 4.6 delivers an injected gesture (Input.parse_input_event) twice per frame; `_repeat_gesture` drops the copy.
- When spawning a child with `OS.execute_with_pipe`, drain its stdout/stderr pipes in a loop until the child exits (reading once after exit can lose output).
- UI overlays created in `make_ui()` sit behind `Control` nodes added directly to `ui.root` later in `main.gd` (e.g. `level_trail`); call `root.move_child(overlay, root.get_child_count() - 1)` when opening an overlay (as `open_more()` does).
- Test hooks (`delay_ms`, forced rejection, `--*test`) are for testing only (P02).

## Tests
- The fast test and a merge by day run the section `bugs_we_met` (one small check for every window bug we've met, P118)
  and the sections the change itself added or changed. A bug fix adds its check there.
- The whole quick test is `tests/quick_runner.gd` (`--quicktest`, `tools/quicktest.sh --full`, and at night): every feature once,
  each step checking its own answer. Each section is `tests/quick/<name>.gd` with a `run()` method;
  `QUICK_LANES` in quick_runner.gd deals them into the six windows the script runs side by side
  (`--quick-lane=N`, T49; keep the lanes about equal in time). A new feature: a step in a
  section, or a new section file (it joins the shortest lane by itself; list it in a lane to pin it). Its sections share one model (`_fresh` clears
  the window and syncs the section's ops; `own_file` for model switching); in quick mode drags take 2 frames, waves
  get 2 frames' pad and frames skip the physics tick (T48: 26 → 14 s). It prints where its time goes (`QUICK timing`).
  `--fast` gives any suite that pace but keeps the physics tick (picking a draft drawn a moment ago needs one: the
  face test's draw-on-a-draft step misses without it). A quick section that picks by physics ray (trimesh hits) must
  `await` a `physics_frame` first, or it passes without the bug (H344). Not for recordings (P03).
- Quick section `after_refusal` (H836): each op type in hello's `op_contracts`, refused by FreeCAD and then undone on an
  awkward model, must leave the screen as the model opened afresh, and each acting command's words must stay two frames;
  a new op type fails there until `_samples()` has it.
- A keyboard step sends the physical modifier events too (`_key_state(KEY_SHIFT, true)` around Shift+8, not just the
  `*` character), and checks both while a gesture runs and right after it ends: they take different paths (H210).
- Recorded suites (`--facetest --movetest --mirrortest --infertest --holetest --zfighttest`) are compared with
  `tests/reference/` by the full test. Visual only: `--linetest`, `--zfighttest`; timing `--perftest`; `--heavytest --model=<file>`.
- Headless tests: `tools/TEST_WITHOUT_THE_APP.sh` finds every `viewport/test_*.gd` and runs it with
  `Godot --headless --path viewport --script res://<file>`; each prints `<NAME> TESTS: N passed, M failed` and its
  first lines say what it covers (the document controller, selection, stale Properties replies, the tool registry, the tool interface, the
  units parser against `tests/length_cases.json`, `reconcile` on a headless Main with fake replies, and that the test scripts' `--<name>test` flags start their
  suites). A new file needs no other edit. `test_document.gd` provides
  `FakeClient.last_of` / `drain` and request-matched reply/event builders (`reply`, `reload_reply`,
  `keep_mine_reply`, `open_reply`, `error_reply`, `outside_save`) for P42 document-controller failure-path checks.
  `test_tools.gd` also runs inside
  the built pack (`tools/BUILD_THE_APP.sh`); quick-test `registry` checks the real toolbar, and `selection` the
  selection behaviour in the window.
- Tests use a private worker on a port it picks itself and reports in a file (T47); `--port=N` uses an outside
  one; `--shared-port=N` tries sharing next to a running app.
- Suites drive the UI with a simulated cursor. Test mode ignores host mouse events away from that cursor and
  host pan and magnify gestures; `_gesture` tags synthetic gestures. The grid follows the real zoom and units.
  For a snap test use the active step or choose the zoom; pin for an isolated fixture only, then unpin. Run suites on their own port (not 7878: the app's worker may
  hold it), one at a time per worker (the full test's three lanes each have their own), and don't name a results folder after a viewport copy. Test runs at
  the same time each own their worker ports (T47).
