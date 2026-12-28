# worker/: the FreeCAD side

Runs inside FreeCAD's command-line program (`freecadcmd`): a long-running worker on 127.0.0.1 (newline JSON),
one thread serving every connected window with `select` (W13). It keeps a live FreeCAD document per model, turns
each action into native features, and writes what the viewport reads. The top-level AGENTS.md has the overview;
docs/protocol.md the protocol (update it in the same commit when you change it).

## Modules (T42)
- `replay.py` only starts the worker (`freecadcmd` runs it by name; it names the module `replay`, not `__main__`,
  and doesn't put this folder on `sys.path`, so replay.py does). One-off: `OPLOG=ops.json OUTDIR=out`.
- `common.py`: shared basics (FreeCAD imports, `TOL`, `OpError`, `vec`/`unit`, `add_props`, `Frame`, wood cards);
  modules import only the shared names they use, explicitly (T50).
- `board_kinds.py`: the one board-kind layer (`BoardRef = model.board(bid_or_obj)`, `ArrayMember`, `ArrayAssembly`, `row_kind`, `row_host`, `is_row`, `outside_tip`; T267, H340). Stateless per-call view answering a board's canonical `kind` (`body`, `link`, `linear_station`, `ortho_station`, `point_station`, `mirror`), single-station `world_shape()`/`upstream_shape()`/`visible_bounds()`, `definition`, `feature_target()`, `outside_mode`/`outside_frame`/`outside_tip`, `detach_plan`, `unique_plan` and `delete_plan` (the Model method that detaches it, makes it unique or deletes it), `features` (`FeatureAnswers`: where a feature goes), `shown` (`ShownAnswers`: whether Properties turns it and whether it steps back; a row's labels, panel section and typed values are in `RowAnswers`), `placed_definition`, `definition_frame`, `holders` and `assemblies`.
- `model.py`: `Model` (reads the document; building blocks: boards, planes, extrusions, booleans, `Tip`; `apply`;
  `HANDLERS` is worked out from the `op_<type>` methods; `action_mixins()` finds the mixins). Each kind of action is a mixin in its own file: `push.py` (rect, push/pull, through-cuts),
  `move.py` (move, copies, links, detach, make unique), `rows.py` (array and linear-pattern rows: members, spacing, conversion, deletion; H337), `mirror.py`, `flip.py` (no actions of its own: turns a copied Body into its mirror image feature by feature, for Make unique on a mirrored copy; a new kind of feature with a direction or a tie needs a line there), `assembly.py`, `paint.py` (paint,
  grain), `solid_tools.py` (I95: one native Boolean, with input shapes retained for editing; from outside it changes only the picked copy or side, T555), `boolean_check.py` (H871: whether FreeCAD's boolean is right, and leaning a ball's poles out of its way; `mend_booleans` looks again after every action), `trim.py` (H784: a Trim with `cutters` is a `Trim by <cutter>` Boolean step in the board's own Body, or a cut on top of a linked copy, row or either side of a mirrored pair; a copied board's trim moves on top of it and each copy gets its own, `copies_keep_trims`, H872; `refresh_trims` puts each cutter link (`SSTrimBy`, `SSTrimOf`) where its board is after every action, as a plain value, because an expression naming the trimmed board's own Placement would loop), `visibility.py` (hide/unhide, T28), `fillet.py` (fillet and chamfer, one operation on edges found by geometry, H310, T552: whole edges, one copy, to a point, or stopped between boards), `edge_shapes.py` (what a fillet, a chamfer and a drawn profile each cut: sizes, label, whether it fits, its section), `curve.py` (H363: `curve`, one native cubic B-spline by control points in a Lines sketch, poles exposed; `closed` (H807) makes it a periodic B-spline, whose sketch blocks the exposed pole geometry rather than the spline, which doesn't solve; a pushed curve face keeps the exact B-spline in the board's sketch, `model._add_face_wires_to_sketch`), `profiles.py` (H360: router-style `profile_cut` / `profile_add` as SubtractivePipe / AdditivePipe, the five presets, a bottom-bearing cut on inside corners; on one copy or stopped through `outside.py` and `fillet.py`, as any edge cut), `rotate.py` (H370: `rotate`, a Placement turned about an axis through a point: Body, Link, a row's host, a drawing's sketch; a station detaches first with `detach`, `each` turns every copy in its own place by turning the part the row repeats (`turn_every_copy`); a copy is Move's copy by zero, then turned; a live fit follows, and a turn after which it can't reach its face is refused, probes/H370-rotate-fit), `scale.py` (H846: `scale`: each board's sketches are remapped point by point (`Stretch`: what sticks out past the first step and every later step keep their size and their distance from the nearer end; with `features` all scales) and every dimensional constraint takes its value from the mapped geometry, pads' lengths too; later dress-ups find their edges again by the same map; refused in words: a skew, a formula, a fit or tie it would break), `scale_together.py` (H856: more than one board: one linear map; `Everything` walks what the boards are made from, each thing growing about its own frame's origin and every place going where the map sends it; a new kind of row, copy or cutter needs a branch in `Everything.inside`; `_joints` are the cuts and tenons between boards of the selection, which grow with them), `scale_base.py` (H858: the first step scaled by the first way that works, `way_of`: its numbers; an ellipsoid or an ellipse; else FreeCAD's `Part::Scale` of the step in an inner Body, one per board, its factors multiplied by the next scale. `window_facts` is bodies.json's `scale`. After an uneven `Part::Scale` every face and edge is a B-spline, so ask `common.is_flat` / `plane_of` / `is_line`, never the type of a Surface or Curve, and use `common.exact_box`: `BoundBox` is loose there, and `optimalBoundingBox` now and then stops short on an egg; what stands on such a shape asks `ScaledShape.face_went` where its face is), `curved_face.py` (H806: a flat drawing on the plane touching a curved face; `plane_from` calls `tangent_plane`, the pulled sketch is attached with `MapMode = TangentPlane`), `revolve.py` (H845, H848: `revolve`, a closed outline spun round an axis in its plane: a sphere (a half circle whose Body sits where it touches the surface, `normal`), or any push target spun by `angle`, a Revolution in a new Body or with `cut` a Groove; H847: `profile.drawing`, whole drawings split along the axis into areas (`_areas_of_drawing`; those sharing an edge fuse into one outline, the rest are boards of their own), and `into`, joined to or cut out of any board under its dress-ups and holes, on every copy or with `outside` on one), `sitting.py` (H861: a ball tied to what it sits on, `SSSits` and `Sunk` on the ball, put back after every action by `carry_sitting`; no op of its own), `edit_drawing.py` (H864: `drawing_at` finds the step that made a face and its sketch as lines in a frame of the board's own; `edit_drawing` puts a whole changed outline back into that same sketch, keeping the constraints that still hold, and its `Redrawn` tells `later_steps.py` where every point of the old sides went; a new kind of step with a drawing needs its type in `PULLS` or `SPINS`), `delete_step.py` (H867: `delete_step` takes one step out of a board and keeps the later ones: `board_steps.remove_step` rewires, `Gap` finds each later step's edges and faces again and says which stood on it; `Session.preview` does an action and takes it back, for the window's draft), `hole.py` (H414: `hole`, one PartDesign::Hole on a placed point sketch in the face's board, ThreadType None with custom cut values: plain, countersink, counterbore, through or blind; the wood-screw presets `HOLE_PRESETS` go to the window in `hello`), `loft.py` (H373: `loft`, `PartDesign::AdditiveLoft` between drawings or board faces; joins into the first section's Body when it is a board's face, else a new Body; drawing sections stay live sketches), `deletion.py` (dependency-preserving delete and original promotion, T34/I46). A feature goes into a board through two shared steps (fillet.py): `with self.under_row_pattern(c)` builds under a native row's pattern, so every copy gets it, and `with self.under_holes(c, bid)` under the trailing screw holes; never step the Tip by hand. `with self.edit_site(op, board, label)` (outside.py) chooses between that and an `outside` edit on one copy, after the pattern; on a component or Draft row a one-copy fillet, chamfer or hole is a Part feature on the outside stack. An action that changes a row's make-up lifts those edits off and puts each back on its own copy (`outside_edits_lifted`), so a conversion needs no code for them; a trim across a whole row is one cut on the row, and a copy that leaves the row gets that trim made on itself (`row_trims_kept`, solid_tools.py); an action that leaves rows as they are goes in `outside.IN_PLACE`. Refuse with `common.OpError` and words William can act on, never a bare exception; name a step with `naming.step_name(feature)`, never its Label (H880). A new op: an `op_<type>` method in the right mixin; that is all (it is in `HANDLERS` by
  its name, so name helpers anything but `op_`). Also add its sample setup in `worker/test_op_contracts.py` (`worker/op_contracts.py` rejects unknown op fields, H732), and its row in `docs/protocol.md` (plus a `docs/protocol-pending/<job>.md` line for a protocol change, H760). A new kind of action: a new `worker/<name>.py` with a top-level
  class `<Name>Actions` (its `op_*` methods); `action_mixins()` finds it by reading the sources (ast) and joins it
  to `Model`, and the hash and app bundle take every non-test .py, so no other file changes. A method name two
  mixins both define stops the worker at import. Add its scenario step (`scenario/NN_feature.py`).
- Face references (`{body, normal, point}`) match within `PICK_TOL` (0.01 mm): the window's point comes from its mesh and sits micrometres off a sloped face's exact plane. `plane_from` takes the face's own normal and puts the origin exactly on it (H350).
- `later_steps.py` (H785): the steps after one that changes size or place. `Model.apply` reads them before every native
  action (`hold`) and puts them right after each recompute (`settle`), whatever changed the size: a drawing on a face that
  moves goes with it, with what was made from it; later fillets, chamfers and edge profiles find their edges again by
  geometry. `ride_ahead` moves those drawings before the first recompute, so a new size builds each step once (H829); an
  action that recomputes for itself calls it first. A groove drawn from one end of a board to the other (H797) follows the end that moved: its own sketch Length
  or Width constraint changes by the move (`_stretch_drawing`), unless an expression ties it. No action needs code for this. Only the last `settle` refuses (`refusal`: the step by its number, what to do),
  because a tie may still move the board again or let go (H714). A new kind of dress-up needs its edge property in
  `model._edge_link`.
- `links.py` (`LinkActions`): live links, "this follows that" (docs/proposals/live-links.md). Write a placement
  or length that follows another object through its public methods (`follow_frame`, `follow_row_slot`,
  `follow_through`, `follow_floor`, `tie_to_face`, ...), and break one with `break_length_link` (it becomes a plain
  number at its last value). Kinds not moved yet are listed in the note.
  Every kind of follower is read into one `Follower` record by `links.py` (`followers()`, `wire_ties()`), checked by one
  loop check (`check_loop` / `would_loop` by `(board, step, side)`), and released by one `let_go` / `untie` (H827); a new
  kind of link needs a reader in `links.py`, a branch in `let_go`, and a line in `test_followers.py` (H825).
- `come_back.py` (H639, T413): a FreeCAD save read back as Napkin's actions. `Session.reload_outside` replays the file's own journal into a scratch Session (Napkin's last version), `come_back.diff` compares it with FreeCAD's document object by object (by name), `translate` turns each change into ops Napkin has (property_edit, rename, move, rect + push_pull, hole, fillet, a deleted feature's ops taken out), the scratch session rebuilds with them and every board must be `_same_solid` as FreeCAD's. If so the rebuilt model becomes the live one (floor 0, `Session.in_freecad` = the new ops' IDs, saved in the journal and sent as `in_freecad`; the history says "in FreeCAD"). Anything with no Napkin action (a Thickness, an unknown property), a file whose journal already has a FreeCAD floor, or any board that differs keeps the whole save as FreeCAD's, as before (A36, A71). A feature setting Napkin's action wouldn't make (`UNREAD`: a reversed pad, a pointed hole bottom...) is said, never dropped. The merge when both sides changed (`analyze_both_changed`) makes the same comparison (`_rebuilt_differs`) on the version FreeCAD opened, and refuses, saying which board, rather than guess; over a FreeCAD floor it can't know that version and says so (H837). Test: `test_come_back.py`; a test that wants the old behaviour edits something Napkin has no action for (`test_link.freecad_save` flips the Pad's Refine unless `plain=True`).
- `export.py`: bodies.json entries, per-board mesh files and their caches, model.glb, the TechDraw page. A mesh lies
  inside a curved face by up to `common.mesh_sag(face)` (0.1 mm; up to 0.5 on a big ball, H855), and so does a pick on
  it: match a picked point with that, not 0.1. A small circle's drawn edge is finer (`common.edge_sag`, H880). `tessellated` meshes the fine faces together, then the whole: one face at
  a time leaves gaps between curved neighbours.
- In `come_back.py`: the Plans page isn't compared (H842): a read-back takes FreeCAD's page whole, and a merge keeps Napkin's unless FreeCAD changed it (`journal_file.freecad_changes`, computed on demand against the saved baseline with nothing written at save time), when it refuses, saying so.
- `session.py`: `Session`, one live document per .FCStd: `sync`, undo, rebuild, journal, saves.
- `serve.py`: the connection loop (`hello`, `open`, `sync`, `length`, `inspect_properties`, `bye`, `quit`; `saved`
  and `focus` events), ownership (one window per model), delayed saves, idle exit (`SERVE_IDLE_EXIT`).
  `SERVE_PORT=0` binds a free port and writes it to `SERVE_PORT_FILE` (T47): tests start workers this way.
- `protocol_spec.py` defines the top-level fields and types for the socket (H282). Update it with a wire change
  and regenerate the table with `python3 tools/protocol_map.py` (it only finds events sent from `Worker` methods or
  `HANDLERS`, H521). Serve checks incoming and outgoing messages. A new ask also needs viewport/requests.gd
  (ABOUT_THE_MODEL), its reply binding in main.gd and tool_context.gd (H627).
- An op's ID keeps its op type (`IdRegistry`, session.py): amending an action into another kind (a fit redone as a
  pull) removes the old op and appends a new one with a new ID, never reuses the ID (H619).
  With `SERVE_MESSAGE_TEST=1` a mismatch stops the worker. In the app it goes to the file named by
  `SERVE_MISMATCH_LOG` and the worker continues handling messages.
- `length_input.py`: typed lengths through FreeCAD's expressions (T32, I35). `viewport/units.gd`
  `evaluate_length` ports it: after changing it, run `python3 tools/CHECK_TYPED_LENGTHS_AGAINST_FREECAD.py` and the units test.
- `object_properties.py`: the Properties panel's native feature snapshot, compound bounds and `property_edit` (T46, I36). A board others were joined into lists their sizes too (`joined_pieces`, H898): a new way of using a board up needs its link type there.
- `unique_parts.py` (T565): Properties' "Unique parts", what was done to one board alone, and a size typed there (`unique.<size>`), which lifts the edit and puts it back at its new size (`outside_edits_lifted`). A new kind of one-copy edit needs its sizes in `SIZES` and its lines in `_edit_lines`.
- `save_check.py`: self-checking saves (H281). serve.py writes down each shaped object's volume and box for a
  model's newest save (taken at the pause, while the document is still exactly the saved one: 190 ms on 200
  boards is too long for every autosave) and runs this file in its own freecadcmd at background priority
  (`taskpolicy -b`) after `SERVE_SAVE_CHECK_IDLE_S` with no message from any window and the 1-minute load
  below `SERVE_SAVE_CHECK_LOAD` of the cores. Any message stops it until the next pause; a newer save
  replaces it. A difference goes to the window as `save_check`. Tolerances: `VOLUME_TOLERANCE`, `BOX_TOLERANCE_MM`.
- `project_files.py`: Napkin Assembly's files (protocol 78). A project folder `P` keeps its working model at `P/.napkin/P.FCStd` (a normal Napkin model: journal, history and undo unchanged); after each save serve.py has it write each part as its own file under `P/parts/` and the FreeCAD Assembly `P/P.FCStd` that places them with App::Links. The journal is split between them (T410): a part file's `NapkinJournal` has the actions that shape it alone (undo floor at its end, so it opens in plain Napkin), the Assembly's `NapkinProject` the rest and the order by action ID; `restore` rebuilds a missing `.napkin` model from them. Shapes are written from the model only, never read back: a file changed outside Napkin is moved to `P/.napkin/set aside/` first. See docs/probes/2026-12-17-assembly-mode-probe.md, First build.
- `materials.py`: the wood library (T15, M03). `drawing.py`: shop drawings (not the worker: the app runs it with the python beside freecadcmd, for Qt's PDF). `journal_file.py`: reads a model's journal without FreeCAD (A44), for plain python3 and drawing.py.
- `hello` reports `PROTOCOL_VERSION` (serve.py, the only copy; the window keeps `MIN_PROTOCOL` in worker_process.gd). A job that changes a message or
  shared-file field (docs/protocol.md) adds `docs/protocol-pending/<job>.md`, one line, and never edits the number: the merge numbers it. The worker's hash (`hello`) is the MD5 of each worker .py except
  `test_*`, in name order. `viewport/worker_process.gd` computes the same.
- `shared_facts.py` defines and validates the display formats and roundings, typed-length vocabulary, polygon
  limits and geometry tolerance at import. The worker sends them in `hello` so the viewport can use the same values.
  Contracts can use scalar `shared_fact(...)` references, resolved by `op_contracts.py` without importing FreeCAD.

## How a model is built
- The .FCStd file is the model (A21). Each action becomes native features in one undo transaction (A22, A23, A54, A59):
  each board is a `PartDesign::Body` (`AllowCompound = False`) with a placed `Sketcher::SketchObject` (no
  generated-face attachment, A03) and a `PartDesign::Pad`, then `PartDesign::Pad` / `PartDesign::Pocket` features
  with readable labels (`Board N`, `Board N sketch`, `Push`, `Cut`, `Hole run`, T178/I42). Older Napkin formats are
  refused on open by `journal_file.file_format_problem` (`NapkinFormat` in Meta, A77) and left untouched.
- Back-to-back coplanar same-depth non-overlapping cuts on a `PartDesign::Body` share one `PartDesign::Pocket` and
  sketch (`Hole run`, A22b/Q18). A61 (replaces A53): a pull off a face makes a
  separate `PartDesign::Body` by default, attached to the face it came off (FlatFace `AttachmentSupport`, H506) and
  in no component; ⌥ toggles it to a `PartDesign::Pad` in the board's Body. Pulled inside a row (`copies`, A73, H665), the
  row's definition becomes an App::Part of the board and the piece at the origin, no board moved (`push.py`
  `_piece_on_every_copy`; a LinearPattern row turns into a Draft point row of the Part, `_row_of_part`), so every later
  edit of either reaches every copy; a mirror made inside such a row joins the Part too (`mirror_in_row`).
- A cut pushed to the opposite face (op `"through": true`, `SSThrough`) uses native `PartDesign::Pocket`
  `Type = ThroughAll` with `SideType = Symmetric` (I24): it stays through when the board changes.
- Blind Pockets tied to another pocket's floor derive their Length from the two profile planes and the earlier
  Pocket's Length (T59). A positive-depth stop on independently placed rectangular stock can use a native Length
  expression with the picked plane's geometry. The worker checks cycle and detach rules when the model changes.
- Fits on plain PartDesign stock use a fitted Pad with the original stock Pad and profile retained for geometric
  resolution and detach. Parallel stops can drive the fitted Pad's Length. A sloped Slice at plane uses Up to Face
  with a placed datum in the fitted Body. Butt and Fully reach still make square ends. The fit resolver retains
  geometrically selected planes, resolves dependency order, and handles pauses and detaches. Legacy fits and fits
  on already modified stock still use the existing fit feature.
- Board kinds (A22c, T12, A54, A55, A56, H317): single copies are `App::Link`s to the shared definition. One row per kind;
  `Station` means one copy in a row. Notes under the table.

| Kind | FreeCAD objects | SSRole / marks | How a station's shape is read | Where a feature goes: inside (entered row) / outside | Rulings, notes |
|---|---|---|---|---|---|
| Plain Body | One `PartDesign::Body` (Pad, Pocket features); a single copy is an `App::Link` to the shared definition | `BodyId`, `SSRole`, `RectId`, `SSMaterial`, `SSOp`, `SSGrain`, `SSHidden` | Its own solid | Features go into its Body | A22c, A54 |
| Component | `App::Part` holding member Bodies; instances are `App::Link`s; a standalone component's outside edit is a Part Cut or Fuse with a placed sketch extrusion, or a Compound with one separate Body (Option) | `SSMembers` on the holder | Member Bodies' solids | Inside: a cut reaches only the member boards intersecting the finite push (A58). Outside: a Part feature in the row frame | A53, A58 |
| LinearPattern row | A native `PartDesign::LinearPattern` inside the single source Body: `AllowCompound = True`, `TransformMode = "Whole shape"`, `Mode = Spacing` for `Nx` or `Mode = Extent` for `/N` | `SSRole = "array"`, `SSArrayKind = "linear"`; host Body `SSRole = "pattern-host"` | The viewport identifies station solids by overlap with their placed stock | Inside: cuts in the entered array insert before the LinearPattern (patterned across all copies). Outside: A57 adds a Pocket or Pad after the LinearPattern in the same Body; Option keeps its own Body in the row frame | A22c, A54, A55, A57. Along-axis bumps update `LinearPattern.Spacings` directly (zero extra objects); deleting a middle copy decrements `Occurrences` and merges the two adjacent gaps in `Spacings`; Make Unique does the same merge and places a cloned standalone `PartDesign::Body` at the vacated location |
| Draft Ortho row | **Draft Ortho Link Array** of a multi-Body `App::Part` (a component, or a group the moment it's repeated: `assembly.py repeatable`) (or of already-linked component instances): `ExpandArray = False`, `AlwaysSyncPlacement = True` | `SSMembers`; adapters `ArrayMember` / `ArrayAssembly` (`model.py`) | Placed member solids; adapters expose stable `BodyId`s | Outside sketches stay and drive Part features over the Draft row; placement expressions keep tools and pieces in the row frame | Converts to a Draft Point row on an off-axis move |
| Draft Point row | **Draft Point Link Array**: `Base` = hidden Body; Draft Points in a `Stations` `Part::Compound` (not `App::DocumentObjectGroup`: `Draft.make_point_array(use_link=True)` requires a Shape-bearing container); unmoved/nudged points are driven by an upstream `App::VarSet` `SSSpacing` property `IntervalX` (avoids a cyclic DAG with the station points' expressions); a dislocated point keeps plain `X/Y/Z` and leaves a dashed ghost in `empty_slots` | `SSArrayKind = "point"` | Station points, placed as above | Conversion retains the outside sketches and uses them in Part features over the Draft row | A47, A55. Made on the first off-axis move (along either of the other two axes) of a linear row |
| Polar rows | A board: `PartDesign::PolarPattern` in its Body (`polar`); a component or overlapping copies: a Draft polar Link array (`polar_link`) | `SSArrayKind`, `SSMembers`, `SSStepAngle` | `polar_slot_angle` from FreeCAD's own properties | As the table's LinearPattern and Draft rows. An outside cut or pull on a PolarPattern copy goes after the pattern and affects the picked solid | H371, H503, H516. Deleting or making unique a PolarPattern copy can switch it from `Extent` to `Spacing` and merge the two angles in `Spacings` (`_lay_out_polar_row`); a Draft array keeps the slot empty. When the first board goes, the row turns to stand at the next copy (`_hand_on_polar_row`) |
| Mirror | A whole placed Body is the input to Part Mirroring; component instances and Bodies mirrored across a placed App Part boundary use a Part Compound wrapper with the world-placed link (A26) | A mirrored copy and its original form a mirror group: an assembly with `SSKind = "mirror"`, op `"group"` (T26, A11b); `mirror_plane` goes out in bodies.json | `mirror_source()` is the original board, `mirror_plane()` the world plane | `move_assembly` moves each real board once and shifts each mirror's Base to keep it with the rest; Rotate turns each mirror's plane with it (`turn_mirror_plane`). An edit from outside stacks on the side picked (`outside.py`; on the mirrored side its cutter is made on the original and reflected live, `reflected_tool`), one from inside goes on the original, so on both. Make unique replaces the mirror with a Body whose features are mirrored (`flip.py`, `_clone_mirror_image`); its ties, fits and trims become plain sizes | A11b, A26, T26, I28 |
| Outside stack | PartDesign features added after a LinearPattern (A57) or a feature stack beside the row (A52) | | | An outside cut on a repeated component happens once and stays in the row frame; one that extends along a row stops at the picked station; if a single cutter would also remove material from an overlapping station within that depth, the op is rejected | A52, A57, A58 |
| Loose copies | A row, one of its boards, a copy of one, a mirrored copy, part of a group or a group holding a row, copied ×N: `App::Link`s with no array over them, one group per copy (`finish_assembly_copies`) | `SSArray` empty | As a single copy | As a single copy | There is no array of arrays; the number and spacing can't be typed |

Notes under the table:
- A58 / I103: `push_pull` takes `reach?: string[]` (protocol 52); every group cuts as one, reaching every board in `reach`
  that the finite push intersects (nested groups and cross-group selections included), with one whole-profile
  SubShapeBinder from a shared sketch and one Pocket per affected PartDesign Body in one undo transaction. Outside edits still use A52's feature
  stack, so a cut from outside a copied group or row happens once and stays on that instance; loose linked copies have no
  outside (edits change their shared definition).
- A copy of a board in a one-Body row (H872): the Body is the whole row, so the link's `LinkedObject` is the step the
  pattern repeats (`LinearPattern.BaseFeature`, with `LinkTransform`) and `SSCopyOf` is the Body. Ask
  `board_kinds.repeated_by(link)` what a link is a copy of, never `LinkedObject`, and aim one with `point_link`.
  `refresh_row_copies` re-aims them after every action and as a file opens (older files link to the whole row, which shows
  extra boards in FreeCAD).
- `ArrayMember` / `ArrayAssembly` adapters (`model.py`) expose stable `BodyId`s from `SSMembers` through pick, move,
  detach, Make Unique, hide, delete and original promotion.
- `export.write_step()` exports evaluated world-space solids so STEP keeps every array member at its world bounds (H314).
- All Napkin state lives on those objects (`BodyId`, `SSRole`, `RectId`, `SSMaterial`, `SSOp`, `SSGrain`, `SSHidden`).
- Assemblies (T20) are App::DocumentObjectGroup (`SSRole` = `assembly`, `AssemblyId`) until they're repeated, not App::Part: a group
  doesn't move its members' frames, so mirrors and links that reach in or out keep working (an App::Part
  container breaks them: "out of the allowed scope"). Moving an assembly moves each member (and its arrays). A row in a group
  is there by its host (`assembly_of(row_host(row))`), its boards aren't. `ungroup` takes boards out one by one, or with `apart`
  a group one level, leaving a pair, row or group in it whole (H878).
- Hidden boards (T28, I37): op `hide` sets `SSHidden`. FreeCAD's undo doesn't take `Visibility` back (it isn't in
  FreeCAD's transactions), so no op sets a board's Visibility: `show_as_hidden()` works it out after every sync.
- Delete (T34/I46): one `delete` op for all selected BodyIds. A deleted board leaves the document with every object only it used (`remove_unneeded`: features, an unused definition, a mirror's placed input, an emptied array); one a surviving link, mirror or array still builds from stays as an invisible `SSRole=deleted` object (excluded by `bodies()`) until that goes too. Shared definitions keep editable native features; their BodyId follows a survivor. Deleting an array source promotes a surviving member, updating holders' SSSource without moving or redistributing the others. Selection moves use `move_members` to resolve shared array/mirror sources once per transaction; selected copies detach first inside an entered row.
- Wood: `materials.py` has Wood Handbook numbers and ambientCG CC0 textures (`materials/textures`, `<key>_end.jpg`
  end grain). The worker installs it as FreeCAD cards in
  `~/Library/Application Support/FreeCAD/v1-1/Material/Napkin/` on first use and puts the card on the board's
  current solid (`ShapeMaterial`; `set_tip` carries it to each new solid). `SSGrain` (board frame, zero = longest
  edge) and the across-the-width direction go out in bodies.json; `materials.json` is the paint list.
- Faces are referenced by geometry `{body, normal, point}`, never by face numbers (A03); edges by two points on them
  `{body, a, b}` (`fillet.py fillet_edges`, found again in the board's current solid at every apply). Model space is Z-up mm.

## Sync, undo, saving
- `sync(ops)` is AGENTS.md's (A23). FreeCAD's
  command-line program keeps only 20 undo steps; further back, Session rebuilds (T10). It opens the newest
  in-memory autosave whose ops are a prefix of the target at or above the undo floor, then replays the suffix
  (T205). Session keeps up to three copies and 16 MiB of saved bytes per model, read from the atomic save (FreeCAD's
  own bytes, before Napkin's additions). Outside reload, keeping Napkin's version, switching away from a model, and
  replacing or closing its session discard the copies. Each save also keeps up to two earlier points in the same
  history (ops and statuses a prefix, at or above the floor): the newest, and an anchor at most `ANCHOR_GAP` ops
  behind it. They go inside the file as `NapkinCheckpoint.FCStd`, a stored zip of `<ops>.zip` deltas: each delta holds
  a manifest (member name and hash) and only the members that differ from the file's own, and the journal's
  `checkpoints` names each by ops and manifest hash. Reopening rebuilds them and offers them as the oldest copies, so
  an undo after opening needn't replay from empty (H468). A delta that would hold most of the shapes again (FreeCAD rewrites
  a shape it reloaded with other bytes) isn't written. A missing, damaged or changed member offers none; a file FreeCAD
  changed offers none.
- A Trim or Subtract by several pieces is one `solid` op per piece in one undo group (the sync's `groups`), and is refused
  whole (H873): `Session._apply_all` takes back the ones already made and marks them failed with the refused one's reason.
  Only `solid` ops; in any other group the ops that work stay.
- After each action: `bodies.json` plus `meshes/<board>-<key>.bin` for boards whose shape changed (A29).
- Autosave is atomic, after `IDLE_SAVE_S` seconds idle, one file per model (A44: `<model>.saving.FCStd` renamed atomically over
  `<model>.FCStd`; nothing is written beside the model; a leftover `.saving.FCStd` is removed on open). `doc.Meta["NapkinJournal"]` holds the one op list and its results (A45), and (format 0.2, H431) the model history tree beside it (the window's `viewport/model_history_tree.gd` mirrors it), which the worker alone records from the syncs (`journal_file.record_sync`, `Session.tree`): what a sync takes back stays a branch, `oplog.removed` and failed ops go, a same-ID op with a new payload replaces its node's op (U08); a FreeCAD edit moves the whole tree to `archived`. The other Meta keys are
  `NapkinFormat` (integer `FILE_FORMAT`, raised on a breaking file change, A77), `NapkinRev`, `NapkinUnits`, and `NapkinSaveSha256` (hash of `Document.xml`'s stored bytes with hash values blanked
  plus every non-extra zip member's size and CRC32, excluding `GuiDocument.xml`, `NapkinFloor.FCStd`,
  `NapkinCheckpoint.FCStd`, and `NapkinBranches/`). Each save adds FreeCAD's view part
  (`GuiDocument.xml`, `_build_gui_document`): without it FreeCAD
  opens the model with everything hidden. A model with no camera of its own gets an isometric orthographic one framing
  the shown boards (`fit_all_camera`, `visible_box`, H306). The fit reads evaluated feature shapes and instance
  placements. Asking `Part.getShape` to resolve a link on the save path can change FreeCAD's undo history.
  A camera FreeCAD saved is kept (ours carries `napkin="1"` and is refitted on every save). A landed save sends
  `{"cmd": "saved", "rev"}` (Q22).
- Opening a file checks `NapkinFormat` in Meta first (`journal_file.file_format_problem`, A77): another Napkin format
  (or Napkin/ShopSketch Meta without `NapkinFormat`, or a legacy sidecar) is refused in one sentence before anything is
  read or removed; a plain FreeCAD file with no Napkin Meta opens normally. Otherwise opening adopts the embedded journal (A44). The
  worker watches the open model's file; FreeCAD's save is reloaded with the wave, or kept beside ours (A36, T64); the
  journal keeps the undo floor, and Napkin's unsaved actions FreeCAD's save lacked become a branch of the history tree off where FreeCAD's version began (H640, A72; no question). Setting the floor from FreeCAD's change also captures the floor
  snapshot in memory and embeds it as `NapkinFloor.FCStd` inside the `.FCStd` zip on save (A38). When no autosave
  fits, a rebuild starts from the floor copy if there is an undo floor, or from an empty document otherwise.

## FreeCAD rules (learned the hard way)
- New FreeCAD properties go on objects when they are created: adding them inside an undo transaction isn't
  reliably undone.
- Removing objects inside a transaction: remove what others depend on first, its dependents after. The other way
  round, undo brings them back without their expression links (`deletion.py remove_unneeded`, 1.1.4).
- Launch `freecadcmd` through the app, test runners, or named tools, always with isolated `-u` and `-s` config paths.
- `freecadcmd` puts its `-u` and `-s` flags and their values before the script in `sys.argv`. Pass application paths through environment variables.
- `freecadcmd` sets a top-level script's `__name__` to its filename stem, so an `if __name__ == "__main__"` guard will skip it.
- Do not name a `freecadcmd` script `inspect.py` (or another already-loaded Python stdlib module): `freecadcmd` imports top-level scripts by stem, so `inspect.py` shadows Python's `inspect` and silently does nothing with exit 0 (H647).
- `freecadcmd` ignores `sitecustomize.py` on `PYTHONPATH`. Trace child processes with the `FREECAD` wrapper in `tools/line_trace.py`, which `worker/test_link.py` honours.
- When a script raises, `freecadcmd` runs it a second time: a crashed test shows every check twice, and the second
  pass trips over the first one's files. Read the first error.
- Plans in FreeCAD (I106) keeps native pages in the model. KeepUpdated is off in the worker (turning it on redraws the page), written on into the saved Document.xml (H811), and on when the startup macro opens the page. Rebuilds preserve native drawing property streams. A native outside save is stored in the file as a restorable history branch. Page-only edits also update the current drawing graph.
- Removing a TechDraw page also removes its views and template (1.1.4); removing an already-deleted object then
  crashes FreeCAD with a bus error (the worker just dies). Remove by name, views first, and check
  `doc.getObject(name)` before each removal (`remove_drawing_pages`).
- Draft makes objects in the *active* document: call `App.setActiveDocument(self.doc.Name)` first.
- Combined merges must be Part::MultiFuse: a Part::Fuse whose tool is a compound of overlapping pieces counts the
  overlap twice. A Part::Cut with a compound tool is right even when cutters overlap. A Part::Common with a compound whose
  solids overlap, or meet over part of a face, comes out empty and says it is valid (probes/H796-touching-pieces).
- A cut or join between two solids turned about one axis (a cove round a leg) now and then does nothing and says it is
  valid, when their seams fall badly. Revolve checks each with `spin_took` and makes a wrong one again with the turn
  started on the far side (`settle_spin`, probes/H847-turned-seams).
- A cut, join or common with a ball finds nothing, or a wild solid, when one of the ball's poles is within about a
  millimetre of a curved face (H871, probes/H871-ball-poles). `boolean_check.settle_boolean` checks a boolean by points on
  its inputs' skins and leans the ball's half circle in its sketch (`tilt_ball`, constraint `Poles`) until it is right; a new
  way of making a boolean calls it after its recompute. Don't judge by volume: a big ball's own is off by more than a small
  cut. Nor by `isInside`'s tolerance, which isn't a distance.
- A Revolution spun round a drawn line (`Edge2`) loses it when the sketch's Geometry is written again; a construction
  line (`Axis0`) stays.
- To read one copy of a row that has outside edits, use `_solid_station` (solid_tools.py): the copy's stock with the row's
  cuts made on it. Picking its solid out of the edited row fails when a neighbour touches it, and when it leaves the row.
- A dress-up whose edge is gone keeps it in Base as `?EdgeN` (1.1's element map): strip the `?` before
  `getElement`, and treat it as lost.
- `doc.commitTransaction` / `abortTransaction` close App's active transaction only if the document recorded a
  change; a refused op leaves it open and the next undo lands in it. Close both (`Session._close_transaction`).
- A fillet's rounded corner has degenerated edges (`edge.Degenerated`: a point, no 3D curve); `discretize()` on one
  makes up points far from the solid. Skip them when sampling a solid's edges (`export._mesh_bytes`, H647).
- `Part.sortEdges` remakes an edge that runs against the chain, without the corner it shared with its neighbour. Where a
  line and an arc meet a hair apart, `Part.Wire` then stops there and isn't closed. Join a face's own edges by their shared
  corners instead (`revolve._rings`, probes/H874-leg-outline).
- In a Sketch, make an arc as a counter-clockwise `Part.ArcOfCircle`. One made with `Part.Arc` through clockwise
  points is twisted by the solver's Coincident constraints: a stopped fillet of radius 10 came out 13.93 (H725).
- FreeCAD 1.1.4 is installed; don't work around bugs that 1.1.4 no longer has.
- In FreeCAD 1.1.4, a `PartDesign::Hole`'s `ModelThread` unlocks as soon as `ThreadType != 'None'`, even when `Threaded` is still `False`; setting `ModelThread` before `Threaded` is a silent no-op (H737).
- `move_snap_ties` only acts on boards that have the `SSTies` property (added on creation since H699); older or hand-built fixtures without `SSTies` silently skip ties (H752).
- FreeCAD child processes must exit with their parent and leave with `os._exit` once done, so Qt/Coin teardown doesn't hang or crash (H527).

## Tests
- `tools/TEST_WITHOUT_THE_APP.sh` finds every `worker/test_*.py` and runs it with freecadcmd, unless one of its first five
  lines says `runner: python3` (tests that start freecadcmd themselves, like the serve and length-protocol tests) or
  `runner: none` (helpers: `test_load.py`, `test_native_common.py`, `test_link.py`). Each prints `<NAME> TESTS: N passed, M failed`;
  one that prints none fails. A new test file needs no other edit; its docstring says what it covers.
  `tools/TEST_WITHOUT_THE_APP.sh --list` shows what's found. Use `TESTDIR=<dir>` to choose where outputs go.
- `test_bugs_we_met.py` (H854, P118): one small check for every bug we've met, all in one FreeCAD, each in its own
  Session. The fast test and every merge by day run it, with the `worker/test_*.py` and scenario models the change itself
  added or changed; the rest runs at night or with `--full`. A bug fix adds its check there (its docstring says how).
- `test_undo_untouched.py` checks that save, export, `_build_gui_document`, `write_views`, and
  `object_properties.inspect` leave FreeCAD's undo history and object state untouched.
- `mutate.py` calls `test_inventory.refresh_missing()`, so new `worker/test_*.py` files are picked up automatically.
- Composites distill older files' checks under the same names (T194-T196). All eleven older files (`test_serve.py`,
  `test_outside_save.py`, `test_length_protocol.py` in H277, and `test_model_units.py`, `test_arrays.py`,
  `test_cut_ties.py`, `test_generations.py`, `test_branch_ids.py`, `test_plane_fit.py`, `test_drawing_moves.py`,
  `test_floor_copy.py` in H276) are retired, and their checks live in `test_link_composite.py`,
  `scenario/99_edit_composite.py`, `scenario/99_cut_ties.py`, `scenario/99_fit_composite.py`, and
  `scenario/99_fit_floor.py` (H249).
- `test_drawing_sheet.py` (T278) checks drawing.py and materials.py with plain python3 in under a second: one model
  run through every exit, with stand-ins for CairoSVG and Qt, against `tests/golden/` (`--update-golden` after an
  intended change), plus runs for each paper (`--paper=letter|tabloid|a4|a3`, Letter by default; the viewport passes
  the one picked under Export) and the scale ladder (D04). It retired `test_drawing_ids.py`; `test_drawing.py`
  still covers the FreeCAD side end to end.
- `test_link.py` (`runner: none`) holds the shared worker-link and P42 failure-path helpers for worker tests:
  `start_worker` / `Worker` (`kill`, `restart`, `stop`), `Window` (`send`, `ask`, `wait`, `drop`), `fresh_model`,
  `board_ops`, `sync`, `freecad_save`, `Checks`, and the restoring context managers `read_only`, `unreadable`, and
  `missing`.
- Tests run with clean FreeCAD config files (`-u`/`-s`, H208): a fixture that depends on a FreeCAD preference (backups,
  units) sets it itself, and a test that starts freecadcmd does it through `test_link.py` or the test scripts.
- The T48 scenario (`test_scenario.py`): one busy fixture model from `tests/scenario_fixture.json`, each step checked
  and undone back to the fixture, then cumulative stories that must equal fresh builds and reopened files. A new
  worker behaviour: add a numbered `scenario/NN_feature.py` with `run(ctx)` first; the thin runner discovers these
  in lexical order. `scenario/context.py` owns the fixture/session and checks; shared story ops go in `ctx.actions`.
  Declare `requires = ("NN_earlier.py",)` when consuming earlier ops; missing or out-of-order prerequisites fail
  before the fixture opens. The full scenario run discovers new files automatically. In FreeCAD, pass script
  flags after `--`: `--lane K/N` to run one lane,
  `--models NAME ...` to run those scenario models (separate words: FreeCAD quits on any argument over 255 characters), `--deep` to also save, reopen and rebuild after each step, and `--update-cost` on a full single run to
  refresh `tests/scenario_cost.json` (level 1 records `seconds`, `--deep` records `deep_seconds`; lanes are planned from
  each unchanged model's timing). Whenever every model runs, `tools/featuretest.sh` splits the scenario into
  `SCENARIO_FULL_LANES` lanes (default twice `FEATURE_JOBS`) and starts them first. A model deep-checks each kind of step
  once (`op_shape`: op types, fields, flags and behaviour words; a step that only changes values gets the step
  invariants only) and reuses its earlier fresh build and reload of an identical op list and state. The night run enables deep checks (`NAPKIN_SCENARIO_DEEP=1`) for every model; the full gate
  enables them only when a save/undo path file (`DEEP_SCENARIO_FILES` in `tools/test_scope.py`) changes (P116).
  Every `Session.sync` a model makes (in `step()` or directly, in any session) is a step, checked by
  `Scenario.model` in `scenario/context.py`: valid solids, positive finite volume, materials, unit grain, op status,
  group members, and unnamed boards keeping their IDs and snapshots. Passes are summarized by model; failures name
  the step and invariant. A sync meant to change boards its ops don't name (mirror partners, linked or row copies,
  fit followers) says which: `step(..., affects={"right"})` or `with ctx.affects("right"): s.sync(ops)`.
  A model that counts calls ignores the checker's own rebuilds (`ctx.unchecked`).
  `Session.save(outdir)` writes to the session's own path; a save-and-reopen test uses `Session(tmp, fresh=True)`.
- `test_actions_on_awkward_models.py` (H836): every action (`RECIPES`, made from the board's own solid) on every awkward
  model (`MODELS`), and each FreeCAD edit (`test_freecad_edits.EDITS`) through a reload, a merge and a real worker, against rules that
  always hold; a new op type fails there until it has a recipe line. By day it runs only when it changed itself: the actions whose `op_` file changed go first,
  within `CROSSING_BUDGET_S`; `GATE_FULL=1` runs them all.
- Tests import names explicitly from their owning modules after putting this folder on `sys.path`;
  `import test_load` configures the FreeCAD test runtime without re-exporting worker names.
