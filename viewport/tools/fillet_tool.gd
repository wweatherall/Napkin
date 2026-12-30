extends "res://tools/tool.gd"
## Fillet (F, T108, I94): FreeCAD's own fillet, exact and editable. Started with edges, faces or boards selected, it
## takes them all into its list at once; with nothing selected, clicks add an edge, or the face under the cursor
## (double-click: the whole board), one labelled row each in the list at the top of the view ("Edge of Board 3",
## "Top face of Board 3", "Board 3 (12 edges)"). A second click on a listed pick takes it out again, as its row's
## remove button does. Hovering a row draws its edges amber, through whatever is in front (`view.see_through`).
## Type a radius and Return: one `fillet` op listing every edge (a face or board is expanded to its edges here).
## An edge the radius won't fit (wider than the face beside it, or half that when the edge opposite is listed too)
## is left out and the status line says which and why (I71's way); none fits: nothing is made, saying why. FreeCAD is
## the judge: what it refuses comes back as a rejection. The draft shows at once (G01): straight convex edges
## rounded in the board's mesh; FreeCAD's answer replaces it with the wave.
## Chamfer (H356, I98) is the tool's second variant (the toolbar arrow, or F again): the same picks, and a typed
## `6` (equal distance), `6,10` (two distances) or `6,30°` (a distance and an angle; `6,30d` and `6,30deg` work too).
## The first distance is measured on the edge's reference face (the upper one: the larger outward z, then y, then
## x, as the worker works it out); Tab flips it to the other face, said in the hint. One `chamfer` op; the draft
## (straight convex edges at a right angle) is a flat bevel cut like the fillet's rounded strip.
## Profile cut and Profile add (H361, T293, I98) are the third and fourth variants (the arrow or Tools menu; F still
## swaps Fillet and Chamfer): a router bit run along the edges, one `profile_cut` (outside or inside corners) or
## `profile_add` (moulding in inside corners) op per reference face. The strip at the top right offers the five presets
## and the user's library (`profile_library.gd`); a typed `8` scales the profile uniformly, `12,8` is width and depth.
## The reference face is the upper one (as Chamfer's); Tab rides the other. Hovering an edge tints the reference face with
## an arrow and draws the profile's cross-section on the edge. The draft sweeps the profile along straight right-angle edges.
## Context-only (A40). Entry points: Tool event methods, rows (tests), remove_row, hover_row.

const Computer := preload("res://computer.gd")
const Library := preload("res://profile_library.gd")
const TOOL := {"id": "fillet", "label": "Fillet", "key": KEY_F, "order": 42}   # the toolbar, the Tools menu and the key (tool_registry.gd)

const VARIANTS := [
	{"id": "fillet", "label": "Fillet", "keys": "{key}", "icon": "fillet"},
	{"id": "chamfer", "label": "Chamfer", "keys": "{key}, {key}", "icon": "chamfer"},
	{"id": "profile_cut", "label": "Profile cut", "keys": "menu", "icon": "profile_cut"},
	{"id": "profile_add", "label": "Profile add", "keys": "menu", "icon": "profile_add"},
]   # T290, H356, H361: the toolbar arrow and the Tools submenu

const ARC_STEPS := 4          # facets in a draft rounding: each one draws a line until FreeCAD's mesh replaces it
const CURVE_DEG := 30.0         # feature pieces meeting at under this angle (and over 0.5°) are one curved edge

var chamfer := false            # the Chamfer variant (kept between tools, like Push/Pull's)
var profile := ""               # Profile cut ("cut") or Profile add ("add"); "" = Fillet or Chamfer (kept between tools)
var profile_names := {"cut": "ogee", "add": "cove"}   # the strip's pick for each
var flip := false               # Tab: the first distance on the edge's other face (this pick list only)
var stop_mode := false          # the Between boards run: stop points along one straight edge (H717, I131); follows `run_mode`
var _stops_set := false         # a Between boards click has set the stops (even none): typed sizes cut, not stop distances
var typing_stop := false         # the Stop distance button sets the next typed value along the edge
var stops: Array = []           # [{point: Vector3, t: float, face: Dictionary}]
var run_mode := ""              # the run a click makes (I131): "edge", "tangent" (the default) or "between"; remembered ("" = not read yet)
static var settings_path := ""  # where the run is kept between app starts; live_preferences.gd sets it outside tests
const RUNS := ["edge", "tangent", "between"]
const RUN_NAMES := {"edge": "edge", "tangent": "tangent run", "between": "between boards"}
var _cand_key := ""
var _cand: Array = []
var _run_key := ""
var _run_cache: Array = []
var rows: Array = []            # {label, kind: "edge"|"face"|"board", key, edges: [{body, a, b}]}
var state: Dictionary:          # what the measurements box compares while a length waits for FreeCAD
	get: return {"rows": rows.map(func(r): return r.key), "chamfer": chamfer, "profile": profile, "flip": flip, "run": run_mode, "stop_mode": stop_mode, "stops": stops.duplicate(true), "typing_stop": typing_stop}
var _pending_cut := {}           # op id and picks, until its answer or the next gesture
var _hover := -1
var _infos = null                # edge key -> its faces while a typed size is checked and drafted; null otherwise
var _confirmed = null            # body id -> confirmed FreeCAD mesh (outward winding) while a typed size runs; null otherwise
var last_size := {}              # the last size typed per variant (and profile) in this window: the suggestion (H622)


func profiling() -> bool:
	return profile != ""


func _stoppable() -> bool:
	"""Whether this variant can stop between boards: all but Profile add, which fills a corner end to end."""
	return profile != "add"


func _word() -> String:
	return "profile" if profiling() else ("chamfer" if chamfer else "fillet")


func _title() -> String:
	return {"cut": "Profile cut", "add": "Profile add"}.get(profile, "Chamfer" if chamfer else "Fillet")


func hint() -> String:
	if not rows.is_empty() and rows[0].get("blocked", false):
		if rows.size() > 1:
			return "Remove the red edges with × and enter the size again, or type another size for all the edges."
		return "FreeCAD refused the red edges. Type another size or press Esc to pick different edges."
	if profiling():
		if stop_mode:
			return "Stopped profile: %s" % _stop_hint()
		return "%s (%s): click edges or faces to list them (double-click: the whole board), type a size (8) or width,depth (12,8) and Return. Rides the %s face; Tab for the %s. Pick the profile at the top right. Esc clears the list" % [
			_title(), profile_names[profile].capitalize(), "other" if flip else "upper", "upper" if flip else "other"]
	if chamfer:
		if stop_mode:
			return "Stopped chamfer: %s" % _stop_hint()
		return Computer.words("Chamfer: click edges or faces to list them (double-click: the whole board), type a distance (6), two (6,10) or a distance and angle (6,30°) and Return. For one edge, To a point uses the full face width. A click takes the %s; {alt}-click steps to the %s. First distance on the %s face; Tab for the %s. Esc clears the list") % [
			RUN_NAMES[current_run()], RUN_NAMES[_next_run()], "lower" if flip else "upper", "upper" if flip else "lower"]
	if stop_mode:
		return "Stopped fillet: %s" % _stop_hint()
	return Computer.words("Fillet: click edges or faces to list them (double-click: the whole board), type a radius and Return. A click takes the %s; {alt}-click steps to the %s. Esc clears the list") % [
		RUN_NAMES[current_run()], RUN_NAMES[_next_run()]]


func _stop_hint() -> String:
	if rows.is_empty():
		return "click one straight edge first"
	if typing_stop:
		return "type a distance from the marked start and Return"
	if stops.is_empty() and _stops_set:
		return "no board meets this edge: the whole edge. Click a stop on a guide or point, or type a size and Return"
	if stops.is_empty():
		return "click a stop on a rail face, guide or edge, or type its distance from the marked start"
	if stops.size() == 1:
		return "click a second stop, use Stop distance, or type the cut size and Return"
	return "type a size and Return to cut between the two stops (click to move one; Esc clears)"


func tip() -> String:
	"""Once edges are listed, the cursor says what to type (H622)."""
	if rows.is_empty():
		if profiling(): return ""
		return Computer.words("%s · %s · {alt}-click for %s") % [_title(), RUN_NAMES[current_run()], RUN_NAMES[_next_run()]]
	if stop_mode: return _stop_hint()
	return "%s: type a %s, or Return for %s" % [_title(), "size" if profiling() else ("distance" if chamfer else "radius"),
		ctx.ui.format_length(_default_size())]


func edits_from_outside() -> bool:
	return _on_one_copy(_unique_edges())


func _on_one_copy(edges: Array) -> bool:
	"""From outside a row or component an edge is worked on the copy picked alone (I103), as Push/Pull's cut is. An edge
	every copy already has rounded is resized on every copy. The worker decides per board, so a plain board among them is
	itself."""
	if edges.any(func(e): return e.has("existing") and not e.existing.get("outside", false)): return false
	return edges.is_empty() or edges.any(func(e): return ctx.selection.outside_push_scope(e.body))


func vcb_value() -> String:
	"""The suggestion in the measurements box once edges are listed: Return alone applies it (H622)."""
	return "" if rows.is_empty() or ctx == null or _awaiting_stop() else ctx.ui.format_length(_default_size())


func enter_pressed() -> void:
	"""Return with nothing typed applies the suggested size to the listed edges; with nothing listed it does nothing (H622)."""
	if rows.is_empty() or ctx == null or _awaiting_stop(): return
	typed("%.12f" % _default_size())


func _size_key() -> String:
	return variant() + (":" + profile_names[profile] if profiling() else "")


func _default_size() -> float:
	"""The last size used for this variant (each profile apart), else 1/8" or 3 mm by the model's units (H622)."""
	return last_size.get(_size_key(), ctx.ui.default_length())


func vcb_label() -> String:
	if _awaiting_stop(): return "Stop distance"
	if profiling(): return "Size"
	return "Distance" if chamfer else "Radius"


func variant() -> String:
	if profiling(): return "profile_" + profile
	return "chamfer" if chamfer else "fillet"


func set_variant(id: String) -> void:
	_pending_cut.clear()
	chamfer = id == "chamfer"
	profile = {"profile_cut": "cut", "profile_add": "add"}.get(id, "")
	flip = false
	_sync_stop()
	if ctx == null: return
	_show_strip()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func toolbar_hint() -> String:
	return "%s = %s" % [LeftHand.key_of(TOOL), "Fillet" if chamfer or profiling() else "Chamfer"]


func keys_now() -> Dictionary:
	return {"tab": "Other face" if chamfer or profiling() else ""}


func takes() -> Array:
	"""A radius or size; Chamfer's and a profile's may be two (6,10), and Chamfer's a distance and an angle (6,30°)."""
	if (chamfer or profiling()) and not _awaiting_stop(): return [{"kind": "length", "pair": "may", "angle": true}]
	return [{"kind": "length"}]


func accepts(ch: String) -> bool:
	"""Chamfer's angle takes a degree sign after the number (6,30°)."""
	return super.accepts(ch) or (chamfer and ch == "°" and ctx.ui.typed_text().contains(","))


func need_pick_first() -> bool:
	"""Typing a size with no edges picked yet: say so right away (keys.gd swallows the unit letters that follow)."""
	if not rows.is_empty() or ctx == null: return false
	ctx.ui.show_rejection("%s: pick edges, faces or boards to %s first" % [_title(), _verb()])
	return true


func key(e: InputEventKey) -> bool:
	"""F again switches Fillet and Chamfer; Tab (Chamfer) puts the first distance on the other face."""
	if e.ctrl_pressed or e.meta_pressed or e.alt_pressed or not ctx.ui.typed_text().is_empty(): return false
	if e.keycode == KEY_F:
		set_variant("fillet" if chamfer or profiling() else "chamfer")
		return true
	if e.keycode == KEY_TAB and (chamfer or profiling()):
		flip = not flip
		ctx.ui.refresh_hint()
		return true
	return false


func busy() -> bool:
	return not rows.is_empty()


func reset() -> void:
	_pending_cut.clear()
	var had := not rows.is_empty() or not stops.is_empty()
	rows = []
	flip = false
	typing_stop = false
	stops = []
	_stops_set = false
	stop_mode = false
	_sync_stop()
	_cand_key = ""
	_run_key = ""
	_hover = -1
	if ctx == null: return
	ctx.view.clear_see_through()
	ctx.view.clear_dashed()
	ctx.view.clear_preview()
	if ctx.ui.tool_active("fillet") and not had: _take_selection()
	_show_rows()


func shortcut_started(_screen: Vector2, _over_view: bool) -> void:
	if rows.is_empty(): _take_selection()
	_show_rows()


# ---------------- the list ----------------

func _take_selection() -> void:
	"""Started with a selection (I94): every edge, face and board in it becomes a row, and the selection clears."""
	var taken := false
	for e in ctx.selection.edges():
		if not ctx.model.has_body(e.body): continue          # a side of a drawing (H884)
		_add(_edge_row(e)); taken = true
	for f in ctx.selection.faces():
		_add(_face_row(f)); taken = true
	for id in ctx.selection.ids():
		if ctx.model.has_body(id) and not ctx.selection.is_hidden(id):
			_add(_board_row(id)); taken = true
	if taken: ctx.selection.set_ids([])


func _edge_row(e: Dictionary) -> Dictionary:
	var a: Vector3 = e.a
	var b: Vector3 = e.b
	var label := "%s of %s" % [_edge_name(a, b, ctx.model.edges(e.body)), ctx.model.board_name(e.body)]
	var edge_ref := {"body": e.body, "a": a, "b": b}
	if e.has("existing"):
		var fe: Dictionary = e.existing
		edge_ref["existing"] = fe
		if fe.get("kind") == "profile":
			return _profile_row(e.body, fe)
		if fe.get("kind", "fillet") == "fillet":
			label = "Rounded edge of %s, %s" % [ctx.model.board_name(e.body), ctx.ui.format_length(float(fe.get("radius", 0.0)))]
		else:
			var sz := ctx.ui.format_length(float(fe.get("size", 0.0)))
			var ck: String = fe.get("chamfer_kind", "equal")
			if ck == "distances":
				label = "Chamfered edge of %s, %s × %s" % [ctx.model.board_name(e.body), sz, ctx.ui.format_length(float(fe.get("size2", 0.0)))]
			elif ck == "angle":
				label = "Chamfered edge of %s, %s at %s°" % [ctx.model.board_name(e.body), sz, String.num(float(fe.get("size2", 0.0)), 4)]
			else:
				label = "Chamfered edge of %s, %s" % [ctx.model.board_name(e.body), sz]
	return {"label": label, "kind": "edge",
		"key": e.body + ":" + str(Geo.edge_key(a, b)), "edges": [edge_ref]}


func _profile_row(body: String, fe: Dictionary) -> Dictionary:
	"""A profile already on the board: every edge it runs along, which the next size resizes together."""
	var edges := []
	for other in ctx.model.fillets(body):
		if other.get("feature") != fe.feature: continue
		var at := Vector3(other.a[0], other.a[1], other.a[2])
		edges.append({"body": body, "a": at, "b": Vector3(other.b[0], other.b[1], other.b[2]), "existing": other,
			"face": {"body": body, "normal": Vector3(other.ride[0], other.ride[1], other.ride[2]), "point": at}})
	var width := ctx.ui.format_length(float(fe.width))
	var size := width if is_equal_approx(float(fe.width), float(fe.depth)) else "%s × %s" % [width, ctx.ui.format_length(float(fe.depth))]
	return {"label": "%s profile of %s, %s" % [String(fe.name).capitalize(), ctx.model.board_name(body), size], "kind": "edge",
		"key": "%s:%s" % [body, fe.feature], "edges": edges}


func _face_row(f: Dictionary) -> Dictionary:
	var segs := ctx.model.face_edges(f)
	return {"label": "%s of %s" % [_face_name(f.normal), ctx.model.board_name(f.body)], "kind": "face", "body": f.body,
		"key": "%s:%s" % [f.body, _face_key(f)], "edges": _refs(f.body, segs, f)}


func _board_row(id: String) -> Dictionary:
	var segs := ctx.model.edges(id)
	var n := _chains(segs).size()
	return {"label": "%s (%d edge%s)" % [ctx.model.board_name(id), n, "" if n == 1 else "s"], "kind": "board", "body": id,
		"key": id, "edges": _refs(id, segs)}


func _face_key(f: Dictionary) -> String:
	var tris := ctx.model.face_triangles(f)
	return str(Geo.arr3(Vector3(f.normal).snapped(Vector3.ONE * 0.001))) + str(tris.size()) + (str(Geo.arr3(tris[0].snapped(Vector3.ONE * 0.01))) if tris.size() > 0 else "")


static func _face_name(n: Vector3) -> String:
	if n.z > 0.99: return "Top face"
	if n.z < -0.99: return "Bottom face"
	if n.y < -0.99: return "Front face"
	if n.y > 0.99: return "Back face"
	if n.x < -0.99: return "Left face"
	if n.x > 0.99: return "Right face"
	return "Face"


static func _edge_name(a: Vector3, b: Vector3, segs: PackedVector3Array) -> String:
	if segs.is_empty(): return "Edge"
	var box := AABB(segs[0], Vector3.ZERO)
	for p in segs: box = box.expand(p)
	var mid := (a + b) * 0.5
	var tol := maxf(0.5, box.size.length() * 0.02)
	var parts: Array[String] = []
	if mid.z >= box.end.z - tol: parts.append("top")
	elif mid.z <= box.position.z + tol: parts.append("bottom")
	if mid.y <= box.position.y + tol: parts.append("front")
	elif mid.y >= box.end.y - tol: parts.append("back")
	if mid.x <= box.position.x + tol: parts.append("left")
	elif mid.x >= box.end.x - tol: parts.append("right")
	if parts.is_empty() or parts.size() > 2: return "Edge"
	var prefix := " ".join(parts)
	return prefix[0].to_upper() + prefix.substr(1) + " edge"


static func _refs(body: String, segs: PackedVector3Array, face := {}) -> Array:
	var out := []
	for i in range(0, segs.size(), 2):
		var ref := {"body": body, "a": segs[i], "b": segs[i + 1]}
		if not face.is_empty(): ref["face"] = {"body": body, "normal": face.normal, "point": face.point}     # a face's edges ride that face (Profile)
		out.append(ref)
	return out


func _verb() -> String:
	return "run the profile along" if profiling() else ("chamfer" if chamfer else "round")


func _add(row: Dictionary) -> int:
	"""Add a row; a pick already listed is taken out instead (clicking it again). The new row's index, or -1."""
	_pending_cut.clear()
	hover_row(-1)
	for i in rows.size():
		if rows[i].key == row.key:
			rows.remove_at(i)
			return -1
	if row.edges.is_empty():      # a ball: nothing on it is an edge
		ctx.ui.show_rejection("%s: %s has no edges to %s" % [_title(), ctx.model.board_name(row.body), _verb()])
		return -1
	rows.append(row)
	return rows.size() - 1


func remove_row(i: int) -> void:
	"""The row's remove button."""
	if i < 0 or i >= rows.size(): return
	rows.remove_at(i)
	stops = []
	_stops_set = false
	typing_stop = false
	_sync_stop()
	hover_row(-1)
	_show_rows()


func hover_row(i: int) -> void:
	"""The pointer is over row i (-1: over none): its edges amber, seen through whatever is in front."""
	_hover = i
	var layers := []
	for row in rows:
		if row.get("blocked", false): layers.append([_segments(row), Palette.STATUS_ERROR])
	if i >= 0 and i < rows.size() and not rows[i].get("blocked", false):
		layers.append([_segments(rows[i]), Palette.FILLET_AMBER])
	ctx.view.see_through_layers(layers)


func on_cut_answer(ops: Array) -> void:
	"""Keep the rejected picks editable. A late answer never replaces newer work."""
	if _pending_cut.is_empty() or ops.is_empty() or ops.back().id != _pending_cut.id: return
	var pending := _pending_cut
	_pending_cut = {}
	if not rows.is_empty(): return
	var blocked := PackedInt32Array(ops.back().get("blocked_targets", []))
	if blocked.is_empty(): return
	var omit := []
	var keep := []
	for i in pending.edges.size():
		if i in blocked: omit.append(pending.edges[i])
		else: keep.append(pending.edges[i])
	if omit.is_empty(): return
	flip = pending.flip
	var label := "Refused edges" if keep.is_empty() else "Leave out red edges"
	rows.append({"kind": "group", "key": "blocked", "label": label, "blocked": true, "edges": omit})
	if not keep.is_empty():
		rows.append({"kind": "group", "key": "remaining", "label": "Other picked edges", "edges": keep})
	_sync_stop()
	_show_rows()
	hover_row(-1)


func _show_strip() -> void:
	"""The active variant's strip at the top right."""
	var active := ctx.ui.tool_active("fillet")
	if active:
		var groups := []
		if chamfer and not stop_mode:
			groups.append({"key": "chamfer", "options": [
				{"id": "point", "text": "To a point", "tip": "Chamfer one edge across the full width of its narrower face"}]})
		if _stoppable():
			var runs := [{"id": "edge", "text": "Edge", "tip": "The one edge under the pointer, end to end"},
				{"id": "tangent", "text": "Tangent run", "tip": "That edge and every edge tangent to it, on through roundings"},
				{"id": "between", "text": "Between boards", "tip": "From the click out to where another board's face meets the edge, each way"}]
			if profiling(): runs.remove_at(1)
			groups.append({"key": "run", "current": "edge" if profiling() and current_run() == "tangent" else current_run(), "options": runs})
		if _picking_stops():
			groups.append({"key": "stop_distance", "current": "on" if typing_stop else "", "options": [
				{"id": "on", "text": "Stop distance", "tip": "Type the next stop distance measured from the marked start of the edge"}]})
		var options := [groups] if not groups.is_empty() else []
		ctx.ui.option_strip(_title(), options, _strip_action)
	if not profiling() or not active:
		ctx.ui.profile_strip([], "", Callable(), Callable(), false, Callable())
		return
	var items := []
	for e in Library.entries():
		var pts := Library.points(e.segments)
		items.append({"name": e.name, "points": Library.reflect(pts) if profile == "add" else pts, "custom": e.custom})
	ctx.ui.profile_strip(items, profile_names[profile], _pick_profile, _new_profile, profile == "add", _manage_profile)


func _pick_profile(name: String) -> void:
	profile_names[profile] = name
	_show_strip()
	ctx.ui.refresh_hint()


func _new_profile() -> void:
	ctx.ui.profile_editor(profile, {}, _editor_done)


func _editor_done(name: String, used: bool) -> void:
	"""The graph-paper editor saved a profile (and, Use now, wants it): the strip lists it, and it becomes the pick."""
	if used: profile_names[profile] = name
	_show_strip()
	ctx.ui.refresh_hint()


func _manage_profile(action: String) -> void:
	"""The strip's Edit, Duplicate and Delete for the pressed profile."""
	var e := _entry()
	match action:
		"edit": ctx.ui.profile_editor(profile, e, _editor_done)
		"duplicate":
			var copy := Library.copy_of(e.name)
			if copy == "": ctx.ui.show_rejection("Couldn't copy the profile %s: the library can't be written" % e.name)
			else: _editor_done(copy, true)
		"delete":
			if not e.custom or not Library.remove(e.name): ctx.ui.show_rejection("Only profiles of your own can be deleted")
			else:
				profile_names[profile] = "ogee" if profile == "cut" else "cove"
				_show_strip()
				ctx.ui.refresh_hint()


func _entry() -> Dictionary:
	var e := Library.find(profile_names[profile])
	return e if not e.is_empty() else Library.find("ogee" if profile == "cut" else "cove")


func _show_rows() -> void:
	_show_strip()
	ctx.ui.pick_list(rows.map(func(r): return r.label), hover_row, remove_row)
	var all := PackedVector3Array()
	for r in rows: all.append_array(_segments(r))
	if all.is_empty(): ctx.view.clear_dashed()
	else: ctx.view.dashed(all, Palette.FILLET_BLUE)
	if _picking_stops(): _show_stop_lines()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_hint()


func _segments(row: Dictionary) -> PackedVector3Array:
	"""The lines to draw for a row: a picked edge shows the whole FreeCAD edge it names (T282); a face's or a
	board's edges are listed whole already."""
	if row.kind in ["edge", "group"] and row.edges.size() == 1: return ctx.model.edge_segments(row.edges[0])
	var out := PackedVector3Array()
	if row.kind == "edge" and row.key.contains(":run:"):
		for e in row.edges: out.append_array(ctx.model.edge_segments(e))
		return out
	for e in row.edges: out.append_array([e.a, e.b])
	return out


# ---------------- picking ----------------

func _old_setbacks(fe: Dictionary, info: Dictionary) -> Array:
	"""How far along info.faces[0] and info.faces[1] an existing fillet or chamfer reaches."""
	if fe.get("kind") == "profile":
		var rides_0 := Vector3(info.faces[0].normal).dot(Vector3(fe.ride[0], fe.ride[1], fe.ride[2])) > 0.99
		return [float(fe.width), float(fe.depth)] if rides_0 else [float(fe.depth), float(fe.width)]
	if fe.get("kind", "fillet") == "fillet":
		var s := _setback(info, float(fe.get("radius", 0.0)))
		return [s, s]
	var sz := float(fe.get("size", 0.0))
	var ck: String = fe.get("chamfer_kind", "equal")
	var first_is_0 := _reference_is_first(info.faces[0].normal, info.faces[1].normal) != bool(fe.get("flip", false))
	var other := sz
	if ck == "distances": other = float(fe.get("size2", sz))
	elif ck == "angle":
		var theta := deg_to_rad(float(fe.get("size2", 45.0)))
		var turn := acos(clampf(info.faces[0].normal.dot(info.faces[1].normal), -1.0, 1.0))
		other = sz * sin(theta) / sin(PI - turn + theta)
	return [sz, other] if first_is_0 else [other, sz]


func _existing_info(fe: Dictionary, body := "") -> Dictionary:
	"""Edge info built from FreeCAD's pre-fillet faces exported in bodies.json (H393)."""
	if not fe.has("faces") or fe.faces.size() != 2: return {}
	var a := Vector3(fe.a[0], fe.a[1], fe.a[2])
	var b := Vector3(fe.b[0], fe.b[1], fe.b[2])
	var length := a.distance_to(b)
	if length < 1e-6: return {}
	var faces := []
	for f in fe.faces:
		faces.append({"normal": Vector3(f.normal[0], f.normal[1], f.normal[2]).normalized(),
			"into": Vector3(f.into[0], f.into[1], f.into[2]).normalized(), "width": float(f.width), "curved": false})
	var ri := 0 if _reference_is_first(faces[0].normal, faces[1].normal) else 1
	if fe.get("kind") == "profile":              # it goes on riding the face it rides; Tab takes the other
		for f in faces:
			f["ref"] = {"body": body, "normal": f.normal, "point": (a + b) * 0.5 + Vector3(f.into) * minf(1.0, f.width * 0.5)}
		var rides_0 := Vector3(faces[0].normal).dot(Vector3(fe.ride[0], fe.ride[1], fe.ride[2])) > 0.99
		ri = 0 if rides_0 != flip else 1
	return {"along": (b - a) / length, "length": length, "faces": faces, "ref": ri}


func _existing_edge_at(body: String, hit: Dictionary) -> Dictionary:
	"""If `hit` lies on an already-rounded or chamfered corner of `body`, return its {body, a, b, existing}."""
	var p := Vector3(hit.point)
	var hn := Vector3(hit.normal).normalized()
	var best := {}
	var best_d := INF
	for fe in ctx.model.fillets(body):
		if (fe.get("kind") == "profile") != profiling() or (profiling() and bool(fe.additive) != (profile == "add")): continue
		var a := Vector3(fe.a[0], fe.a[1], fe.a[2])
		var b := Vector3(fe.b[0], fe.b[1], fe.b[2])
		var q := Geometry3D.get_closest_point_to_segment(p, a, b)
		var d := p.distance_to(q)
		if absf((p - q).dot((b - a).normalized())) > 0.35: continue       # past the end of a stopped cut
		var info := _existing_info(fe, body)
		if profiling() and not info.is_empty():
			if _on_profile(fe, info, p - q, hn) and d < best_d:
				best_d = d
				best = {"body": body, "a": a, "b": b, "existing": fe}
		elif not info.is_empty():
			var n0: Vector3 = info.faces[0].normal
			var n1: Vector3 = info.faces[1].normal
			if hn.dot(n0) >= 0.995 or hn.dot(n1) >= 0.995: continue
			if hn.dot(n0) < -0.15 or hn.dot(n1) < -0.15: continue
			var ss := _old_setbacks(fe, info)
			var d0: float = (p - q).dot(info.faces[0].into)
			var d1: float = (p - q).dot(info.faces[1].into)
			if d0 < -0.25 or d0 > ss[0] + 0.35 or d1 < -0.25 or d1 > ss[1] + 0.35: continue
			if d < best_d:
				best_d = d
				best = {"body": body, "a": a, "b": b, "existing": fe}
		else:
			var r := float(fe.get("radius", fe.get("size", maxf(fe.get("width", 0.0), fe.get("depth", 0.0)))))
			if d <= r * 1.2 + 0.5 and d < best_d:
				best_d = d
				best = {"body": body, "a": a, "b": b, "existing": fe}
	return best


func _on_profile(fe: Dictionary, info: Dictionary, from_edge: Vector3, normal: Vector3) -> bool:
	"""Whether a point (seen from its edge) is on a profile's own surface: in its width x depth square, and not on what is
	left of the two faces beside the edge."""
	var ri := 0 if Vector3(info.faces[0].normal).dot(Vector3(fe.ride[0], fe.ride[1], fe.ride[2])) > 0.99 else 1
	var across: Vector3 = info.faces[ri].into
	var down: Vector3 = info.faces[1 - ri].into
	if not fe.additive and not _convex(info): down = -Vector3(info.faces[ri].normal)
	var x := from_edge.dot(across)
	var y := from_edge.dot(down)
	if x < -0.05 or y < -0.05 or x > float(fe.width) + 0.05 or y > float(fe.depth) + 0.05: return false
	return not (y < 0.05 and normal.dot(info.faces[ri].normal) > 0.995) and not (x < 0.05 and normal.dot(info.faces[1 - ri].normal) > 0.995)


# Change edges in Properties uses the same face and edge picking on the step's input mesh.
var _edit_body := ""
var _edge_picks := {}
var _original_picks := {}


func begin_edge_edit(body: String, picked: Array) -> int:
	_edit_body = body
	for pair in picked:
		var a := Vector3(pair[0][0], pair[0][1], pair[0][2])
		var b := Vector3(pair[1][0], pair[1][1], pair[1][2])
		var edge: Dictionary = ctx.model.whole_edge({"body": body, "a": a, "b": b})
		_edge_picks[Geo.edge_key(edge.a, edge.b)] = edge
	_original_picks = _edge_picks.duplicate()
	return _mark_edges()


func _mark_edges() -> int:
	var lines := PackedVector3Array()
	for edge in _edge_picks.values(): lines.append_array(ctx.model.edge_segments(edge))
	ctx.view.clear_see_through()
	if not lines.is_empty(): ctx.view.see_through(lines, Palette.FILLET_AMBER)
	return _edge_picks.size()


func edit_edge_at(screen: Vector2, click: bool) -> int:
	var p := _pick(screen, _edit_body)
	var edges := {}
	if p.has("edge"):
		var edge: Dictionary = p.edge
		edges[Geo.edge_key(edge.a, edge.b)] = edge
	elif click and p.has("face"):
		for segment in _refs(_edit_body, ctx.model.face_edges(p.face)):
			var edge: Dictionary = ctx.model.whole_edge(segment)
			edges[Geo.edge_key(edge.a, edge.b)] = edge
	if click:
		if edges.keys().all(func(key): return _edge_picks.has(key)):
			for key in edges: _edge_picks.erase(key)
		else:
			_edge_picks.merge(edges)
		ctx.view.clear_preview()
		return _mark_edges()
	if p.has("face"):
		ctx.view.preview(ctx.model.face_triangles(p.face), "hover")
	elif p.has("edge"):
		ctx.view.preview(PackedVector3Array(), "hover", ctx.model.edge_segments(p.edge), Palette.FILLET_BLUE)
	else:
		ctx.view.clear_preview()
	return _edge_picks.size()


func end_edge_edit() -> Array:
	var targets := []
	if _edge_picks.keys().any(func(key): return not _original_picks.has(key)) or _edge_picks.size() != _original_picks.size():
		for edge in _edge_picks.values():
			targets.append({"body": _edit_body, "a": Geo.arr3(edge.a), "b": Geo.arr3(edge.b)})
	_edge_picks.clear()
	_original_picks.clear()
	_edit_body = ""
	ctx.view.clear_preview()
	ctx.view.clear_see_through()
	return targets


func _pick(screen: Vector2, only := "") -> Dictionary:
	"""What a click here adds: {"edge": ref} or {"face": ref} (and the board), or {}. An edge is taken from just outside
	its board too, where the pointer is over nothing or another board behind it (H880)."""
	var hit := ctx.pick.hit_board(screen)
	var body: String = hit.get("body", "")
	var edge := {}
	if not _can_take(body) or (only != "" and body != only): body = ""
	else:
		var existing := _existing_edge_at(body, hit) if only == "" else {}
		if not existing.is_empty(): return {"edge": existing, "body": body}
		edge = ctx.pick.board_edge(screen, body)
	if edge.is_empty():
		var beside: String = ctx.pick.point(screen, "").get("body", "")
		if beside != body and _can_take(beside) and (only == "" or beside == only): edge = ctx.pick.board_edge(screen, beside)
	if not edge.is_empty(): return {"edge": ctx.model.whole_edge(edge), "body": edge.body}     # a curve's piece means its whole edge (T282)
	if body == "": return {}
	var face := ctx.model.face_at(body, hit.normal, hit.point, hit.get("tri", -1))
	return {"face": face, "body": body} if not face.is_empty() else {}


func _can_take(body: String) -> bool:
	return body != "" and ctx.selection.in_context(body) and not ctx.selection.is_hidden(body) and ctx.model.has_body(body)


func mouse_moved(screen: Vector2) -> void:
	_sync_stop()
	if _picking_stops():
		_stop_hover(screen)
		return
	var p := _pick(screen)
	if profiling() and not p.is_empty():
		_profile_cue(p)
	elif p.has("edge"):
		ctx.view.preview(PackedVector3Array(), "hover", _run_lines(p.edge, screen), Palette.FILLET_BLUE)
	elif p.has("face"):
		ctx.view.preview(ctx.model.face_triangles(p.face), "hover")
	else:
		ctx.view.clear_preview()
		if profiling(): ctx.view.clear_see_through()


var _last_added := -1


func click(screen: Vector2) -> void:
	if not profiling() and Input.is_key_pressed(KEY_ALT):
		set_run(_next_run())              # Option-click steps the run and cuts with it (I131)
	_sync_stop()
	if _picking_stops():
		var snap := _snap_stop(screen)
		if not snap.is_empty():
			add_stop_at_point(snap.point, snap.get("face", {}))
		return
	var p := _pick(screen)
	_last_added = -1
	if not p.is_empty(): ctx.ui.clear_rejection()
	if p.has("edge"):
		_last_added = _add(_run_row(p.edge))
		_sync_stop()
		if _last_added >= 0 and _picking_stops(): _set_between_stops(p.edge, screen)
	elif p.has("face"): _last_added = _add(_face_row(p.face))
	else:
		ctx.ui.show_rejection("%s: no edge or face there. Click nearer to one" % _title())
		return
	if _refused_at_pick(_last_added): _last_added = -1
	_show_rows()


func double_click(screen: Vector2) -> void:
	"""The whole board: the row the first click added gives way to the board's."""
	var p := _pick(screen)
	if p.is_empty(): return
	if _last_added >= 0 and _last_added < rows.size(): rows.remove_at(_last_added)
	_last_added = -1
	var board := _board_row(p.body)
	for i in rows.size():
		if rows[i].key == board.key:
			_show_rows()
			return
	if _refused_at_pick(_add(board)): _last_added = -1
	_show_rows()


# ---------------- the fillet ----------------

func _parse(txt: String) -> Dictionary:
	"""What was typed, lengths already in mm: {size} for Fillet's radius or Chamfer's equal distance; Chamfer's
	"a,b" is {size, size2} and "a,30d" {size, angle} (measure_box.gd sends the angle as degrees and a `d`)."""
	var parts := txt.split(",")
	var out := {"size": float(parts[0])}
	if (chamfer or profiling()) and parts.size() == 2:
		if parts[1].ends_with("d"): out["angle"] = float(parts[1].trim_suffix("d"))
		else: out["size2"] = float(parts[1])
	return out


func typed(txt: String) -> void:
	_infos = {}                # each edge's faces are read once while the typed size is checked and drafted
	_confirmed = {}
	_typed(txt)
	_infos = null
	_confirmed = null


func _typed(txt: String) -> void:
	if _picking_stops() and _awaiting_stop():
		var edge: Dictionary = rows[0].edges[0]
		var a: Vector3 = edge.a
		var b: Vector3 = edge.b
		var distance := float(txt)
		if distance < 0.0 or distance > a.distance_to(b):
			ctx.ui.show_rejection("Stop distance must lie along the selected edge")
			return
		add_stop_at_point(a + (b - a).normalized() * distance)
		return
	var name := _title()
	var spec := _parse(txt)
	var r: float = spec.size
	if rows.is_empty():
		ctx.ui.show_rejection("%s: pick edges, faces or boards to %s first" % [name, _verb()])
		return
	if not (r > 0.0) or (spec.has("size2") and not (spec.size2 > 0.0)):
		ctx.ui.show_rejection("%s: the %s must be more than zero" % [name, "size" if profiling() else ("distance" if chamfer else "radius")])
		return
	if spec.has("angle") and not (spec.angle > 0.0 and spec.angle < 90.0):
		ctx.ui.show_rejection("Chamfer: the angle must be between 0 and 90 degrees")
		return
	if stop_mode and not stops.is_empty():
		_typed_stopped(spec)
		return
	if profiling():
		_typed_profile(spec)
		return
	var edges := _unique_edges()
	var fits := []
	var skipped := []
	var left_out := {}          # [board, room] -> edges left out
	var smooth := 0
	for e in edges:
		if _smooth(e):
			skipped.append(e)
			smooth += 1
			continue
		var room := _too_big(e, spec, edges)
		if room < 0.0:
			fits.append(e)
			continue
		skipped.append(e)
		var key := [e.body, snappedf(room, 0.001)]
		left_out[key] = left_out.get(key, 0) + 1
	var notes := []
	for key in left_out:
		var n: int = left_out[key]
		var target := "%s won't fit %d edge%s of %s" % [ctx.ui.format_length(r), n,
			"" if n == 1 else "s", ctx.model.board_name(key[0])]
		var room := ctx.ui.format_length(key[1])
		notes.append("%s. With these picks the setback must be under %s" % [target, room])
	if smooth > 0:
		notes.append("%d edge%s where the faces meet smoothly %s nothing to %s" % [smooth, "" if smooth == 1 else "s",
			"has" if smooth == 1 else "have", "chamfer" if chamfer else "round"])
	edges = edges.filter(func(e): return not _smooth(e))
	if edges.is_empty() or (fits.is_empty() and not chamfer):
		ctx.view.see_through(_segments({"kind": "group", "edges": skipped}), Palette.STATUS_ERROR)
		ctx.ui.show_rejection("%s: nothing %s. %s" % [name, "chamfered" if chamfer else "rounded", "; ".join(notes)])
		return
	# FreeCAD can verify the largest setback when none pass the draft's estimate.
	var verify_only := fits.is_empty()
	var targets := (edges if verify_only else fits).map(func(e): return {"body": e.body, "a": Geo.arr3(e.a), "b": Geo.arr3(e.b)})
	var action: Dictionary
	if chamfer:
		action = {"type": "chamfer", "targets": targets, "size": r}
		if spec.has("size2"): action.merge({"kind": "distances", "size2": spec.size2})
		if spec.has("angle"): action.merge({"kind": "angle", "size2": spec.angle})
		if flip: action["flip"] = true
	else:
		action = {"type": "fillet", "targets": targets, "radius": r}
	if _on_one_copy(edges): action["outside"] = true
	var drawn := not verify_only and not fits.any(func(e): return e.get("existing", {}).get("stopped", false))
	var added := ctx.document.append(action, _edge_prediction(fits, spec) if drawn else {})
	if added.is_empty(): return
	last_size[_size_key()] = r
	var pending := {"id": added.id, "edges": edges if verify_only else fits, "flip": flip}
	reset()
	_pending_cut = pending
	if not verify_only and not notes.is_empty():
		ctx.view.see_through(_segments({"kind": "group", "edges": skipped}), Palette.STATUS_ERROR)
		ctx.ui.show_status("%s: left out what won't fit. %s" % [name, "; ".join(notes)])


func _strip_action(key: String, id: String) -> void:
	if key == "stop_distance":
		typing_stop = not typing_stop
		_show_rows()
		return
	if key == "run":
		set_run(id)
		return
	_to_point(key, id)


# ---------------- the runs (I131) ----------------

func current_run() -> String:
	"""The run a click makes: remembered across tool switches and app starts (`settings_path`), tangent for a new user."""
	if run_mode == "":
		run_mode = "tangent"
		if settings_path != "":
			var cfg := ConfigFile.new()
			if cfg.load(settings_path) == OK:
				var saved := str(cfg.get_value("fillet", "run", "tangent"))
				if saved in RUNS: run_mode = saved
	return run_mode


func _next_run() -> String:
	return RUNS[(RUNS.find(current_run()) + 1) % RUNS.size()]


func set_run(id: String) -> void:
	"""Pick the run (the strip, or Option-click stepping Edge -> Tangent run -> Between boards -> Edge) and keep it."""
	if not id in RUNS: return
	run_mode = id
	if settings_path != "":
		var cfg := ConfigFile.new()
		cfg.load(settings_path)
		cfg.set_value("fillet", "run", id)
		cfg.save(settings_path)
	typing_stop = false
	stops = []
	_stops_set = false
	stop_mode = false
	_sync_stop()
	if ctx == null: return
	if id == "between" and not stop_mode and _stoppable() and not rows.is_empty():
		ctx.ui.show_rejection("Between boards works on one straight edge: this list keeps its edges whole")
	ctx.view.clear_preview()
	ctx.view.clear_see_through()
	_show_rows()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func _sync_stop() -> void:
	"""Between boards is the stop picking of H717: on while that run is chosen and the list is empty or one edge."""
	var want: bool = current_run() == "between" and _stoppable() \
		and (rows.is_empty() or (rows.size() == 1 and rows[0].kind == "edge" and rows[0].edges.size() == 1
			and not rows[0].edges[0].has("existing")))
	if want == stop_mode: return
	stop_mode = want
	typing_stop = false
	stops = []
	_stops_set = false


func _awaiting_stop() -> bool:
	"""The measurements box takes a stop distance, not a size: stop picking with no stop set yet, or Stop distance pressed."""
	return stop_mode and (typing_stop or (stops.is_empty() and not _stops_set))


func _run_row(edge: Dictionary) -> Dictionary:
	"""The row a click on this edge adds under the chosen run: the edge, or its tangent run."""
	if edge.has("existing") or profiling() or current_run() != "tangent": return _edge_row(edge)
	var chain := _tangent_run(edge)
	if chain.size() <= 1: return _edge_row(edge)
	var keys := chain.map(func(e): return str(Geo.edge_key(e.a, e.b)))
	keys.sort()
	return {"label": "Tangent run of %s (%d edges)" % [ctx.model.board_name(edge.body), chain.size()], "kind": "edge",
		"key": "%s:run:%s" % [edge.body, ",".join(keys)],
		"edges": chain.map(func(e): return {"body": e.body, "a": e.a, "b": e.b})}


func _tangent_run(edge: Dictionary) -> Array:
	"""The edge and every edge tangent to it at its ends, on through roundings: whole-edge references."""
	var key := "%s:%s" % [edge.body, Geo.edge_key(edge.a, edge.b)]
	if key == _run_key: return _run_cache
	var segs := ctx.model.edges(edge.body)
	var seen := {}
	var out := []
	var queue := [ctx.model.whole_edge(edge)]
	while not queue.is_empty() and out.size() < 64:
		var cur: Dictionary = queue.pop_front()
		var cur_key := str(Geo.edge_key(cur.a, cur.b))
		if seen.has(cur_key): continue
		seen[cur_key] = true
		out.append(cur)
		var run := ctx.model.edge_segments(cur)
		for end in _run_ends(run):
			for i in range(0, segs.size(), 2):
				var p := segs[i]
				var q := segs[i + 1]
				var away: Vector3
				if p.distance_to(end.point) < 0.01: away = q - p
				elif q.distance_to(end.point) < 0.01: away = p - q
				else: continue
				if away.length() < 1e-6: continue
				var other := ctx.model.whole_edge({"body": edge.body, "a": p, "b": q})
				var other_key := str(Geo.edge_key(other.a, other.b))
				if seen.has(other_key): continue
				var curved := run.size() > 2 or ctx.model.edge_segments(other).size() > 2
				var angle := rad_to_deg(end.dir.angle_to(away))
				if angle <= (CURVE_DEG * 0.5 if curved else 0.5): queue.append(other)
	_run_key = key
	_run_cache = out
	return out


static func _run_ends(run: PackedVector3Array) -> Array:
	"""A run's two ends (none for a closed one): {point, dir} with dir pointing on out of the run."""
	var ends := []
	for i in run.size():
		var count := 0
		for j in run.size():
			if run[j].distance_to(run[i]) < 0.01: count += 1
		if count == 1: ends.append({"point": run[i], "dir": run[i] - run[i ^ 1]})
	return ends


func _t_on_edge(edge: Dictionary, screen: Vector2) -> float:
	"""How far along the straight edge (mm from its a end) the pointer is."""
	var a: Vector3 = edge.a
	var b: Vector3 = edge.b
	var length := a.distance_to(b)
	var ray := ctx.pick.ray(screen)
	var near := Inference.closest_on_segment_to_ray(a, b, ray.origin, ray.direction)
	return clampf((near - a).dot((b - a) / length), 0.0, length) if length > 1e-6 else 0.0


func _candidates(edge: Dictionary) -> Array:
	"""Where another board's face meets this straight edge: [{t, point, face}] by distance from a (the last edge asked)."""
	var key := "%s:%s" % [edge.body, Geo.edge_key(edge.a, edge.b)]
	if key == _cand_key: return _cand
	var a: Vector3 = edge.a
	var b: Vector3 = edge.b
	var length := a.distance_to(b)
	var out := []
	if length > 1e-6 and ctx.model.edge_segments(edge).size() <= 2:
		var along := (b - a) / length
		for id in ctx.model.body_ids():
			if id == edge.body or not ctx.selection.in_context(id) or ctx.selection.is_hidden(id): continue
			var tris := ctx.model.triangles(id)
			var confirmed := _is_confirmed(id)
			for i in range(0, tris.size() - 2, 3):
				var n := (tris[i + 1] - tris[i]).cross(tris[i + 2] - tris[i])
				if n.length() < 1e-9: continue
				n = n.normalized()
				var denom := along.dot(n)
				if absf(denom) < 1e-5: continue
				var t := (tris[i] - a).dot(n) / denom
				if t <= 0.01 or t >= length - 0.01: continue
				if out.any(func(c): return absf(float(c.t) - t) < 0.01): continue
				var q := a + along * t
				var on_tri := point_in_tri(q, tris[i], tris[i + 1], tris[i + 2])
				for k in 3:
					if Geometry3D.get_closest_point_to_segment(q, tris[i + k], tris[i + (k + 1) % 3]).distance_to(q) < 0.01: on_tri = true
				if not on_tri: continue
				var mid := (tris[i] + tris[i + 1] + tris[i + 2]) / 3.0
				# Confirmed meshes are exported clockwise from outside (export.py), so -n points outward; drafts need the ray test.
				var outward := -n if confirmed or _inside(tris, mid + n * 0.05) else n
				var face := ctx.model.face_at(id, outward, mid)
				if face.is_empty(): continue
				out.append({"t": t, "point": q, "face": face})
		out.sort_custom(func(x, y): return float(x.t) < float(y.t))
	_cand_key = key
	_cand = out
	return out


func _between(edge: Dictionary, t: float) -> Array:
	"""The two stops of the run Between boards makes from distance t along the edge: the nearest meeting each way,
	else the edge's end (no board at all: []). Each is {point, t, face}; an end carries no face."""
	var found := _candidates(edge)
	if found.is_empty(): return []
	var a: Vector3 = edge.a
	var b: Vector3 = edge.b
	var lo := {"point": a, "t": 0.0, "face": {}}
	var hi := {"point": b, "t": a.distance_to(b), "face": {}}
	for c in found:
		if float(c.t) <= t:
			lo = c
		else:
			hi = c
			break
	return [lo, hi]


func _set_between_stops(edge: Dictionary, screen: Vector2) -> void:
	"""The first click of Between boards: the stops where boards meet the edge each side of the click."""
	stops = _between(rows[0].edges[0], _t_on_edge(rows[0].edges[0], screen))
	_stops_set = true
	typing_stop = false


func _run_lines(edge: Dictionary, screen: Vector2) -> PackedVector3Array:
	"""What the click would take, for the hover."""
	if profiling() or edge.has("existing"): return ctx.model.edge_segments(edge)
	match current_run():
		"edge": return ctx.model.edge_segments(edge)
		"tangent":
			var out := PackedVector3Array()
			for e in _tangent_run(edge): out.append_array(ctx.model.edge_segments(e))
			return out
	var span := _between(edge, _t_on_edge(edge, screen))
	if span.is_empty(): return ctx.model.edge_segments(edge)
	return PackedVector3Array([Vector3(span[0].point), Vector3(span[1].point)])


func _picking_stops() -> bool:
	return stop_mode and _stoppable() and rows.size() == 1 and rows[0].kind == "edge" and rows[0].edges.size() == 1


func add_stop_at_point(point: Vector3, face: Dictionary = {}) -> bool:
	if not _picking_stops(): return false
	var edge: Dictionary = rows[0].edges[0]
	var a: Vector3 = edge.a
	var b: Vector3 = edge.b
	var length := a.distance_to(b)
	if length < 1e-6: return false
	var along := (b - a) / length
	var t := clampf((point - a).dot(along), 0.0, length)
	var on_edge := a + along * t
	if on_edge.distance_to(point) > 0.05:
		ctx.ui.show_rejection("That stop point isn't on the selected edge")
		return false
	for existing in stops:
		if absf(float(existing.t) - t) < 0.01:
			return false
	if stops.size() >= 2:        # a third click moves the nearer stop
		stops.remove_at(0 if absf(float(stops[0].t) - t) <= absf(float(stops[1].t) - t) else 1)
	stops.append({"point": on_edge, "t": t, "face": face.duplicate(true) if not face.is_empty() else {}})
	stops.sort_custom(func(x, y): return float(x.t) < float(y.t))
	typing_stop = false
	_stops_set = true
	ctx.ui.clear_rejection()
	_show_rows()
	return true


func _snap_stop(screen: Vector2) -> Dictionary:
	if not _picking_stops(): return {}
	var edge: Dictionary = rows[0].edges[0]
	var a: Vector3 = edge.a
	var b: Vector3 = edge.b
	var length := a.distance_to(b)
	if length < 1e-6: return {}
	var along := (b - a) / length
	# 1. If the cursor hits another board's face, intersect the edge with that face plane (ties the stop to it).
	var hit := ctx.pick.hit_board(screen)
	var hit_body: String = hit.get("body", "")
	if hit_body != "" and hit_body != edge.body and ctx.selection.in_context(hit_body) and not ctx.selection.is_hidden(hit_body):
		var n := Vector3(hit.normal).normalized()
		var denom := along.dot(n)
		if absf(denom) > 1e-5:
			var t := (Vector3(hit.point) - a).dot(n) / denom
			if t >= -0.01 and t <= length + 0.01:
				var face := ctx.model.face_at(hit_body, hit.normal, hit.point, hit.get("tri", -1))
				var q := a + along * clampf(t, 0.0, length)
				var tris := ctx.model.face_triangles(face) if not face.is_empty() else PackedVector3Array()
				for i in range(0, tris.size() - 2, 3):
					if Geometry3D.get_closest_point_to_segment(q, tris[i], tris[i + 1]).distance_to(q) < 0.01 or point_in_tri(q, tris[i], tris[i + 1], tris[i + 2]):
						return {"point": q, "face": face}
	# 2. If inference snaps to a point or guide near the cursor, project it onto the edge.
	var pt_snap := ctx.pick.point(screen, "", {}, true)
	if not pt_snap.is_empty() and pt_snap.get("kind", "") != "":
		var sp := Vector3(pt_snap.point)
		var t := (sp - a).dot(along)
		var q := a + along * clampf(t, 0.0, length)
		if sp.distance_to(q) <= 1.0 and t >= -0.01 and t <= length + 0.01:
			return {"point": q, "t": clampf(t, 0.0, length), "face": {}}
	# 3. Otherwise project the cursor ray directly onto the edge segment.
	var ray := ctx.pick.ray(screen)
	var near := Inference.closest_on_segment_to_ray(a, b, ray.origin, ray.direction)
	var t_ray := clampf((near - a).dot(along), 0.0, length)
	return {"point": a + along * t_ray, "t": t_ray, "face": {}}


func _stop_hover(screen: Vector2) -> void:
	var snap := _snap_stop(screen)
	if snap.is_empty():
		ctx.view.clear_preview()
		return
	var edge: Dictionary = rows[0].edges[0]
	var info := _edge_info(edge)
	var lines := PackedVector3Array()
	if not info.is_empty():
		var points := [snap.point]
		for stop in stops: points.append(stop.point)
		for p: Vector3 in points:
			var tick := 6.0
			lines.append_array([p, p + Vector3(info.faces[0].into) * tick, p, p + Vector3(info.faces[1].into) * tick])
	if stops.size() == 1:
		lines.append_array([Vector3(stops[0].point), Vector3(snap.point)])
	ctx.view.preview(PackedVector3Array(), "hover", lines, Palette.FILLET_AMBER)


func _show_stop_lines() -> void:
	if not _picking_stops(): return
	var edge: Dictionary = rows[0].edges[0]
	var info := _edge_info(edge)
	if not info.is_empty():
		var a: Vector3 = edge.a
		ctx.view.see_through(PackedVector3Array([a, a + Vector3(info.faces[0].into) * 6, a, a + Vector3(info.faces[1].into) * 6]), Palette.FILLET_BLUE)
	if stops.is_empty(): return
	var p0: Vector3 = stops[0].point
	var p1: Vector3 = stops[1].point if stops.size() == 2 else Vector3(edge.b)
	if stops.size() == 1 and p0.is_equal_approx(p1): p1 = Vector3(edge.a)
	ctx.view.dashed(PackedVector3Array([p0, p1]), Palette.FILLET_AMBER)


func _typed_stopped(spec: Dictionary) -> void:
	var name := _title()
	if not _picking_stops():
		ctx.ui.show_rejection("Pick one straight edge for a stopped %s" % _word())
		return
	if stops.is_empty():
		ctx.ui.show_rejection("Stopped %s: click at least one stop point along the edge first" % _word())
		return
	var edge: Dictionary = rows[0].edges[0]
	var info := _edge_info(edge)
	if edge.has("existing") or info.is_empty() or not _convex(info) or info.faces.any(func(f): return f.curved):
		ctx.ui.show_rejection("A stopped %s needs a straight outside edge between two flat faces" % _word())
		return
	var a: Vector3 = edge.a
	var b: Vector3 = edge.b
	var s0: Dictionary
	var s1: Dictionary
	if stops.size() == 2:
		s0 = stops[0]
		s1 = stops[1]
	else:
		var only_stop: Dictionary = stops[0]
		if float(only_stop.t) >= float(info.length) - 0.01:
			s0 = {"point": a, "t": 0.0, "face": {}}
			s1 = only_stop
		else:
			s0 = only_stop
			s1 = {"point": b, "t": float(info.length), "face": {}}
	if float(s1.t) - float(s0.t) <= 0.01:
		ctx.ui.show_rejection("Stopped %s: the stopped section has no length" % _word())
		return
	var target := {"body": edge.body, "a": Geo.arr3(a), "b": Geo.arr3(b)}
	var r: float = spec.size
	var action: Dictionary
	if profiling():
		action = _profile_op(info.faces[info.ref].ref, [target], spec)
	elif chamfer:
		action = {"type": "chamfer", "targets": [target], "size": r}
		if spec.has("size2"): action.merge({"kind": "distances", "size2": spec.size2})
		if spec.has("angle"): action.merge({"kind": "angle", "size2": spec.angle})
		if flip: action["flip"] = true
	else:
		action = {"type": "fillet", "targets": [target], "radius": r}
	if float(s0.t) > 0.01 or not s0.face.is_empty():
		action["stop_start"] = Geo.arr3(s0.point)
		if not s0.face.is_empty():
			action["stop_start_face"] = Geo.face_ref(s0.face.body, s0.face.normal, s0.face.point)
	if float(s1.t) < float(info.length) - 0.01 or not s1.face.is_empty():
		action["stop_end"] = Geo.arr3(s1.point)
		if not s1.face.is_empty():
			action["stop_end_face"] = Geo.face_ref(s1.face.body, s1.face.normal, s1.face.point)
	var ss := _setbacks(info, spec)
	if ss[0] >= info.faces[0].width or ss[1] >= info.faces[1].width:
		ctx.ui.show_rejection("The cut is wider than the face beside this edge")
		return
	if _on_one_copy([edge]): action["outside"] = true
	var prediction := _stopped_prediction(edge, info, spec, s0.point, s1.point)
	if ctx.document.append(action, prediction).is_empty(): return
	last_size[_size_key()] = r
	reset()


func _stopped_prediction(edge: Dictionary, info: Dictionary, spec: Dictionary, p0: Vector3, p1: Vector3) -> Dictionary:
	var seg_info := info.duplicate(true)
	seg_info["length"] = p0.distance_to(p1)
	var ss := _setbacks(seg_info, spec)
	var it := {"a": p0, "info": seg_info, "s": ss[0], "s1": ss[1]}
	var tris := ctx.model.triangles(edge.body)
	if profiling():
		if absf(info.faces[0].normal.dot(info.faces[1].normal)) > 0.01: return {}
		var stop_ends := [{"kind": "cap" if p0.distance_to(edge.a) < 0.01 else "stop"}, {"kind": "cap" if p1.distance_to(edge.b) < 0.01 else "stop"}]
		it.merge({"ri": info.ref, "w": ss[info.ref], "d": ss[1 - info.ref], "bearing": false})
		tris = _cut(tris, it)
		_append_reversed(tris, _profile_strip(it, stop_ends, Library.points(_entry().segments), false))
		return _draft([edge.body], tris, (p0 + p1) * 0.5)
	var dot_n: float = info.faces[0].normal.dot(info.faces[1].normal)
	if dot_n <= -0.999 or float(ss[0]) <= 0.0 or float(ss[1]) <= 0.0: return {}
	var actual_ends := [p0.distance_to(edge.a) < 0.01, p1.distance_to(edge.b) < 0.01]
	var ends := [{"kind": "cap" if actual_ends[0] else "stop"}, {"kind": "cap" if actual_ends[1] else "stop"}]
	tris = _cut(tris, it) if absf(dot_n) <= 0.01 else _cut_oblique(tris, it)
	if chamfer:
		_append_reversed(tris, _bevel(it, ends))
	else:
		var strip := _strip(it, spec.size, [{"kind": "stop"}, {"kind": "stop"}])
		var centre_line := p0 + _centre_offset(it, spec.size)
		for i in range(0, strip.size(), 3):
			var radial := (strip[i] + strip[i + 1] + strip[i + 2]) / 3.0 - centre_line
			radial -= Vector3(info.along) * radial.dot(info.along)
			_facing(tris, strip[i], strip[i + 1], strip[i + 2], -radial)
	for i in 2:
		var corner := p0 if i == 0 else p1
		var direction: Vector3 = info.along * (1.0 if i == 0 else -1.0)
		if chamfer:
			if not actual_ends[i]:
				_facing(tris, corner, corner + Vector3(info.faces[0].into) * ss[0], corner + Vector3(info.faces[1].into) * ss[1], -direction)
		else:
			var centre := corner + _centre_offset(it, spec.size)
			var fan_origin := centre if actual_ends[i] else corner
			var winding := direction if actual_ends[i] else -direction
			for k in ARC_STEPS:
				var a: Vector3 = centre + Vector3(info.faces[0].normal).slerp(info.faces[1].normal, float(k) / ARC_STEPS) * spec.size
				var b: Vector3 = centre + Vector3(info.faces[0].normal).slerp(info.faces[1].normal, float(k + 1) / ARC_STEPS) * spec.size
				_facing(tris, fan_origin, a, b, winding)
	return _draft([edge.body], tris, (p0 + p1) * 0.5)


static func _append_reversed(tris: PackedVector3Array, added: PackedVector3Array) -> void:
	"""Adds surfaces wound to face out, turned round: a confirmed mesh's triangles are clockwise from outside."""
	for i in range(0, added.size(), 3):
		tris.append_array([added[i], added[i + 2], added[i + 1]])


func _to_point(_key: String, _id: String) -> void:
	_show_strip() # This is a one-shot action, so release the option button.
	if rows.size() != 1 or rows[0].kind != "edge" or rows[0].edges.size() != 1:
		ctx.ui.show_rejection("Pick one straight edge to chamfer to a point")
		return
	var edge: Dictionary = rows[0].edges[0]
	var info := _edge_info(edge)
	if edge.has("existing") or info.is_empty() or not _convex(info) or info.faces.any(func(f): return f.curved):
		ctx.ui.show_rejection("A chamfer to a point needs a straight outside edge between two flat faces")
		return
	var width := minf(info.faces[0].width, info.faces[1].width)
	var target := {"body": edge.body, "a": Geo.arr3(edge.a), "b": Geo.arr3(edge.b)}
	var prediction := _point_prediction(edge, info, width)
	var action := {"type": "chamfer", "kind": "point", "targets": [target]}
	if _on_one_copy([edge]): action["outside"] = true
	if ctx.document.append(action, prediction).is_empty():
		return
	reset()


func _point_prediction(edge: Dictionary, info: Dictionary, width: float) -> Dictionary:
	var a: Vector3 = edge.a
	var along: Vector3 = info.along
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var p: Vector3 = a + f0.into * width
	var q: Vector3 = a + f1.into * width
	var normal := along.cross(q - p).normalized()
	if normal.dot(a - p) > 0.0: normal = -normal
	var eps := 1e-4
	var tris := _clip_out(ctx.model.triangles(edge.body), [
		[normal, normal.dot(p)],
		[f0.normal, Vector3(f0.normal).dot(a) + eps],
		[f1.normal, Vector3(f1.normal).dot(a) + eps],
		[-along, -along.dot(a) + eps],
		[along, along.dot(a) + info.length + eps],
	])
	tris.append_array(_bevel({"a": a, "info": info, "s": width, "s1": width}, [{ "kind": "flat" }, { "kind": "flat" }]))
	var wave := {"origin": (a + Vector3(edge.b)) * 0.5, "tris": tris,
		"is_new": false, "bodies": [edge.body], "attach": "drafts"}
	return {"pieces": [{"tris": tris, "style": "draft", "line_color": Palette.DRAFT_EDGE, "body_id": edge.body, "replace": true}], "wave": wave}


func _unique_edges() -> Array:
	var seen := {}
	var out := []
	for row in rows:
		for e in row.edges:
			var key: String = e.body + ":" + str(Geo.edge_key(e.a, e.b))
			if seen.has(key): continue
			seen[key] = true
			out.append(e)
	return out


func _edge_info(e: Dictionary) -> Dictionary:
	"""A straight edge between two faces: {along, length, faces: [{normal (outward), into (in the face, away from
	the edge), width (how far the face reaches across), curved (a curved face, its normal taken at the edge)}]};
	{} for a piece of a curve or an odd edge."""
	if e.has("existing"):
		return _existing_info(e.existing, e.body)
	var key := "%s:%s" % [e.body, Geo.edge_key(e.a, e.b)]
	if _infos != null and _infos.has(key): return _infos[key]
	var info := _read_edge_info(e)
	if _infos != null: _infos[key] = info
	return info


func _read_edge_info(e: Dictionary) -> Dictionary:
	var a: Vector3 = e.a
	var b: Vector3 = e.b
	var length := a.distance_to(b)
	if length < 1e-6 or _is_curve_piece(e): return {}
	var along := (b - a) / length
	var faces := []
	for f in ctx.model.adjacent_faces({"body": e.body, "a": a, "b": b}):
		var tris := ctx.model.face_triangles(f)
		if tris.is_empty(): continue
		var n: Vector3 = Vector3(f.normal).normalized()
		var curved := not Geo.flat(tris, n, f.point)
		var beside := _beside(tris, a, b) if curved else {}      # a curved face whole (T282) faces this way only at the edge
		if not beside.is_empty(): n = beside.normal
		if absf(n.dot(along)) > 0.01: continue
		var across := n.cross(along).normalized()
		var lo := INF
		var hi := -INF
		var centre := Vector3.ZERO
		for p in tris:
			var d := (p - a).dot(across)
			lo = minf(lo, d); hi = maxf(hi, d)
			centre += p
		centre /= tris.size()
		if (centre - a).dot(across) < 0.0: across = -across
		faces.append({"normal": n, "into": across, "width": hi - lo, "tris": tris, "ref": f, "curved": curved,
			"at": beside.get("at", a)})
	if faces.size() != 2: return {}
	if not _is_confirmed(e.body):
		var body_tris := ctx.model.triangles(e.body)
		var mid := (a + b) * 0.5
		for f in faces:          # outward: just off the face, beside the edge, is outside the board
			var probe: Vector3 = mid + f.into * minf(f.width * 0.5, 1.0) + f.normal * 0.05
			if f.curved: probe = f.at + f.normal * 0.01        # a curved face falls away from its tangent: probe on the facet itself
			if _inside(body_tris, probe): f.normal = -f.normal
	var ri := 0 if _reference_is_first(faces[0].normal, faces[1].normal) else 1       # the face a profile rides: Chamfer's upper one,
	if e.has("face"):                                                                  # or the face it was picked as
		for i in 2:
			if Vector3(faces[i].ref.normal).dot(Vector3(e.face.normal)) > 0.99: ri = i
	if profiling() and flip: ri = 1 - ri
	if faces[0].curved != faces[1].curved: ri = 1 if faces[0].curved else 0           # a profile rides only the flat face beside a curved one (T282)
	return {"along": along, "length": length, "faces": faces, "ref": ri}


func _is_confirmed(body: String) -> bool:
	"""Whether `body` on screen is FreeCAD's confirmed export (wound clockwise from outside, export.py). A live draft
	has no face runs and may have mixed winding, so it keeps the inside-the-board ray test."""
	if _confirmed != null and _confirmed.has(body): return _confirmed[body]
	var ok := not ctx.model.face_runs(body).is_empty()
	if _confirmed != null: _confirmed[body] = ok
	return ok


static func _beside(tris: PackedVector3Array, a: Vector3, b: Vector3) -> Dictionary:
	"""The face's triangles along the edge a-b (two corners on it): {normal (area-weighted, outward for a confirmed
	clockwise-wound mesh), at (the centre of the largest one)}; {} if none lie along it."""
	var sum := Vector3.ZERO
	var at := Vector3.ZERO
	var biggest := 0.0
	for i in range(0, tris.size() - 2, 3):
		var on := 0
		for k in 3:
			var p := tris[i + k]
			if p.distance_to(Geometry3D.get_closest_point_to_segment(p, a, b)) < 0.01: on += 1
		if on < 2: continue
		var n := (tris[i + 2] - tris[i]).cross(tris[i + 1] - tris[i])       # clockwise from outside = outward
		sum += n
		if n.length() > biggest:
			biggest = n.length()
			at = (tris[i] + tris[i + 1] + tris[i + 2]) / 3.0
	if sum.length_squared() < 1e-12: return {}
	return {"normal": sum.normalized(), "at": at}


func _setback(info: Dictionary, r: float) -> float:
	"""How far along each face the rounding reaches: r × tan(half the turn between the faces)."""
	var turn := acos(clampf(info.faces[0].normal.dot(info.faces[1].normal), -1.0, 1.0))
	return r * tan(turn * 0.5)


func _setbacks(info: Dictionary, spec: Dictionary) -> Array:
	"""How far along each of the edge's two faces (in `info.faces` order) the cut reaches: a fillet's setback on both;
	a chamfer's first distance on the reference face (flipped by Tab), the other distance or the angle's on the other."""
	if profiling():          # the width along the face it rides, the depth along the other
		var w: float = spec.size
		var d: float = spec.get("size2", w)
		return [w, d] if info.ref == 0 else [d, w]
	if not chamfer:
		var s := _setback(info, spec.size)
		return [s, s]
	var first_is_0 := _reference_is_first(info.faces[0].normal, info.faces[1].normal) != flip
	var other: float = spec.size
	if spec.has("size2"): other = spec.size2
	elif spec.has("angle"):
		var theta := deg_to_rad(spec.angle)
		var turn := acos(clampf(info.faces[0].normal.dot(info.faces[1].normal), -1.0, 1.0))
		other = spec.size * sin(theta) / sin(PI - turn + theta)         # the triangle's law of sines
	return [spec.size, other] if first_is_0 else [other, spec.size]


static func _reference_is_first(n0: Vector3, n1: Vector3) -> bool:
	"""Whether face 0 is the reference face: the larger outward normal by z, then y, then x (the worker's rule)."""
	for k in [2, 1, 0]:
		if absf(n0[k] - n1[k]) > 1e-6: return n0[k] > n1[k]
	return true


func _is_curved(face: Dictionary) -> bool:
	"""Whether a picked face is curved (a hole's wall, T282): a profile can't ride it."""
	var tris := ctx.model.face_triangles(face)
	return not tris.is_empty() and not Geo.flat(tris, Vector3(face.normal), Vector3(face.point))


func _smooth(e: Dictionary) -> bool:
	"""Whether a curved face meets the other face along this edge without a turn (a rounding's tangent line, T282):
	there is no corner there to round or chamfer."""
	var info := _edge_info(e)
	if info.is_empty() or e.has("existing") or not info.faces.any(func(f): return f.curved): return false
	return info.faces[0].normal.dot(info.faces[1].normal) > 0.999


func _convex(info: Dictionary) -> bool:
	return info.faces[0].into.dot(info.faces[1].normal) < 0.0


static func _inside(tris: PackedVector3Array, p: Vector3) -> bool:
	"""Inside the closed mesh: a skew ray from p crosses it an odd number of times."""
	var ray := Vector3(0.5772, 0.6131, 0.5397).normalized()
	var hits := 0
	for i in range(0, tris.size(), 3):
		if Geometry3D.ray_intersects_triangle(p, ray, tris[i], tris[i + 1], tris[i + 2]) != null: hits += 1
	return hits % 2 == 1


func _too_big(e: Dictionary, spec: Dictionary, all: Array) -> float:
	"""The room the radius doesn't fit in on this edge (mm), or -1 when it fits (or only FreeCAD can tell): the
	narrower face beside it, halved when the edge across that face is being rounded too."""
	var info := _edge_info(e)
	if info.is_empty(): return -1.0
	var ss := _setbacks(info, spec)
	for fi in 2:
		var f: Dictionary = info.faces[fi]
		var room: float = f.width
		for other in all:
			if other == e or other.body != e.body: continue
			var oa: Vector3 = other.a
			var od := (Vector3(other.b) - oa).normalized()
			if absf(od.dot(info.along)) < 0.999: continue
			if absf((oa - Vector3(e.a)).dot(f.normal)) < 0.01 and absf((oa - Vector3(e.a)).dot(f.into) - f.width) < 0.01:
				room = f.width * 0.5
		if ss[fi] >= room - 1e-6: return room
	return -1.0


func _is_curve_piece(e: Dictionary) -> bool:
	var segs := ctx.model.edges(e.body)
	var a: Vector3 = e.a
	var b: Vector3 = e.b
	var d := (b - a).normalized()
	for i in range(0, segs.size(), 2):
		var p := segs[i]
		var q := segs[i + 1]
		if Geo.edge_key(p, q) == Geo.edge_key(a, b): continue
		if p.distance_to(a) < 0.01 or p.distance_to(b) < 0.01 or q.distance_to(a) < 0.01 or q.distance_to(b) < 0.01:
			var angle := rad_to_deg(acos(clampf(absf((q - p).normalized().dot(d)), -1.0, 1.0)))
			if angle > 0.5 and angle < CURVE_DEG: return true
	return false


static func _chains(segs: PackedVector3Array) -> Array:
	"""Feature pieces grouped into edges: pieces meeting end to end at a shallow angle are one curve."""
	var n := segs.size() / 2
	var parent := range(n)
	var find := func(i: int, f) -> int:
		while parent[i] != i: i = parent[i]
		return i
	for i in n:
		for j in range(i + 1, n):
			var shared := false
			for p in [segs[2 * i], segs[2 * i + 1]]:
				for q in [segs[2 * j], segs[2 * j + 1]]:
					if p.distance_to(q) < 0.01: shared = true
			if not shared: continue
			var di := (segs[2 * i + 1] - segs[2 * i]).normalized()
			var dj := (segs[2 * j + 1] - segs[2 * j]).normalized()
			var angle := rad_to_deg(acos(clampf(absf(di.dot(dj)), 0.0, 1.0)))
			if angle > 0.5 and angle < CURVE_DEG:
				parent[find.call(i, find)] = find.call(j, find)
	var roots := {}
	for i in n: roots[find.call(i, find)] = true
	return roots.keys()


# ---------------- Profile cut and Profile add (H361) ----------------

func _profile_plan(edges: Array, spec: Dictionary) -> Dictionary:
	"""Which edges take the profile and how they group: {groups: [{face (the reference face), edges, concave}], notes, refusals}.
	An edge runs along a flat reference face (the upper one, or the one it was picked as, Tab flips). The worker's refusals
	come back as `refusals`, in its words: Profile add takes inside corners only, and one op takes edges of one kind (all
	outside or all inside); `notes` are edges left out (no flat face, won't fit)."""
	var additive := profile == "add"
	var notes := []
	var refusals := []
	var groups := {}
	var kinds_of := {}                  # body -> {concave: true} for each kind of corner among its edges
	var w: float = spec.size
	var n_curved := 0
	var n_smooth := 0
	var too_big := {}
	var outside_on := {}
	for e in edges:
		if _smooth(e):
			n_smooth += 1
			continue
		var info := _edge_info(e)
		var ref: Dictionary
		var concave := false
		if info.is_empty():
			if not e.has("face") or _is_curved(e.face):
				n_curved += 1
				continue
			ref = e.face             # a piece of a curved edge of a picked face: the face is the reference; FreeCAD judges the rest
		else:
			concave = not _convex(info)
			if additive and not concave:
				outside_on[e.body] = true
				continue
			var room := _too_big(e, spec, edges)
			if room >= 0.0:
				var key := [e.body, snappedf(room, 0.001)]
				too_big[key] = too_big.get(key, 0) + 1
				continue
			ref = info.faces[info.ref].ref
		var gk: String = "%s:%s" % [e.body, str(Geo.arr3(Vector3(ref.normal).snapped(Vector3.ONE * 0.001))) + str(snappedf(Vector3(ref.normal).dot(ref.point), 0.01))]
		if e.has("existing"): gk += ":" + e.existing.feature        # a profile already there is resized by itself
		if not groups.has(gk): groups[gk] = {"face": ref, "edges": [], "kinds": {}}
		groups[gk].edges.append(e)
		groups[gk].kinds[concave] = true
		if not kinds_of.has(e.body): kinds_of[e.body] = {}
		kinds_of[e.body][concave] = true
	var out := []
	var mixed := {}
	for body in kinds_of:
		if not additive and kinds_of[body].size() > 1:
			mixed[body] = true
			refusals.append("the edges of %s mix outside and inside corners: run the profile along one kind at a time" % ctx.model.board_name(body))
	for gk in groups:
		var g: Dictionary = groups[gk]
		if mixed.has(g.face.body): continue
		g["concave"] = g.kinds.has(true)
		out.append(g)
	for body in outside_on:
		refusals.append("profile_add fills an inside corner, but an edge of %s is an outside one" % ctx.model.board_name(body))
	notes.append_array(refusals)
	if n_smooth > 0:
		notes.append("%d edge%s where the faces meet smoothly left out" % [n_smooth, "" if n_smooth == 1 else "s"])
	if n_curved > 0:
		notes.append("%d edge%s with no flat face beside %s left out" % [n_curved, "" if n_curved == 1 else "s", "it" if n_curved == 1 else "them"])
	for key in too_big:
		var n: int = too_big[key]
		notes.append("%s won't fit %d edge%s of %s: the face beside %s only %s across" % [ctx.ui.format_length(w), n,
			"" if n == 1 else "s", ctx.model.board_name(key[0]), "it is" if n == 1 else "them is", ctx.ui.format_length(key[1])])
	return {"groups": out, "notes": notes, "refusals": refusals}


func _refused_at_pick(new_row_index: int) -> bool:
	"""A pick that the worker would refuse (an outside edge for Profile add, outside and inside edges mixed) comes straight
	out again with the worker's reason, in red (G10); false when the pick stays."""
	if not profiling() or new_row_index < 0 or new_row_index >= rows.size(): return false
	var plan := _profile_plan(_unique_edges(), {"size": 0.001})
	if plan.refusals.is_empty(): return false
	rows.remove_at(new_row_index)
	ctx.ui.show_rejection("%s: %s" % [_title(), "; ".join(plan.refusals)])
	return true


func _profile_op(face: Dictionary, targets: Array, spec: Dictionary) -> Dictionary:
	var entry := _entry()
	var op := {"type": "profile_" + profile, "face": Geo.face_ref(face.body, face.normal, face.point), "targets": targets,
		"profile": {"name": entry.name, "segments": entry.segments}}
	if spec.has("size2"): op.merge({"width": spec.size, "depth": spec.size2})
	else: op["size"] = spec.size
	return op


func _typed_profile(spec: Dictionary) -> void:
	var name := _title()
	var entry := _entry()
	var plan := _profile_plan(_unique_edges(), spec)
	if plan.groups.is_empty():
		ctx.ui.show_rejection("%s: nothing to run the %s profile along. %s" % [name, entry.name, "; ".join(plan.notes)])
		return
	var group_id := ""
	for g in plan.groups:
		var body := _profile_op(g.face, g.edges.map(func(e): return {"body": e.body, "a": Geo.arr3(e.a), "b": Geo.arr3(e.b)}), spec)
		if _on_one_copy(g.edges): body["outside"] = true
		if group_id != "": body["undo_group"] = group_id
		var added := ctx.document.append(body, {} if g.edges.any(func(e): return e.has("existing")) else _profile_prediction(g.edges, spec, entry))
		if added.is_empty(): return
		if group_id == "": group_id = added.id
	last_size[_size_key()] = spec.size
	reset()
	if not plan.notes.is_empty():
		ctx.ui.show_status("%s: left out what doesn't take it. %s" % [name, "; ".join(plan.notes)])


func _profile_items(edges: Array, spec: Dictionary) -> Array:
	"""The straight right-angle edges the draft can sweep (cut: outside corners, add: inside), each with the face it
	rides, the profile's width along that face and its depth along the other."""
	var items := []
	for e in edges:
		var info := _edge_info(e)
		if info.is_empty() or absf(info.faces[0].normal.dot(info.faces[1].normal)) > 0.01: continue
		var convex := _convex(info)
		if profile == "add" and convex: continue
		var ss := _setbacks(info, spec)
		var ri: int = info.ref
		# an inside edge cut is the bottom-bearing router bit: it cuts down into the face it rides, up to the wall
		items.append({"a": Vector3(e.a), "info": info, "s": ss[0], "s1": ss[1], "ri": ri, "w": ss[ri], "d": ss[1 - ri], "bearing": profile == "cut" and not convex})
	return items


func _profile_prediction(edges: Array, spec: Dictionary, entry: Dictionary) -> Dictionary:
	var body: String = edges[0].body
	var tris := ctx.model.triangles(body)
	var curve := Library.points(entry.segments)
	if profile == "add": curve = Library.reflect(curve)
	var items := _profile_items(edges, spec)
	tris = profiled(tris, items, curve, profile == "add")
	var first: Dictionary = edges[0]
	return _draft([body], tris, (Vector3(first.a) + Vector3(first.b)) * 0.5)


func _draft(bodies: Array, tris: PackedVector3Array, origin: Vector3) -> Dictionary:
	"""One board's draft: its triangles after the cut, and the wave from where it was cut."""
	return {"pieces": [{"tris": tris, "style": "draft", "line_color": Palette.DRAFT_EDGE, "body_id": bodies[0], "replace": true}],
		"wave": {"origin": origin, "tris": tris, "is_new": false, "bodies": bodies, "attach": "drafts"}}


static func profiled(tris: PackedVector3Array, items: Array, curve: PackedVector2Array, additive: bool) -> PackedVector3Array:
	"""The board's triangles with the profile swept along each straight right-angle edge (H361): Profile cut takes the
	corner strip out of the board's own triangles and adds the curve's surface; Profile add only adds the moulding. The
	curve is in the unit square (x along the face it rides, y along the other face, from the edge). Where two edges meet
	the strips mitre; a lone end is closed by a flat cap."""
	var out := tris
	if not additive:
		for it in items: out = _cut_bearing(out, it) if it.bearing else _cut(out, it)
	var ends := _ends(items, -1.0)
	for i in items.size(): out.append_array(_profile_strip(items[i], ends[i], curve, additive))
	return out


static func _profile_point(it: Dictionary, p: Vector2, along: float) -> Vector3:
	return Vector3(it.a) + Vector3(it.info.faces[it.ri].into) * (p.x * it.w) + _depth_dir(it) * (p.y * it.d) + Vector3(it.info.along) * along


static func _depth_dir(it: Dictionary) -> Vector3:
	"""Which way the profile's y runs: along the other face, or (a bottom-bearing cut) down into the face it rides."""
	if it.bearing: return -Vector3(it.info.faces[it.ri].normal)
	return it.info.faces[1 - it.ri].into


static func _cut_bearing(tris: PackedVector3Array, it: Dictionary) -> PackedVector3Array:
	"""The triangles with the bearing cut's box (W along the face it rides from the wall, D down into it, the edge's length)
	taken out: only what lies on or in that box, so the wall above stays."""
	var a: Vector3 = it.a
	var ride: Vector3 = it.info.faces[it.ri].into
	var down: Vector3 = _depth_dir(it)
	var along: Vector3 = it.info.along
	var eps := 1e-4
	return _clip_out(tris, [[ride, ride.dot(a) + it.w], [-ride, -ride.dot(a) + eps], [down, down.dot(a) + it.d], [-down, -down.dot(a) + eps],
		[-along, -along.dot(a) + eps], [along, along.dot(a) + it.info.length + eps]])


static func _profile_strip(it: Dictionary, ends: Array, curve: PackedVector2Array, additive: bool) -> PackedVector3Array:
	var out := PackedVector3Array()
	var f_ride: Dictionary = it.info.faces[it.ri]
	var f_other: Dictionary = it.info.faces[1 - it.ri]
	var length: float = it.info.length
	var span: Vector3 = Vector3(it.info.along) * length
	for k in curve.size() - 1:
		var p0 := _profile_point(it, curve[k], 0.0)
		var p1 := _profile_point(it, curve[k + 1], 0.0)
		var t := curve[k + 1] - curve[k]
		var toward := Vector2(-t.y, t.x)          # to the side the corner is on (Profile cut), away from it for Profile add: the room
		var dir: Vector3 = Vector3(f_ride.into) * (toward.x * it.w) + _depth_dir(it) * (toward.y * it.d)
		if dir.length() < 1e-9: continue
		for half in [[p0, p1, p1 + span], [p0, p1 + span, p0 + span]]:
			var poly: Array = half
			for e in 2:
				if ends[e].kind == "mitre": poly = _clip(poly, -ends[e].m, -Vector3(ends[e].m).dot(ends[e].v))
			var fan := PackedVector3Array()
			_fan(poly, fan)
			for i in range(0, fan.size(), 3): _facing(out, fan[i], fan[i + 1], fan[i + 2], dir)
	if it.bearing:                 # the wall carries on down to the cavity's bottom: a face looking into the room
		var down: Vector3 = _depth_dir(it) * it.d
		_facing(out, it.a, it.a + down, it.a + down + span, Vector3(f_ride.into))
		_facing(out, it.a, it.a + down + span, it.a + span, Vector3(f_ride.into))
	for e in 2:                    # a lone end: what the strip square held that stays (cut) or what the moulding fills (add)
		if not ends[e].kind in ["cap", "stop"]: continue
		var at := 0.0 if e == 0 else length
		var cavity: bool = it.bearing or ends[e].kind == "stop"
		var corner_side: bool = additive or cavity            # the cap is the moulding, or the cavity's end, not the board left
		var poly2 := PackedVector2Array([Vector2(0, 0)]) + curve if corner_side else curve.duplicate()
		if not corner_side: poly2.append(Vector2(1, 1))
		var tri := Geometry2D.triangulate_polygon(poly2)
		for i in range(0, tri.size(), 3):
			_facing(out, _profile_point(it, poly2[tri[i]], at), _profile_point(it, poly2[tri[i + 1]], at), _profile_point(it, poly2[tri[i + 2]], at),
				Vector3(it.info.along) * (1.0 if e == 1 else -1.0) * (-1.0 if cavity else 1.0))
	return out


# ---------------- the cues (G13) ----------------

func _profile_cue(p: Dictionary) -> void:
	"""Hovering for a profile: the edge blue, the face it would ride tinted with an arrow, the cross-section on the edge."""
	ctx.view.clear_see_through()
	var edge_ref: Dictionary = p.edge if p.has("edge") else {}
	if p.has("face"):
		ctx.view.preview(ctx.model.face_triangles(p.face), "hover")
		return
	var info := _edge_info(edge_ref)
	if info.is_empty():
		ctx.view.preview(PackedVector3Array(), "hover", PackedVector3Array([edge_ref.a, edge_ref.b]), Palette.FILLET_BLUE)
		return
	var ride: Dictionary = info.faces[info.ref]
	var g := minf(8.0, minf(ride.width, info.faces[1 - info.ref].width) * 0.8)
	var mid: Vector3 = (Vector3(edge_ref.a) + Vector3(edge_ref.b)) * 0.5
	var item := {"a": mid, "info": info, "ri": info.ref, "w": g, "d": g, "bearing": profile == "cut" and not _convex(info)}
	var curve := Library.points(_entry().segments)
	if profile == "add": curve = Library.reflect(curve)
	var glyph := PackedVector3Array()
	for k in curve.size() - 1:
		glyph.append_array([_profile_point(item, curve[k], 0.0), _profile_point(item, curve[k + 1], 0.0)])
	# the arrow on the face it rides, pointing at the edge: "the router's base rides here"
	var into: Vector3 = ride.into
	var tail: Vector3 = mid + into * g * 1.8 + Vector3(ride.normal) * 0.05
	var tip: Vector3 = mid + into * g * 0.5 + Vector3(ride.normal) * 0.05
	var side: Vector3 = Vector3(ride.normal).cross(into).normalized() * g * 0.15
	var arrow := PackedVector3Array([tail, tip, tip, tip + into * g * 0.25 + side, tip, tip + into * g * 0.25 - side])
	var lines := PackedVector3Array([edge_ref.a, edge_ref.b])
	lines.append_array(arrow)
	ctx.view.preview(ctx.model.face_triangles(ride.ref), "hover", lines, Palette.FILLET_BLUE)
	ctx.view.see_through(glyph, Color(Palette.CUT, 1.0) if profile == "cut" else Palette.FILLET_AMBER)


# ---------------- the draft (G01) ----------------

func _edge_prediction(edges: Array, spec: Dictionary) -> Dictionary:
	var by_body := {}
	for e in edges:
		if not by_body.has(e.body): by_body[e.body] = []
		by_body[e.body].append(e)
	var pieces := []
	var all := PackedVector3Array()
	var r: float = spec.size
	for body in by_body:
		var tris := ctx.model.triangles(body)
		var items := []
		for e in by_body[body]:
			var info := _edge_info(e)
			if info.is_empty() or not _convex(info): continue
			if info.faces.any(func(f): return f.get("curved", false)): continue        # the draft cuts flat faces; FreeCAD answers for a curved one
			var ss := _setbacks(info, spec)
			# a chamfer's draft is for square edges; FreeCAD's answer handles the rest
			if chamfer and absf(info.faces[0].normal.dot(info.faces[1].normal)) > 0.01: continue
			var it := {"a": Vector3(e.a), "info": info, "s": ss[0], "s1": ss[1]}
			if e.has("existing"):
				var old_ss := _old_setbacks(e.existing, info)
				it["old_s"] = old_ss[0]
				it["old_s1"] = old_ss[1]
			items.append(it)
		tris = chamfered(tris, items) if chamfer else rounded(tris, items, r)
		pieces.append({"tris": tris, "style": "draft", "line_color": Palette.DRAFT_EDGE, "body_id": body, "replace": true})
		all.append_array(tris)
	var first: Dictionary = edges[0]
	var wave := {"origin": (Vector3(first.a) + Vector3(first.b)) * 0.5, "tris": all,
		"is_new": false, "bodies": by_body.keys(), "attach": "drafts"}
	return {"pieces": pieces, "wave": wave}


static func chamfered(tris: PackedVector3Array, items: Array) -> PackedVector3Array:
	"""The board's triangles with straight square convex edges bevelled (H356). items: {a, info, s, s1} where s is how far
	the bevel reaches along face 0 and s1 along face 1. Each edge's corner strip is cut out first, as for `rounded`;
	then each flat bevel is added, its ends a mitre where another bevel meets it and otherwise a small closing triangle."""
	var out := tris
	for it in items: out = _cut(out, it)
	for it in items: out.append_array(_restore_shrunk(it))
	var ends := _ends(items, -1.0)
	for i in items.size(): out.append_array(_bevel(items[i], ends[i]))
	return out


static func _bevel(it: Dictionary, ends: Array) -> PackedVector3Array:
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var a0: Vector3 = Vector3(f0.into) * it.s
	var a1: Vector3 = Vector3(f1.into) * it.s1
	var out := PackedVector3Array()
	var span: Vector3 = info.along * info.length
	var p0: Vector3 = a + a0
	var p1: Vector3 = a + a1
	var outward: Vector3 = Vector3(f0.normal) + Vector3(f1.normal)
	for half in [[p0, p1, p1 + span], [p0, p1 + span, p0 + span]]:
		var poly: Array = half
		for e in 2:
			if ends[e].kind == "mitre": poly = _clip(poly, -ends[e].m, -Vector3(ends[e].m).dot(ends[e].v))
		var fan := PackedVector3Array()
		_fan(poly, fan)
		for i in range(0, fan.size(), 3): _facing(out, fan[i], fan[i + 1], fan[i + 2], outward)
	for e in 2:                 # a lone end: the end face's corner square, less the bevel, is the triangle left
		if ends[e].kind != "cap": continue
		var c: Vector3 = a + (info.along * info.length if e == 1 else Vector3.ZERO)
		_facing(out, c + a0, c + a1, c + a0 + a1, info.along * (1.0 if e == 1 else -1.0))
	return out


static func _facing(out: PackedVector3Array, p: Vector3, q: Vector3, w: Vector3, dir: Vector3) -> void:
	"""One triangle, wound so its front faces `dir`."""
	if (q - p).cross(w - p).dot(dir) < 0.0: out.append_array([p, w, q])
	else: out.append_array([p, q, w])


static func rounded(tris: PackedVector3Array, items: Array, r: float) -> PackedVector3Array:
	"""The board's triangles with straight convex edges rounded (H328). items: {a, info (from _edge_info), s}. Every
	edge's corner strip is cut out of the board's own triangles first, so no strip is ever clipped by a neighbour's cut;
	then each edge's rounded strip is added, its ends finished by what meets there: alone, a flat cap; two rounded
	edges, a mitre where the strips meet; three at right angles, the strips stop short and a sphere patch closes the corner."""
	var out := tris
	for it in items: out = _cut(out, it)
	for it in items: out.append_array(_restore_shrunk(it))
	var ends := _ends(items, r)
	var patched := {}
	for i in items.size():
		out.append_array(_strip(items[i], r, ends[i]))
		for e in ends[i]:
			if e.kind != "sphere": continue
			var key := str(e.c.snapped(Vector3.ONE * 0.01))
			if patched.has(key): continue
			patched[key] = true
			out.append_array(_patch(e.c, e.n, r))
	return out


static func _end_point(it: Dictionary, k: int) -> Vector3:
	var a: Vector3 = it.a
	return a if k == 0 else a + it.info.along * it.info.length


static func _centre_offset(it: Dictionary, r: float) -> Vector3:
	"""From a point on the edge to the matching point on the rounding's axis."""
	return it.info.faces[0].into * it.s - it.info.faces[0].normal * r


static func _ends(items: Array, r: float) -> Array:
	"""How each edge's two ends finish: [{kind: "cap"}] | [{kind: "mitre", v, m}] (the strip keeps the side of the plane
	through v that m points to) | [{kind: "sphere", trim, c, n}] (stops `trim` short; a sphere patch of radius r about c,
	its three outward normals n, fills the corner)."""
	var out := []
	for it in items: out.append([{"kind": "cap"}, {"kind": "cap"}])
	for i in items.size():
		var it: Dictionary = items[i]
		for k in 2:
			var v := _end_point(it, k)
			var u: Vector3 = it.info.along * (1.0 if k == 0 else -1.0)          # from v, along the edge
			var near := []
			for j in items.size():
				if j == i: continue
				for kj in 2:
					if _end_point(items[j], kj).distance_to(v) < 0.01:
						near.append({"it": items[j], "u": items[j].info.along * (1.0 if kj == 0 else -1.0)})
			if near.size() == 1:
				var o: Dictionary = near[0]
				if u.dot(o.u) > 0.99 or not _share_face(it, o.it): continue
				out[i][k] = {"kind": "mitre", "v": v, "m": (u - o.u).normalized()}
			elif near.size() == 2:
				var sp := _corner_sphere(it, u, near, v, r)
				if not sp.is_empty(): out[i][k] = sp
	return out


static func _share_face(a: Dictionary, b: Dictionary) -> bool:
	for fa in a.info.faces:
		for fb in b.info.faces:
			if Vector3(fa.normal).dot(fb.normal) > 0.99: return true
	return false


static func _corner_sphere(it: Dictionary, u: Vector3, near: Array, v: Vector3, r: float) -> Dictionary:
	"""Three rounded edges meeting at right angles on a square corner (every dihedral 90°): {kind: "sphere", ...}; else {}."""
	var us := [u, near[0].u, near[1].u]
	var all := [it, near[0].it, near[1].it]
	for x in 3:
		if absf(all[x].s - r) > 1e-3: return {}
		for y in range(x + 1, 3):
			if absf(Vector3(us[x]).dot(us[y])) > 0.01: return {}
	var ns := []
	for e in all:
		for f in e.info.faces:
			var known := false
			for n in ns:
				if Vector3(n).dot(f.normal) > 0.99: known = true
			if not known: ns.append(Vector3(f.normal))
	if ns.size() != 3: return {}
	for x in 3:
		for y in range(x + 1, 3):
			if absf(Vector3(ns[x]).dot(ns[y])) > 0.01: return {}
	var c: Vector3 = v - r * (ns[0] + ns[1] + ns[2])
	var trim: float = (c - (v + _centre_offset(it, r))).dot(u)
	if trim < 0.0: return {}
	return {"kind": "sphere", "trim": trim, "c": c, "n": ns}


static func _cut(tris: PackedVector3Array, it: Dictionary) -> PackedVector3Array:
	"""The triangles with the edge's corner strip (within max(s, old_s) of the edge along both faces, the edge's whole length) cut away."""
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var s: float = maxf(float(it.s), float(it.get("old_s", 0.0)))
	var s1: float = maxf(float(it.get("s1", it.s)), float(it.get("old_s1", 0.0)))
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var eps := 1e-4
	return _clip_out(tris, [[f0.into, f0.into.dot(a) + s], [f1.into, f1.into.dot(a) + s1],
		[-info.along, -info.along.dot(a) + eps], [info.along, info.along.dot(a) + info.length + eps]])


static func _cut_oblique(tris: PackedVector3Array, it: Dictionary) -> PackedVector3Array:
	"""Cut a stopped wedge along an oblique planar convex corner using the chord plane through the two setbacks (H717)."""
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var s: float = maxf(float(it.s), float(it.get("old_s", 0.0)))
	var s1: float = maxf(float(it.s1), float(it.get("old_s1", 0.0)))
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var q0: Vector3 = a + Vector3(f0.into) * s
	var q1: Vector3 = a + Vector3(f1.into) * s1
	var c_n: Vector3 = Vector3(info.along).cross(q1 - q0)
	if c_n.length_squared() < 1e-12: return tris
	c_n = c_n.normalized()
	if c_n.dot(a - q0) < 0.0: c_n = -c_n
	var eps := 1e-4
	return _clip_out(tris, [[-c_n, -c_n.dot(q0)],
		[-info.along, -info.along.dot(a) + eps], [info.along, info.along.dot(a) + info.length + eps]])


static func _restore_shrunk(it: Dictionary) -> PackedVector3Array:
	"""When an existing fillet/chamfer shrinks to a smaller radius/size, fill the flat face strips between the new and old setbacks (G13)."""
	var out := PackedVector3Array()
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var span: Vector3 = Vector3(info.along) * float(info.length)
	var pairs := [[0, float(it.s), float(it.get("old_s", 0.0))], [1, float(it.get("s1", it.s)), float(it.get("old_s1", 0.0))]]
	for p in pairs:
		var new_s: float = p[1]
		var old_s: float = p[2]
		if old_s <= new_s + 1e-4: continue
		var f: Dictionary = info.faces[p[0]]
		var p0: Vector3 = a + Vector3(f.into) * new_s
		var p1: Vector3 = a + Vector3(f.into) * old_s
		_facing(out, p0, p1, p1 + span, Vector3(f.normal))
		_facing(out, p0, p1 + span, p0 + span, Vector3(f.normal))
	return out


static func _clip_out(tris: PackedVector3Array, planes: Array) -> PackedVector3Array:
	"""The triangles with the convex region n · p <= c for every [n, c] in planes cut away."""
	var out := PackedVector3Array()
	var n_planes := planes.size()
	for i in range(0, tris.size(), 3):
		var p0 := tris[i]; var p1 := tris[i + 1]; var p2 := tris[i + 2]
		var outside := false
		for k in n_planes:
			var n: Vector3 = planes[k][0]
			var c: float = planes[k][1]
			if n.dot(p0) >= c and n.dot(p1) >= c and n.dot(p2) >= c:
				outside = true
				break
		if outside:
			out.append(p0); out.append(p1); out.append(p2)
			continue
		var pieces := PackedVector3Array()
		var inside: Array = [p0, p1, p2]
		for k in n_planes:
			_fan(_clip(inside, -planes[k][0], -planes[k][1]), pieces)
			inside = _clip(inside, planes[k][0], planes[k][1])
			if inside.size() < 3: break
		if inside.size() < 3:
			out.append(p0); out.append(p1); out.append(p2)
		else:
			out.append_array(pieces)
	return out


static func _strip(it: Dictionary, r: float, ends: Array) -> PackedVector3Array:
	"""The edge's rounded strip, its ends finished as `ends` says."""
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var along: Vector3 = info.along
	var length: float = info.length
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var off := _centre_offset(it, r)
	var t0: float = ends[0].trim if ends[0].kind == "sphere" else 0.0
	var t1: float = length - ends[1].trim if ends[1].kind == "sphere" else length
	var out := PackedVector3Array()
	var span: Vector3 = along * (t1 - t0)
	for k in ARC_STEPS:
		var d0: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k) / ARC_STEPS)
		var d1: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k + 1) / ARC_STEPS)
		var p0: Vector3 = a + off + d0 * r + along * t0
		var p1: Vector3 = a + off + d1 * r + along * t0
		var poly_a: Array = [p0, p1, p1 + span]
		var poly_b: Array = [p0, p1 + span, p0 + span]
		for half in [poly_a, poly_b]:
			var poly: Array = half
			for e in 2:
				if ends[e].kind == "mitre": poly = _clip(poly, -ends[e].m, -Vector3(ends[e].m).dot(ends[e].v))
			_fan(poly, out)
	for e in 2:                                                   # a lone end: the flat cap
		if ends[e].kind != "cap": continue
		var centre: Vector3 = a + along * (0.0 if e == 0 else length) + off
		var prev := Vector3.ZERO
		for k in ARC_STEPS + 1:
			var d: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k) / ARC_STEPS)
			var p: Vector3 = centre + d * r
			if k > 0: out.append_array([centre, prev, p])
			prev = p
	return out


static func _patch(c: Vector3, n: Array, r: float) -> PackedVector3Array:
	"""The sphere's octant about c between the three outward normals n, in rows whose edges match the strips' arcs."""
	var N := ARC_STEPS
	var rows := []
	for i in N + 1:
		var row := []
		var si: Vector3 = Vector3(n[0]).slerp(n[1], float(i) / N)
		var ti: Vector3 = Vector3(n[0]).slerp(n[2], float(i) / N)
		for j in i + 1:
			row.append(c + (si if i == 0 else si.slerp(ti, float(j) / i)) * r)
		rows.append(row)
	var out := PackedVector3Array()
	for i in N:
		for j in i + 1:
			_outward(out, c, rows[i][j], rows[i + 1][j], rows[i + 1][j + 1])
			if j < i: _outward(out, c, rows[i][j], rows[i + 1][j + 1], rows[i][j + 1])
	return out


static func _outward(out: PackedVector3Array, c: Vector3, p: Vector3, q: Vector3, w: Vector3) -> void:
	if (q - p).cross(w - p).dot((p + q + w) / 3.0 - c) < 0.0: out.append_array([p, w, q])
	else: out.append_array([p, q, w])


static func _clip(poly: Array, n: Vector3, c: float) -> Array:
	"""The part of a convex polygon where n · p <= c."""
	var out := []
	for i in poly.size():
		var p: Vector3 = poly[i]
		var q: Vector3 = poly[(i + 1) % poly.size()]
		var dp := n.dot(p) - c
		var dq := n.dot(q) - c
		if dp <= 0.0: out.append(p)
		if (dp < 0.0 and dq > 0.0) or (dp > 0.0 and dq < 0.0):
			out.append(p + (q - p) * (dp / (dp - dq)))
	return out


static func _fan(poly: Array, out: PackedVector3Array) -> void:
	if poly.size() < 3: return
	for i in range(1, poly.size() - 1):
		var area: float = (poly[i] - poly[0]).cross(poly[i + 1] - poly[0]).length_squared()
		if area > 1e-12: out.append_array([poly[0], poly[i], poly[i + 1]])
