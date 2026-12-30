extends RefCounted
## What a tool may use (T88, docs/specs/T88-tool-interface.md): one ToolContext, built once by main.gd and handed
## to every tool by `setup_context(ctx)`. It has seven named capabilities, each a small adapter that keeps its
## owner private and answers with snapshots (copies a tool may change freely):
##
## Seven capabilities: `pick`, `model`, `selection`, `document`, `view`, `ui`, `paint`. Never leaks Main, controllers,
## nodes, materials or cache maps (allowlist in `test_tool_context.gd`). Tools format `vcb_value` only through
## `ui.format_length(mm)`; `document.is_last(id)` guards in-place amendments.
## Entry points: pick.*, model.*, selection.*, document.*, view.*, ui.*, paint.*.
##   pick       inference.gd: what's under the cursor, snaps, axis and plane moves, camera rays and projection
##   model      presenter.gd: boards' triangles, feature edges and names, faces' triangles and edges, profiles
##              (rectangles, circles, polygons), stock frames, cuts
##   selection  selection.gd: the selection, context, assemblies, what a board stands for
##   document   document.gd: new ids, op snapshots, is_last, append, remove, sync
##   view       presenter / main.gd: previews, the snap marker, guides, the selection box, face highlight,
##              see-through lines, registering profiles, presenting committed draft pieces and their wave
##   ui         the measurements box, the active tool, hint, tooltip, status, the New board option, the pick list
##   paint      the wood the Paint tool puts on, and painting
## No adapter gives out Main, a controller, a scene node, a shared material or a live cache map (test_tool_context.gd
## checks each adapter's public members against an allowlist). Owners are passed in once, in `_init`; a part left
## out is null (the headless tests build contexts with stand-ins).

var pick: PickCapability
var model: ModelCapability
var selection: SelectionCapability
var document: DocumentCapability
var view: ViewCapability
var ui: UiCapability
var paint: PaintCapability
var draw_plane: RefCounted    # the drawing tools' one plane (draw_plane.gd), made by the first of them (I166)


func _init(parts := {}) -> void:
	"""parts: infer, pres, profiles, cuts, guides, drafts, sel, doc, measure (owner objects); cursor, show_marker, hide_marker,
	tri_mesh, line_mesh, refresh_tip, clear_rejection, show_rejection, refresh_hint, show_status, tool_active, new_board,
	pick_list (Callables); appearance (wood/paint owner);
	overlay, overlay_lines (nodes); materials (style -> Material). Anything missing is null / a no-op."""
	pick = PickCapability.new(parts)
	model = ModelCapability.new(parts)
	selection = SelectionCapability.new(parts)
	document = DocumentCapability.new(parts)
	view = ViewCapability.new(parts)
	ui = UiCapability.new(parts)
	paint = PaintCapability.new(parts)


const Geo := preload("res://tool_geometry.gd")
const RoundFace := preload("res://round_face.gd")
const Inference := preload("res://inference.gd")
const Units := preload("res://units.gd")
const Document := preload("res://document.gd")
const Profiles := preload("res://profiles.gd")
const SelectionView := preload("res://selection_view.gd")


class _Capability extends RefCounted:
	static func _call(f, args := []) -> Variant:
		"""A bound Callable from main.gd, or nothing when a stand-in context left it out."""
		return f.callv(args) if f is Callable and f.is_valid() else null


# ---------------------------------------------------------------- picking and snapping (inference.gd)
class PickCapability extends _Capability:
	var _round := RoundFace.new()
	var _infer
	var _pres
	var _cursor

	func _init(parts: Dictionary) -> void:
		_infer = parts.get("infer")
		_pres = parts.get("pres")
		_cursor = parts.get("cursor")

	func hit(screen: Vector2) -> Dictionary:
		"""What's under the cursor: inference.gd pick (same keys; a profile wins over the face it lies on)."""
		return _infer.pick(screen)

	func hit_board(screen: Vector2) -> Dictionary:
		return _infer.pick_board(screen) if _infer.has_method("pick_board") else hit(screen)

	func board_edge(screen: Vector2, body: String) -> Dictionary:
		"""Closest visible feature segment of this board within the live on-edge snap radius."""
		var segments: PackedVector3Array = _pres.body_edges.get(body, PackedVector3Array())
		var distance := Inference.edge_px
		var best := {}
		for i in range(0, segments.size(), 2):
			var a := segments[i]
			var b := segments[i + 1]
			var start := project(a)
			var finish := project(b)
			if start.behind or finish.behind: continue
			var closest := Geometry2D.get_closest_point_to_segment(screen, start.screen, finish.screen)
			var gap := screen.distance_to(closest)
			if gap >= distance: continue
			var pointer := ray(closest)
			var near := Inference.closest_on_segment_to_ray(a, b, pointer.origin, pointer.direction)
			if not _infer._visible(near): continue
			distance = gap
			# Order the endpoints consistently even if FreeCAD exports the segment reversed.
			if b < a:
				var swap := a
				a = b
				b = swap
			best = {"body": body, "a": a, "b": b}
		return best

	func drawing_hit(screen: Vector2, hit: Dictionary) -> Dictionary:
		return _infer.drawing_hit(screen, hit) if _infer.has_method("drawing_hit") else {}

	func snap(p: Dictionary, screen: Vector2) -> Dictionary:
		"""A point snapped by inference on the picked plane. Returns the answer; the
		dictionary passed in is left as it was."""
		return _infer.snap(p.duplicate(true), screen)

	func snap_point(screen: Vector2) -> Dictionary:
		"""A tool's first click that takes hold of a point: `snap(hit(screen))`, a ball's top, bottom and centre too (H861)."""
		return _infer.snap_point(screen)

	func round_end(screen: Vector2) -> Dictionary:
		"""The middle of a round end under the pointer, seen from any side, as `snap_point` answers, or {} (H876)."""
		return _infer.round_end(screen)

	func edge_or_point(screen: Vector2) -> Dictionary:
		"""`snap_point`, but a press just outside a board takes the edge or corner beside it, not the ground behind (H879)."""
		return _infer.edge_or_point(screen)

	func draw_start(screen: Vector2) -> Dictionary:
		"""Where a flat drawing's first click would go, and on what plane: `snap(hit(screen))`, except on a curved face,
		where it is the true surface's point and normal (the plane touching it there, H806), put on the face's grid.
		`curved` and `touch` {point, normal} mark that; a face that can't take a drawing answers {hit: false, refused}."""
		var raw := hit(screen)
		var p := snap(raw, screen)
		var body: String = raw.get("body", "")
		if not raw.get("hit", false) or raw.get("rect", "") != "" or body == "" or _pres == null: return p
		var tris := PackedVector3Array(_pres.body_tris.get(body, PackedVector3Array()))
		var edges := PackedVector3Array(_pres.body_edges.get(body, PackedVector3Array()))
		var n := Geo.clean_normal(Vector3(raw["normal"]))
		var runs: PackedInt32Array = _pres.mesh_runs(body)[0]
		var tri: int = raw.get("tri", -1)
		if not _round.curved(tris, edges, runs, [raw["point"]], n, tri): return p
		var frame: Dictionary = _pres.face_grid_for(body, raw["point"], n)
		var why: String = _pres.draw_refusal(body, raw["point"])
		if why != "": return {"hit": false, "refused": why}
		var round_pick := _round.pick(tris, edges, runs, raw["point"], n, tri) if frame.is_empty() else {}
		var at := {"hit": true, "body": body, "rect": "", "snap": "on face", "curved": true,
			"point": round_pick.get("point", raw["point"]), "normal": round_pick.get("normal", n)}
		if not frame.is_empty():
			# A corner or edge under the cursor keeps its snap; anywhere else goes on the face's grid.
			var snapped: bool = p.get("body", "") == body and p.get("snap", "") in ["endpoint", "midpoint", "on edge"]
			var st: Vector3 = _infer.curved_st(frame, p["point"] if snapped else raw["point"])
			at["point"] = p["point"] if snapped else _infer.curved_point(frame, st.x, st.y)
			at["normal"] = _infer.curved_normal(frame, st.x, n)
			if snapped: at["snap"] = p["snap"]
			else: at = _infer.on_curved_grid(at, frame)
		at["touch"] = {"point": at["point"], "normal": at["normal"]}
		return at

	func seat_start(screen: Vector2) -> Dictionary:
		"""Where a ball put down here sits (H861): `draw_start`, but on another ball its top is caught first, and a curved face
		that can't take a flat drawing still takes a ball. `curved` says the surface curves there."""
		var on_ball: Dictionary = _infer.seat_on_ball(screen)
		if not on_ball.is_empty(): return on_ball.merged({"curved": true})
		var p := draw_start(screen)
		if not p.has("refused"): return p
		var raw := hit(screen)
		return {"hit": true, "point": raw["point"], "normal": raw["normal"], "body": raw["body"], "rect": "", "snap": "on face", "curved": true}

	func drawn_end(screen: Vector2) -> Dictionary:
		"""The end of a drawn line, arc or curve under the pointer, in any plane: {point, id}, or {} (H884)."""
		return _infer.drawn_end(screen) if _infer.has_method("drawn_end") else {}

	func on_grid(p: Dictionary) -> Dictionary:
		"""A point on a plane put on the grid along it (unchanged while grid snap is off). p is left as it was."""
		return _infer.on_grid(p.duplicate(true))

	func curved_grid(p: Dictionary, body: String) -> Dictionary:
		"""A point {point, normal} on a curved face of `body` put on that face's grid, measured on the wood (H627); p comes
		back as it was while the worker's frame for the face hasn't arrived, grid snap is off or the face isn't ruled."""
		return _infer.on_curved_grid(p.duplicate(true), _pres.face_grid_for(body, p["point"], p["normal"]))

	func point(screen: Vector2, exclude: String, plane := {}, with_rects := false, not_on := {}) -> Dictionary:
		return _infer.point(screen, exclude, plane, with_rects, not_on)

	func free_point(screen: Vector2, exclude: String) -> Dictionary: return _infer.free_point(screen, exclude)
	func free_plane(anchor: Vector3, current: int) -> int: return _infer.free_plane(anchor, current)
	func faces_you(screen: Vector2, normal: Vector3) -> bool: return _infer.faces_you(screen, normal)
	func axis(screen: Vector2, anchor: Vector3, axes: Array, current: int, free_move := false) -> int:
		return _infer.axis(screen, anchor, axes, current, free_move)

	func axis_dest(screen: Vector2, ref: Vector3, ax: int, exclude := "") -> Variant:
		return _infer.axis_dest(screen, ref, ax, exclude)

	func plane_dest(screen: Vector2, ref: Vector3, n: Vector3) -> Variant:
		return _infer.plane_dest(screen, ref, n)

	func ray(screen: Vector2) -> Dictionary:
		"""{origin (mm), direction} of the camera ray through a screen point, in model space."""
		return _infer.ray(screen)

	func visible(p: Vector3) -> bool:
		"""No board between the camera and this model point."""
		return _infer._visible(p)

	func project(p: Vector3) -> Dictionary:
		"""{screen, behind} for a model point."""
		return _infer.project(p)

	func cursor() -> Vector2:
		"""Where the cursor is (in test mode, the simulated cursor)."""
		var c = _call(_cursor)
		return c if c is Vector2 else Vector2.ZERO

	func grid_enabled() -> bool:
		return bool(_infer.grid_enabled.call())

	func grid_step() -> float:
		return Inference.grid

	func catch_along(t: float, at: Vector3) -> float:
		"""A distance travelled put on a multiple of the grid step when it's near one on screen (I112)."""
		return _infer.catch_along(t, at)

	func centre_line(screen: Vector2) -> Dictionary:
		"""The dotted centre line shown under the pointer (H864): {body, object}, or {}."""
		return _pres.centre_lines.at(screen).duplicate() if _pres != null and _pres.get("centre_lines") != null else {}

	func snap_radius() -> float:
		return Inference.snap_px

	func snapping_off() -> bool:
		"""The "no snapping" key is held."""
		return bool(_infer.snap_held.call())


# ---------------------------------------------------------------- model reads (presenter.gd)
class ModelCapability extends _Capability:
	var _pres
	var _doc
	var _profiles
	var _cuts
	var _round := RoundFace.new()

	func _init(parts: Dictionary) -> void:
		_pres = parts.get("pres")
		_doc = parts.get("doc")
		_profiles = parts.get("profiles")
		_cuts = parts.get("cuts")

	func body_ids() -> Array:
		return _pres.body_tris.keys()

	func has_body(id: String) -> bool:
		return _pres.body_tris.has(id)

	func triangles(id: String) -> PackedVector3Array:
		return PackedVector3Array(_pres.body_tris.get(id, PackedVector3Array()))

	func face_at(body: String, normal: Vector3, point: Vector3, tri := -1) -> Dictionary:
		"""Resolve a surface hit to a geometric face reference with an interior anchor. Pass the `tri` of a hit that
		hasn't been snapped: it finds the face without a search."""
		return _pres.selection_view.face_at(body, normal, point, tri)

	func adjacent_faces(part: Dictionary) -> Array:
		"""References to the faces touching an edge or sharing an edge with a face."""
		return _pres.selection_view.adjacent_faces(part)

	func board_name(id: String) -> String:
		"""What a board is called ("Cylinder 3", or what was typed)."""
		return _doc.board_name(id)

	func edges(id: String) -> PackedVector3Array:
		"""A board's exact feature edges (FreeCAD's, as pairs of model-mm endpoints; a curve comes in pieces)."""
		return PackedVector3Array(_pres.body_edges.get(id, PackedVector3Array()))

	func fillets(id: String) -> Array:
		"""Live fillet and chamfer edges reported by FreeCAD for this board (H393)."""
		return _cuts.body_fillets.get(id, []).duplicate(true)

	func face_triangles(face: Dictionary) -> PackedVector3Array:
		"""The triangles of the face a {body, normal, point} reference names (empty if it isn't there); a curved face
		whole when FreeCAD's faces are known (T282)."""
		var regions = _pres.face_regions(face.body)
		var index: int = regions.find(face.normal, face.point)
		return PackedVector3Array() if index == -1 else PackedVector3Array(regions.faces[index].tris)

	func face_edges(face: Dictionary) -> PackedVector3Array:
		"""The feature edges bounding a face (pairs of endpoints, holes included)."""
		var regions = _pres.face_regions(face.body)
		var index: int = regions.find(face.normal, face.point)
		var out := PackedVector3Array()
		if index == -1: return out
		if regions.exact and not regions.runs.is_empty():
			for edge in regions.edges_of(index): out.append_array(regions.runs[edge])
			return out
		var bounds: Array = regions.edges_round(index).keys().map(func(key): return regions.segments[key])
		var segments: PackedVector3Array = _pres.body_edges.get(face.body, PackedVector3Array())
		for i in range(0, segments.size(), 2):
			var mid := (segments[i] + segments[i + 1]) * 0.5
			for b in bounds:
				if mid.distance_to(Geometry3D.get_closest_point_to_segment(mid, b[0], b[1])) < 0.01:
					out.append_array([segments[i], segments[i + 1]])
					break
		return out

	func edge_segments(edge: Dictionary) -> PackedVector3Array:
		"""All of the FreeCAD edge a {body, a, b} reference lies on, as segments (a whole circle or arc, T282); just
		[a, b] when the board's edges aren't known (a draft)."""
		return _pres.selection_view.edge_segments(edge)

	func whole_edge(edge: Dictionary) -> Dictionary:
		"""The same reference wherever on a FreeCAD edge it was picked (T282): its first segment, ends ordered."""
		return _pres.selection_view.whole_edge(edge)

	func face_runs(id: String) -> PackedInt32Array:
		"""How many triangles of `triangles(id)` each FreeCAD face has, in order; empty for a draft."""
		return _pres.mesh_runs(id)[0]

	func on_curve(id: String) -> bool:
		"""Whether the drawing `id` lies on the plane touching a curved face of its board (H806): it pulls in or out of
		that board, never off as a separate piece."""
		var drawn: Dictionary = _profiles.rects.get(id, {})
		var points: PackedVector3Array = drawn.get("pts", PackedVector3Array())
		if points.is_empty(): points = drawn.get("tris", PackedVector3Array())
		return touches_curve(drawn.get("on", ""), points, drawn.get("n", Vector3.UP))

	func touches_curve(body: String, outline: PackedVector3Array, n: Vector3) -> bool:
		"""Whether a flat outline touches a curved face of `body`, at a corner or its middle (H806)."""
		if outline.is_empty() or not _pres.body_tris.has(body): return false
		var points := outline.duplicate()
		var middle := Vector3.ZERO
		for p in outline: middle += p / outline.size()
		points.append(middle)
		return _round.curved(triangles(body), edges(body), face_runs(body), points, n)

	func profile(id: String) -> Dictionary:
		"""A drawn rectangle, circle or polygon: {tris, n, on, pts, kind}; {} if there's none (a missing kind: a rectangle)."""
		return _profiles.rects.get(id, {}).duplicate(true)

	func drawing_ids() -> Array:
		return _profiles.drawing_ids()

	func sides_of(id: String) -> PackedVector3Array:
		"""The sides of a drawn rectangle or polygon, as pairs of ends (H884)."""
		return _profiles.sides_of(id)

	func drawing(id: String) -> Dictionary:
		return _profiles.drawing(id) if _profiles != null else {}

	func outward_loops() -> Array:
		return _profiles.outward_loops.duplicate(true)

	func lines_on(body: String, normal: Vector3, point: Vector3) -> Array:
		"""Saved segment snapshots on this body/plane, including ids."""
		return _profiles.lines_on(body, normal, point)

	func drawn_region(source: PackedVector3Array, body: String, normal: Vector3, point: Vector3) -> Dictionary:
		return _profiles.drawn_region(source, body, normal, point).duplicate(true)

	func stock_frame(id: String) -> Dictionary:
		return _pres.stock_frames.get(id, {}).duplicate(true)

	func scale_facts(id: String) -> Dictionary:
		"""What Scale needs of a board that isn't a plain rectangle (bodies.json `scale`), else {}. A ball that sits on
		another board (H861) names it in `sits_on`."""
		var facts: Dictionary = _pres.scale_facts.get(id, {}).duplicate(true)
		if facts.has("foot"):
			for board in _pres.sel.shown_boards:
				if board.id == id: facts["sits_on"] = _pres.sel.sits_on(board)
		return facts

	func unit_triangles(unit: Dictionary) -> PackedVector3Array:
		"""Every triangle of what a click stands for (selection.unit_of's bodies)."""
		return _pres.unit_tris(unit)

	func cut_at(body: String, p: Vector3) -> Dictionary:
		return _cuts.cut_at(body, p).duplicate(true)

	func cut_triangles(body: String, op_id: String) -> PackedVector3Array:
		return PackedVector3Array(_cuts.cut_tris(body, op_id))

	func active_fits() -> Array:
		"""All live and draft plane-fit ties: [{board, target_board, point, normal, target_face}]."""
		return _pres.ties.active_fits()

	func circle_geometry(center: Vector3, normal: Vector3, radius: float) -> Dictionary:
		return Profiles.circle_geometry(center, normal, radius).duplicate(true)

	func polygon_geometry(center: Vector3, normal: Vector3, radius: float, sides: int, toward := Vector3.ZERO) -> Dictionary:
		return Profiles.polygon_geometry(center, normal, radius, sides, toward).duplicate(true)


# ---------------------------------------------------------------- selection and context (selection.gd)
class SelectionCapability extends _Capability:
	var _sel

	func _init(parts: Dictionary) -> void:
		_sel = parts.get("sel")

	func ids() -> Array:
		return _sel.selection.duplicate()

	func edges() -> Array:
		return _sel.edges.duplicate(true)

	func faces() -> Array:
		return _sel.faces.duplicate(true)

	func set_parts(edges: Array, faces: Array) -> void:
		_sel.set_parts(edges.duplicate(true), faces.duplicate(true))

	func entered_board() -> String:
		return _sel.entered_board()

	func context() -> String:
		return _sel.context

	func assembly_of(body: String) -> String:
		return String(_sel.body_assembly.get(body, ""))

	func has_siblings(board: String) -> bool:
		return not _sel.siblings_of(board).is_empty()

	func linked_copies(board: String) -> Array:
		"""The other boards linked to this one (its row's other copies, a loose copy's twins)."""
		return _sel.siblings_of(board).duplicate()

	func is_mirror_image(board: String) -> bool:
		return _sel.body_mirror_plane.has(board)

	func attached_descendants(sources: Array) -> Array:
		return _sel.attached_descendants(sources)

	func mirror_links(sources: Array) -> Array:
		return _sel.mirror_links(sources)

	func members_of(assembly: String) -> Array:
		return _sel.members_of(assembly).duplicate()

	func copies_in_row(picked: Array) -> Array:
		return _sel.copies_in_row(picked)

	func unit_of(body: String, for_move := false) -> Dictionary:
		return _sel.unit_of(body, for_move).duplicate(true)

	func whole_of(body: String) -> Dictionary:
		"""The group or row that goes whole with this board when many are taken at once, else the board (H878)."""
		return _sel.whole_of(body).duplicate(true)

	func whole_groups(boards: Array) -> Array:
		"""The groups all of whose boards are among these: a copy of them all comes out as a new group (I47)."""
		return _sel.whole_groups(boards)

	func can_pick(id: String) -> bool:
		"""A board or drawing at the level you're in and in sight."""
		return _sel.can_pick(id)

	func in_context(body: String) -> bool:
		return _sel.in_context(body)

	func is_hidden(body: String) -> bool:
		return _sel.is_hidden(body)

	func context_assembly() -> String:
		return _sel.context_assembly()

	func in_mirrored_pair(body: String) -> bool:
		return _sel.is_mirror_group(_sel.body_assembly.get(body, ""))

	func outside_push_scope(body: String) -> bool:
		return _sel.outside_push_scope(body)

	func cut_reach(body: String) -> Array:
		return _sel.cut_reach(body).duplicate()

	func edit_blocked(body: String) -> bool:
		"""True (and selection says why in the status bar) when this board can't be edited from here."""
		return _sel.edit_blocked(body)

	func set_ids(ids: Array, from_box := false) -> void:
		"""Make these boards the selection (the spec's `set`: Object.set can't be overridden)."""
		_sel.set_selection(ids.duplicate(), from_box)

	func enter(body: String) -> void:
		"""Enter the assembly or array this board is in (Select's double-click)."""
		_sel.enter_context_of(body)

	func in_drawing() -> bool:
		"""Whether the level entered is a drawing, where one line or side is picked at a time (H884)."""
		return _sel.in_drawing()

	func leave(levels := 1) -> void:
		"""Leave the entered assembly, row or component: one level (Esc), or several (a click outside them all, T433)."""
		_sel.leave_levels(levels)

	func depth() -> int:
		"""How many levels are entered (0 at Model)."""
		return _sel.entered_depth()

	func level_bodies(index: int) -> Array:
		"""The boards inside entered level `index`, 1 the outermost, depth() the current one."""
		return _sel.level_bodies(index)


# ---------------------------------------------------------------- the op list (document.gd)
class DocumentCapability extends _Capability:
	var _doc
	var _push_filter: Callable

	func _init(parts: Dictionary) -> void:
		_doc = parts.get("doc")
		_push_filter = parts.get("push_filter", Callable())

	func next_id(prefix: String) -> String:
		"""Allocate through the document's permanent reservation registry."""
		return _doc.next_id(prefix)

	func op(id: String) -> Dictionary:
		"""A copy of the op with this id; {} if there's none."""
		return _doc.op_of(id).duplicate(true)

	func is_last(id: String) -> bool:
		"""True when the op with this id is the document's latest op."""
		return id != "" and not _doc.ops.is_empty() and _doc.ops.back().get("id", "") == id

	func append(o: Dictionary, prediction := {}) -> Dictionary:
		"""Record the op, draw its optional prediction and return the action with its ID. The sync is sent for you once
		the tool's input handler returns (one per action, however many ops it appended)."""
		var fields := o
		if _push_filter.is_valid() and o["type"] in ["push_pull", "new_board", "resize_stock"]:
			# Forced rejection changes only what FreeCAD receives.
			fields = o.duplicate(true)
			_push_filter.call(fields)
			if fields != o and not prediction.is_empty():
				prediction = prediction.merged({"visual_op": o})
		var added: Dictionary = _doc.add_action(o["type"], fields, prediction)
		if added.is_empty(): return {}
		return o.merged({"id": added["id"]}, true)

	func begin_amend(id: String) -> bool:
		"""Redraw the latest action with the same ID and history node."""
		return _doc.begin_amend(id)

	func last_drawing_edit(object: String) -> String:
		"""The ID of the latest change to the drawing of the step with this FreeCAD name, "" when there is none."""
		for i in range(_doc.ops.size() - 1, -1, -1):
			if _doc.ops[i].type == "edit_drawing" and _doc.ops[i].object == object: return _doc.ops[i].id
		return ""

	func ask_drawing(body: String, object: String, then: Callable) -> void:
		"""Ask FreeCAD for a step's drawing as it is now; `then(reply, whether it still counts)`."""
		_doc.requests.ask("drawing_at", {"body": body, "object": object}, then)

	func remove(ids: Array) -> void:
		"""Take ops out together (document.gd remove_ops): op_removed for each, then removed and one sync."""
		_doc.remove_ops(ids)

	func _send_queued() -> void:
		if is_instance_valid(_doc): _doc.flush_sync()


# ---------------------------------------------------------------- what's drawn (presenter / main.gd)
class ViewCapability extends _Capability:
	const STYLES := ["hover", "profile", "draft", "cut", "cut_highlight"]
	const RIM_PT := 2.0  # tunable: Width of the lit outline round the face a pull moves, in points. (T578)
	var _tri_mesh
	var _line_mesh
	var _overlay
	var _overlay_lines
	var _materials: Dictionary
	var _show_marker
	var _hide_marker
	var _pres
	var _guides
	var _drafts
	var _light

	func _init(parts: Dictionary) -> void:
		_tri_mesh = parts.get("tri_mesh"); _line_mesh = parts.get("line_mesh")
		_overlay = parts.get("overlay"); _overlay_lines = parts.get("overlay_lines")
		_materials = parts.get("materials", {})
		_show_marker = parts.get("show_marker"); _hide_marker = parts.get("hide_marker")
		_pres = parts.get("pres")
		_guides = parts.get("guides")
		_drafts = parts.get("drafts")
		_light = parts.get("light")

	func preview(tris: PackedVector3Array, style: String, lines := PackedVector3Array(), line_color := Color(-1, 0, 0)) -> void:
		"""Show the shared preview: tris in a style (hover, profile, draft, cut, cut_highlight) and outline lines.
		Each replaces what was there; an empty array clears it."""
		if line_color.r < 0.0: line_color = load("res://palette.gd").DRAFT_EDGE
		if not style in STYLES: push_error("ToolContext.view.preview: no style \"%s\"" % style)
		if is_instance_valid(_overlay) and not (style == "hover" and _light != null and _light.hovering(tris)):
			if _light != null: _light.leave()
			_overlay.mesh = null if tris.is_empty() else _call(_tri_mesh, [tris, _materials.get(style)])
			if _light != null and style == "hover" and not tris.is_empty(): _light.hover(tris)
		if is_instance_valid(_overlay_lines):
			_overlay_lines.mesh = null if lines.size() < 2 else _call(_line_mesh, [lines, line_color])
		if _pres != null and _pres.get("in_wood") != null: _pres.in_wood.preview(lines if style == "profile" else PackedVector3Array())

	func pull(tris: PackedVector3Array, marks: PackedVector2Array, style: String, length_mm: float, lines: PackedVector3Array,
			rim: PackedVector3Array) -> void:
		"""A live pull (style draft) or cut (cut, cut_highlight), T578: whole at once, its colour rising from the
		footprint to the moving face the first time it shows, `rim` the lit outline of that face. marks: Geo.prism_marks."""
		if _light == null: preview(tris, style, lines); return
		var kind := "draft" if style == "draft" else "cut"
		var before: Mesh = _overlay.mesh
		_light.leave()
		_overlay.mesh = _call(_tri_mesh, [tris, _light.pull_materials[kind], false, 0, marks])
		_light.pull(kind, length_mm * 0.001, before)
		var palette = load("res://palette.gd")
		var mesh: ArrayMesh = _call(_line_mesh, [lines, palette.DRAFT_EDGE])
		var lit: ArrayMesh = _call(_line_mesh, [rim, palette.PULL_RIM if kind == "draft" else palette.CUT_CARVED_LINE, RIM_PT])
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, lit.surface_get_arrays(0), [], {}, lit.surface_get_format(0))
		mesh.surface_set_material(1, lit.surface_get_material(0))
		_overlay_lines.mesh = mesh

	func clear_preview() -> void:
		"""Clear the preview and its outline (not the marker, guides or face highlight)."""
		if _light != null and is_instance_valid(_overlay): _light.leave()
		if is_instance_valid(_overlay): _overlay.mesh = null
		if is_instance_valid(_overlay_lines): _overlay_lines.mesh = null
		if _pres != null and _pres.get("in_wood") != null: _pres.in_wood.preview(PackedVector3Array())

	func drawings_in_wood(on: bool) -> void:
		"""Show the drawings that run inside a board, faint through its wood, while a drawing tool is on (H884, in_wood.gd)."""
		if _pres != null and _pres.get("in_wood") != null: _pres.in_wood.show_saved(on)

	func marker(hit: Dictionary) -> void:
		"""The snap marker at hit.point, coloured by hit.snap; hidden when hit.hit is false."""
		_call(_show_marker, [hit.duplicate(true)])

	func hide_marker() -> void:
		_call(_hide_marker)

	func guides(ref: Vector3, axis: int, plane_axis: int) -> void:
		"""Move's dotted axis line or plane grid through ref (-1: none)."""
		_guides.draw_guides(ref, axis, plane_axis)

	func clear_guides() -> void:
		_guides.clear_guides()

	func dashed(segments: PackedVector3Array, color: Color) -> void:
		"""Dashed lines in model space (pairs of endpoints), e.g. corner-arc guides."""
		if _guides != null: _guides.draw_dashed(segments, color)

	func preview_guide(start: Vector3, point: Vector3, direction: Vector3) -> void:
		if _guides != null: _guides.preview_guide(start, point, direction)

	func clear_dashed() -> void:
		if _guides != null: _guides.clear_dashed()

	func mirror_preview(tris: PackedVector3Array, corners: PackedVector3Array, axis := -1) -> void:
		_pres.mirror_preview(tris.duplicate(), corners.duplicate(), axis)

	func selection_box(start: Vector2, finish: Vector2) -> void:
		"""Select's drag box: blue dragging right (enclosed), green dragging left (crossing)."""
		_pres.selection_box(start, finish)

	func clear_selection_box() -> void:
		_pres.clear_selection_box()

	func face_highlight(tris: PackedVector3Array) -> void:
		"""Push/Pull's highlight of the face an edge offers, in the hover style."""
		_pres.face_highlight(tris)

	func clear_face_highlight() -> void:
		if _pres != null: _pres.clear_face_highlight()

	func present_draft(op: Dictionary, pieces: Array, wave: Dictionary) -> void:
		_drafts.present_draft(op.duplicate(true), pieces.duplicate(true), wave.duplicate(true))

	func linked_push_geometry(body: String, tris: PackedVector3Array) -> Array[PackedVector3Array]:
		if _pres == null: return []
		return _pres.selection_view.linked_push_geometry(body, tris)

	func reveal_behind(points: PackedVector3Array, lines := PackedVector3Array(), keep: Array = [],
			facing := Vector3.ZERO) -> Array:
		"""T378: while a gesture is live, fade the boards in the way of where it could end, so a face behind them can
		be seen and snapped to; picks pass through a faded board. points: model-space points to keep in sight (the
		moving end). lines: pairs of endpoints, such as the pointer's ray and the line ahead of the moving end; the
		nearest other board's surface on each (facing along `facing`, either way, unless it's zero) is a place it
		could end. keep: board ids never faded (the one being worked on, whatever the tool's snap chose). Each call
		replaces the last and follows the camera; the tool keeps its own snap rules and calls clear_reveal when the
		gesture ends. Display only: nothing is sent to the worker. Push/Pull calls it; Move could pass its moving
		corners, the pointer's ray and its axis line the same way. Returns the faded board ids."""
		if _pres == null: return []
		return _pres.reveal(points, lines, keep, facing)

	func clear_reveal() -> void:
		if _pres != null: _pres.clear_reveal()

	func faint(body: String, copies: Array = []) -> void:
		"""This board (and its linked copies) shows faintly, and stays so when FreeCAD's new shape arrives, until another is named ("": none)."""
		if _pres != null: _pres.set_faint(body, copies)

	var _see_through: MeshInstance3D

	func see_through(segments: PackedVector3Array, color: Color) -> void:
		"""Lines drawn over everything, seen through whatever is in front (Fillet's hovered row, I94): the line
		shader with its depth test off. Each call replaces the last; empty clears."""
		see_through_layers([[segments, color]])

	func see_through_layers(layers: Array) -> void:
		"""`see_through` in several colours: [[segments, color], ...]."""
		if _pres == null: return
		layers = layers.filter(func(l): return l[0].size() >= 2)
		if _see_through == null or not is_instance_valid(_see_through):
			_see_through = MeshInstance3D.new()
			_see_through.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_pres.add_child(_see_through)
		var all: ArrayMesh = null
		for layer in layers:
			var mesh: ArrayMesh = _pres.through(_call(_line_mesh, [layer[0], layer[1], 3.0]))
			if all == null: all = mesh
			else:
				all.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, mesh.surface_get_arrays(0), [], {}, mesh.surface_get_format(0))
				all.surface_set_material(all.get_surface_count() - 1, mesh.surface_get_material(0))
		_see_through.mesh = all

	func clear_see_through() -> void:
		see_through(PackedVector3Array(), Color.BLACK)


# ---------------------------------------------------------------- measurements, tooltip, options
class UiCapability extends _Capability:
	var _measure
	var _refresh_tip
	var _clear_rejection
	var _show_rejection
	var _refresh_hint
	var _show_status
	var _tool_active
	var _new_board
	var _pick_list
	var _profile_strip
	var _option_strip
	var _profile_editor
	var _open_drawing
	var _leave_drawing

	func _init(parts: Dictionary) -> void:
		_open_drawing = parts.get("open_drawing"); _leave_drawing = parts.get("leave_drawing")
		_pick_list = parts.get("pick_list")
		_profile_strip = parts.get("profile_strip")
		_option_strip = parts.get("option_strip")
		_profile_editor = parts.get("profile_editor")
		_measure = parts.get("measure")
		_refresh_tip = parts.get("refresh_tip"); _clear_rejection = parts.get("clear_rejection")
		_show_rejection = parts.get("show_rejection")
		_refresh_hint = parts.get("refresh_hint")
		_show_status = parts.get("show_status")
		_tool_active = parts.get("tool_active")
		_new_board = parts.get("new_board")

	func typed_text() -> String:
		"""What's in the measurements box so far."""
		return _measure.vcb

	func format_length(mm: float, down := false) -> String:
		"""Format a length in mm in the model's display units (I57); `down` rounds toward zero (a limit to type, I71).
		Rounded decimal lengths also show 2 decimals in mm for the measurements box and tip (H934)."""
		return _measure.format_measurement(mm, down) if _measure != null else Units.format_measurement(mm, Units.DEFAULT_SPEC, 0, down)

	func default_length() -> float:
		"""A starting length for a tool with none of its own: 1/8" in inch units, else 3 mm (H622)."""
		return _measure.default_length_mm() if _measure != null else 3.0

	func refresh_measurements() -> void:
		_measure.update()

	func clear_typed() -> void:
		"""Empty the measurements box: what was typed but not entered is dropped (I72)."""
		_measure.vcb = ""
		_measure.update()

	func refresh_tip(screen: Vector2) -> void:
		_call(_refresh_tip, [screen])

	func clear_rejection() -> void:
		"""Clear the last rejection's status note (a new action starts)."""
		_call(_clear_rejection)

	func show_rejection(text: String) -> void:
		"""Show a rejection reason in the status bar (G10)."""
		_call(_show_rejection, [text])

	func refresh_hint() -> void:
		"""Ask the window to show the current tool's hint again."""
		_call(_refresh_hint)

	func show_status(text: String) -> void:
		_call(_show_status, [text])

	func set_cursor(kind: String) -> void:
		"""Set the pointer cursor shape ('closed' = closed hand, 'open' = open hand, else arrow)."""
		var shape := Input.CURSOR_ARROW
		if kind == "closed": shape = Input.CURSOR_DRAG
		elif kind == "open": shape = Input.CURSOR_CAN_DROP
		Input.set_default_cursor_shape(shape)

	func tool_active(id: String) -> bool:
		return _call(_tool_active, [id]) == true

	func new_board() -> bool:
		"""The window's New board option (B, I04b)."""
		return _call(_new_board) == true

	func pick_list(rows: Array, on_hover := Callable(), on_remove := Callable()) -> void:
		"""The list at the top of the view (Fillet's picks, I94): one labelled row each, with a remove button.
		on_hover(index) as the pointer enters a row (-1 as it leaves); on_remove(index). Empty rows hide it."""
		_call(_pick_list, [rows.duplicate(), on_hover, on_remove])

	func open_drawing(body: String, of: Dictionary) -> void:
		"""Open the drawing a face ({normal, point}) or a step ({object}) of this board was made from (H864); one with none
		(a hole, a rounding) shows its size, ready to type, or says why."""
		_call(_open_drawing, [body, of.duplicate()])

	func leave_drawing() -> void:
		"""Close the drawing that is open: back to its board, with Select."""
		_call(_leave_drawing)

	func profile_strip(items: Array, current: String, on_pick: Callable, on_new: Callable, add := false, on_manage := Callable()) -> void:
		"""The strip of edge profiles at the top right (Profile cut / add, H361): items {name, points, custom}, the current
		one pressed; on_pick(name), on_new(), on_manage(action: "edit" | "duplicate" | "delete") for the pressed one. No items hides it."""
		_call(_profile_strip, [items, current, on_pick, on_new, add, on_manage])

	func option_strip(title: String, rows: Array, on_pick: Callable) -> void:
		"""A tool's settings at the top right (the Hole tool's, H414): rows of groups {key, label, options: [{id, text,
		tip?}], current}, one toggle each, the current one pressed; on_pick(key, id). No rows hides it."""
		_call(_option_strip, [title, rows.duplicate(true), on_pick])

	func profile_editor(variant: String, entry: Dictionary, done: Callable) -> void:
		"""Open the graph-paper profile editor (H362) for a new profile ({}) or a library one; done(name, used) after Save / Use now."""
		_call(_profile_editor, [variant, entry, done])


# ---------------------------------------------------------------- paint
class PaintCapability extends _Capability:
	var _appearance

	func _init(parts: Dictionary) -> void:
		_appearance = parts.get("appearance")

	func current_name() -> String:
		"""The name of the wood the Paint tool puts on ("" if none is picked)."""
		return _appearance.current_name() if _appearance != null else ""

	func apply(targets: Array) -> void:
		"""Paint these boards with the current wood (one set_material op; nothing for an empty list)."""
		if _appearance != null: _appearance.apply(targets.duplicate())
