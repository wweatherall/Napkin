extends "res://tools/tool.gd"
## Move (M) picks up the selection or lets you grab a point on a board (or a hole's wall: the hole).
## Move the cursor, then click or type a distance.
## Ctrl/Option toggles copy, Shift toggles mirror (the board flips across the plane halfway to the cursor).
## Arrows cycle axis lock -> plane lock -> free (mirroring a board: axis lock -> free, T433). After a copy: 5x, x5, *5 or 5* for an array, /5 to spread copies.
##
## Context-only: uses only `ctx` and `Geo` (never Main or inference). Consumes selection when grab point belongs to it.
## Entry points: commit_move, commit_mirror_move.
## a plain number right after a move changes its distance.

const TOOL := {"id": "move", "label": "Move", "tip": "Move (M)", "key": KEY_M, "order": 50, "show_links": true}   # the toolbar, the Tools menu and the key (tool_registry.gd)

const VARIANTS := [
	{"id": "move", "label": "Move", "keys": "M", "icon": "move"},
	{"id": "copy", "label": "Copy", "keys": "⌥ tap", "icon": "move_copy"},
	{"id": "mirror", "label": "Mirror", "keys": "⇧ tap", "icon": "move_mirror"},
	{"id": "mirror_copy", "label": "Mirror copy", "keys": "⌥ + ⇧", "icon": "move_mirror_copy"},
]   # T290: the toolbar arrow and the Tools submenu
var state := {}
var copy := false
var mirror := false
var _shift_tap := false
var _pickup_pending := false
var last_oid := ""      # the move/copy you can still adjust by typing
var memo := {}          # move op id -> {"tris": geometry before the move, "ref": pick-up point}
var _hover_key := []
var _hover_tris := PackedVector3Array()
var _snap_mode := "grab"        # "grab" | "inside" | "middle" | "outside"
var mirror_snap := "mirror_plane"  # "mirror_plane" | "inside" | "middle" | "outside"


func reset() -> void:
	state = {}
	press_reset()
	copy = false
	mirror = false
	_shift_tap = false
	_pickup_pending = false
	_hover_key = []
	_hover_tris = PackedVector3Array()
	_snap_mode = "grab"
	mirror_snap = "mirror_plane"
	if ctx != null:
		ctx.view.clear_dashed()
		ctx.ui.set_cursor("arrow")


func hint() -> String:
	return "Move: grab a point on a board, click or type a distance. Tab = cycle snap, Ctrl/Option = copy, Shift = mirror, %s. After a copy: 5x or /5" % AXIS_LOCK_HINT


func variant() -> String:
	if copy and mirror: return "mirror_copy"
	return "copy" if copy else ("mirror" if mirror else "move")


func set_variant(id: String) -> void:
	copy = id in ["copy", "mirror_copy"]
	mirror = id in ["mirror", "mirror_copy"]
	_refresh_mode()


func toolbar_hint() -> String:
	return "Option = %s (×N or /N)    Shift = %s" % ["[Copy]" if copy else "copy", "[Mirror]" if mirror else "mirror"]


func shortcut_started(screen: Vector2, over_view: bool) -> void:
	if ctx.selection.ids().is_empty(): return
	last_oid = ""
	_pickup_pending = true
	if over_view: _pick_up_selection(screen)


func busy() -> bool:
	return state.get("active", false) or last_oid != ""


func in_gesture() -> bool:
	return _pickup_pending or state.get("active", false)


func accepts(ch: String) -> bool:
	return super.accepts(ch) or ch.to_lower() == "x"


func mouse_moved(screen: Vector2) -> void:
	if _pickup_pending:
		_pick_up_selection(screen)
		return
	press_moved(screen)
	_move_move(screen)


func click(screen: Vector2) -> void:
	if _pickup_pending:
		_pick_up_selection(screen)
		return
	_move_click(screen)


func double_click(screen: Vector2) -> void:
	# The first drop can be reported as a double-click with the preceding Select click.
	if state.get("active", false) and state.get("from_shortcut", false):
		click(screen)


func release(screen: Vector2) -> void:
	# a press-and-drag ends here; a click goes on until the next click (I43). A mirror only if the cursor moved:
	# a long press in place would otherwise mirror the board where it stands.
	var r := press_released()
	if not r.get("drag", false) or not state.get("active", false): return
	if mirror and state.get("cut", {}).is_empty() and not r["moved"]: return
	_move_move(screen)
	_finish()


func observe_shift(e: InputEventKey) -> void:
	# Wait for the release to distinguish a mirror tap from a chord like Shift+8.
	if e.pressed:
		_shift_tap = e.keycode == KEY_SHIFT and ctx.ui.typed_text().is_empty()
	elif e.keycode == KEY_SHIFT and _shift_tap:
		_shift_tap = false
		if _moving_drawings():
			ctx.ui.show_status("Drawings can be moved. Copy and mirror require boards.")
			return
		mirror = not mirror
		_refresh_mode()


func _moving_drawings() -> bool:
	return state.get("active", false) and not state.get("drawing_ids", []).is_empty()


func _refresh_mode() -> void:
	var cursor := ctx.pick.cursor()
	if state.get("active", false): _move_move(cursor)
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(cursor)


func key(e: InputEventKey) -> bool:
	if e.keycode == KEY_TAB and state.get("active", false) and not e.ctrl_pressed and not e.meta_pressed and not e.alt_pressed:
		var dir := -1 if e.shift_pressed else 1
		if mirror and state.get("cut", {}).is_empty():
			var order := ["mirror_plane", "inside", "middle", "outside"]
			var idx := order.find(mirror_snap)
			if idx < 0: idx = 0
			mirror_snap = order[(idx + dir + order.size()) % order.size()]
		else:
			var order := ["grab", "inside", "middle", "outside"]
			var idx := order.find(_snap_mode)
			if idx < 0: idx = 0
			_snap_mode = order[(idx + dir + order.size()) % order.size()]
		var cursor := ctx.pick.cursor()
		_move_move(cursor)
		ctx.ui.refresh_tip(cursor)
		return true
	if e.keycode in [KEY_CTRL, KEY_ALT]:
		if _moving_drawings():
			ctx.ui.show_status("Drawings can be moved. Copy and mirror require boards.")
			return true
		copy = not copy                # SketchUp: tap Ctrl (Option on a Mac) to toggle copy
		_refresh_mode()
		return true
	if state.get("active", false) and ((not mirror or not state.get("cut", {}).is_empty()) \
			and perp_lock_key(e, state, state.get("face_normal", Vector3.ZERO)) or axis_lock_key(e, state)):
		if mirror and state.get("cut", {}).is_empty() and state.get("lock_mode", "free") == "plane":
			# A mirror's arrow lock is its plane's axis (red: the plane square to red). A plane lock would change
			# nothing and draw its grid at the grab point, read as left over (T433, 203226): the arrows go axis, free.
			state["lock"] = -1
			state["lock_mode"] = "free"
		_move_move(ctx.pick.cursor())
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	return false


func typed(txt: String) -> void:
	if not state.get("active", false):
		_amend_last_move(txt)
		return
	if mirror:
		if txt.is_valid_float() and state.get("mir_face", "") != "":
			var fn: Vector3 = state["mir_n"]          # off the snapped face, on its outside (T27)
			commit_mirror(state["mir_p"] + fn * float(txt), fn)
			return
		if txt.is_valid_float():
			var ax: int = state.get("mir_ax", state["face_ax"])
			var d := absf(float(txt))
			var side: float = signf(state["vec"][ax]) if absf(state["vec"][ax]) >= GEOMETRY_TOLERANCE_MM else state["face_sign"]
			var c: float
			if ax == state["face_ax"]:
				c = state["face_c"] + side * d
			else:
				c = state["hi"][ax] + d if side >= 0 else state["lo"][ax] - d
			commit_mirror_move(ax, c)
		return
	var parsed := Units.parse_array_count(txt)
	if not parsed.is_empty():
		if not state.get("drawing_ids", []).is_empty():
			ctx.ui.show_status("Copy counts require boards.")
			return
		copy = true
		state["count"] = parsed["count"]
		state["divide"] = parsed["divide"]
		_preview_move()
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return
	var tl := txt.to_lower()
	if tl.is_valid_float() and state["vec"].length() >= GEOMETRY_TOLERANCE_MM:
		commit_move(state["vec"].normalized() * absf(float(tl)), state.get("count", 1), state.get("divide", false))


func vcb_label() -> String:
	if mirror: return "Face to plane"
	if copy and state.get("active", false) and state.get("count", 1) > 1:
		return ("Divide /%d" if state.get("divide", false) else "Copy ×%d") % state["count"]
	return "Copy distance" if copy else "Distance"


func vcb_value() -> String:
	if not state.get("active", false): return ""
	if mirror and state.get("mir_face", "") != "":
		return ctx.ui.format_length(absf((state["ref"] - state["mir_p"]).dot(state["mir_n"])))
	if mirror and state.has("mir_c"):
		return ctx.ui.format_length(_mirror_face_gap(state["mir_ax"], state["mir_c"]))
	return ctx.ui.format_length(state["vec"].length())


func tip() -> String:
	var mirror_hold := ("\nHolding: " + _snap_label(mirror_snap)) if mirror_snap != "mirror_plane" else ""
	if state.get("active", false) and mirror and state.get("mir_face", "") != "":
		if state.get("mir_middle", false):
			return "Mirror%s across the middle of %s\ntype a distance to stand the plane off it%s" % [
				" + copy" if copy else "", state.get("mir_label", state["mir_face"]), mirror_hold]
		return "Mirror%s across %s's face\ntype a distance to stand the plane off it%s" % [" + copy" if copy else "", state["mir_face"], mirror_hold]
	if state.get("active", false) and mirror and state.has("mir_c"):
		var g := _mirror_face_gap(state["mir_ax"], state["mir_c"])
		var col: String = ["red", "green", "blue"][state["mir_ax"]]
		return "Mirror%s (%s plane)\nface → plane  %s\nface → mirrored face  %s\npoint at another board's middle to mirror across it%s" % [
			" + copy" if copy else "", col, ctx.ui.format_length(g), ctx.ui.format_length(2.0 * g), mirror_hold]
	if state.get("active", false):
		var k: String = state.get("kind", "")
		var prefix := "Move"
		if copy:
			var cnt: int = state.get("count", 1)
			if cnt > 1:
				prefix = ("Divide /%d" if state.get("divide", false) else "Copy ×%d") % cnt
			else:
				prefix = "Copy +"
		var hold_line := ("\nHolding: " + _snap_label(_snap_mode)) if _snap_mode != "grab" else ""
		return "%s  %s%s%s" % [prefix, ctx.ui.format_length(state["vec"].length()), ("\n" + k) if k != "" else "", hold_line]
	if last_oid != "" and copy:
		return "type 5x or /5 for more copies"
	if copy or mirror:
		return ("+ copy " if copy else "") + ("+ mirror" if mirror else "")
	return ""


func _snap_axis(dest: Vector3) -> int:
	if state.get("lock_mode", "free") == "axis":
		return state["lock"]
	if state.get("inferred", -1) >= 0:
		return state["inferred"]
	var d := dest - (state["ref"] as Vector3)
	if d.length_squared() >= 1e-6:
		var ax := 0
		if absf(d.y) > absf(d.x) and absf(d.y) >= absf(d.z): ax = 1
		elif absf(d.z) > absf(d.x) and absf(d.z) > absf(d.y): ax = 2
		return ax
	return state.get("face_ax", 0)


func _hold_point_on_axis(mode: String, ax: int, target_val: float) -> Vector3:
	var ref: Vector3 = state["ref"]
	if mode in ["grab", "mirror_plane"]:
		return ref
	var lo: Vector3 = state["lo"]
	var hi: Vector3 = state["hi"]
	var mid_c: float = (lo[ax] + hi[ax]) * 0.5
	var hold := ref
	if mode == "middle":
		hold[ax] = mid_c
	else:
		var near_hi: bool = target_val >= mid_c if absf(target_val - mid_c) >= 1e-4 else (target_val >= ref[ax])
		if mode == "inside":
			hold[ax] = hi[ax] if near_hi else lo[ax]
		else:
			hold[ax] = lo[ax] if near_hi else hi[ax]
	return hold


func _hold_point_along_normal(mode: String, pp: Vector3, n: Vector3) -> Vector3:
	var ref: Vector3 = state["ref"]
	if mode in ["grab", "mirror_plane"]:
		return ref
	var dir := n.normalized()
	if dir.length_squared() < 1e-12:
		return ref
	var lo: Vector3 = state["lo"]
	var hi: Vector3 = state["hi"]
	var mid := (lo + hi) * 0.5
	var half := (hi - lo) * 0.5
	var proj_half := absf(dir.x) * half.x + absf(dir.y) * half.y + absf(dir.z) * half.z
	var mid_p := mid.dot(dir)
	var pp_p := pp.dot(dir)
	var ref_p := ref.dot(dir)
	var delta := 0.0
	if mode == "middle":
		delta = mid_p - ref_p
	else:
		var near_pos: bool = pp_p >= mid_p if absf(pp_p - mid_p) >= 1e-4 else (pp_p >= ref_p)
		var target_p := (mid_p + proj_half if near_pos else mid_p - proj_half) if mode == "inside" else (mid_p - proj_half if near_pos else mid_p + proj_half)
		delta = target_p - ref_p
	return ref + dir * delta


static func _snap_label(mode: String) -> String:
	match mode:
		"inside": return "inside face"
		"middle": return "middle plane"
		"outside": return "outside face"
		"mirror_plane": return "mirror plane"
		_: return "grab point"


static func _hold_marker_snap(mode: String, target_kind: String) -> String:
	if mode == "middle": return "midpoint"
	if mode in ["inside", "outside"]: return "on face"
	return target_kind


func _mirror_axis_and_plane() -> Array:
	var vec: Vector3 = state["vec"]
	var ax: int = state["lock"] if state.get("lock_mode", "free") == "axis" else -1
	if ax < 0:
		ax = state["face_ax"]           # parallel to the face you grabbed, unless an arrow key says otherwise
	var ref: Vector3 = state["ref"]
	var dest_pt: Vector3 = state.get("dest", ref + vec)
	var hold := _hold_point_on_axis(mirror_snap, ax, dest_pt[ax])
	state["mir_hold"] = hold
	return [ax, (hold[ax] + dest_pt[ax]) * 0.5]        # perpendicular bisector: the held point lands under the cursor


func _mirror_face_gap(ax: int, c: float) -> float:
	if ax == state["face_ax"]:
		return absf(c - state["face_c"])
	return c - state["hi"][ax] if c >= (state["lo"][ax] + state["hi"][ax]) * 0.5 else state["lo"][ax] - c


func _face_plane_under_cursor() -> Dictionary:
	"""While mirroring with no arrow-key lock: a face of another board under the cursor (T27, Q12), or its middle.
	With an axis locked (an arrow key): only another board's middle square to that axis (H660), so a tenon mirrored
	along the red axis can land across the rail's middle; elsewhere the locked plane follows the cursor as before."""
	var mode: String = state.get("lock_mode", "free")
	if mode != "free" and mode != "axis": return {}
	var p := ctx.pick.hit(ctx.pick.cursor())
	var b: String = p.get("body", "")
	if not p.get("hit", false) or b == "" or b == state["body"] or state.get("unit", {}).get("bodies", []).has(b) \
			or state.get("mirror_targets", []).has(b): return {}
	var mid := _middle_plane_near(b, p, [state.get("lock", 0)] if mode == "axis" else [0, 1, 2])
	if not mid.is_empty() or mode == "axis": return mid
	return {"p": p["point"], "n": Geo.clean_normal(p["normal"]), "body": b}


const MIDDLE_SNAP_PX := 8.0
const MIDDLE_COLORS := [Color(0.85, 0.15, 0.15), Color(0.15, 0.65, 0.2), Color(0.2, 0.35, 0.95)]


func _middle_target(body: String) -> Dictionary:
	"""What object's bounds the hovered board represents: the selection if selected, a group if outside it, else itself."""
	var selected := ctx.selection.ids()
	if selected.has(body) and selected.size() > 1:
		var bodies := selected.filter(func(id): return ctx.model.has_body(id))
		if bodies.size() > 1: return {"bodies": bodies, "label": "the selection"}
	var unit := ctx.selection.unit_of(body, true)
	var bodies: Array = unit.get("bodies", [body])
	if bodies.size() > 1:
		return {"bodies": bodies, "label": "the group"}
	return {"bodies": [body], "label": body}


func _middle_plane_near(body: String, p: Dictionary, axes := [0, 1, 2]) -> Dictionary:
	"""H523 / H533: the plane through the middle of a board, group or selection, on x, y or z (or only `axes`), when
	the cursor is within 8 px of where it crosses the face under the cursor (I104). Checks the plane most facing the
	camera first."""
	var target := _middle_target(body)
	var tris: PackedVector3Array = ctx.model.unit_triangles({"bodies": target["bodies"]})
	if tris.is_empty(): return {}
	var lo := Vector3(INF, INF, INF); var hi := -lo
	for q in tris: lo = lo.min(q); hi = hi.max(q)
	var pt: Vector3 = p["point"]
	var here: Dictionary = ctx.pick.project(pt)
	if here.get("behind", true): return {}
	var ray: Vector3 = ctx.pick.ray(ctx.pick.cursor()).direction
	axes = axes.duplicate()
	axes.sort_custom(func(a: int, b: int) -> bool: return absf(ray[a]) > absf(ray[b]))
	var best := {}
	var best_gap := MIDDLE_SNAP_PX
	var fn: Vector3 = Geo.clean_normal(p["normal"])
	for ax in axes:
		if absf(fn[ax]) > 0.5: continue                       # the face's own thickness is reached from a side face
		var c: float = (lo[ax] + hi[ax]) * 0.5
		var on := pt
		on[ax] = c
		var there: Dictionary = ctx.pick.project(on)
		if there.get("behind", true): continue
		var gap: float = (here["screen"] as Vector2).distance_to(there["screen"])
		if gap >= best_gap: continue
		best_gap = gap
		var n := Geo.axis_vector(ax) * (1.0 if pt[ax] >= c else -1.0)
		best = {"p": on, "n": n, "body": body, "label": target["label"],
			"middle": true, "ax": ax, "lo": lo, "hi": hi}
	return best


static func _middle_outline(ax: int, lo: Vector3, hi: Vector3) -> PackedVector3Array:
	var c: float = (lo[ax] + hi[ax]) * 0.5
	var u := (ax + 1) % 3
	var v := (ax + 2) % 3
	var corners := PackedVector3Array()
	for uv in [[lo[u], lo[v]], [hi[u], lo[v]], [hi[u], hi[v]], [lo[u], hi[v]]]:
		var pt := Vector3.ZERO
		pt[ax] = c; pt[u] = uv[0]; pt[v] = uv[1]
		corners.append(pt)
	return PackedVector3Array([corners[0], corners[1], corners[1], corners[2],
		corners[2], corners[3], corners[3], corners[0]])


func _preview_mirror_move() -> void:
	var fp := _face_plane_under_cursor()
	state["mir_face"] = fp.get("body", "")
	state["mir_middle"] = fp.get("middle", false)
	state["mir_label"] = fp.get("label", state["mir_face"])
	if not fp.is_empty():
		var pp: Vector3 = fp["p"]
		var n: Vector3 = fp["n"]
		if mirror_snap == "mirror_plane":
			state["mir_hold"] = state["ref"]
			_preview_mirror_plane(pp, n, fp if fp.get("middle", false) else {})
		else:
			var hold := _hold_point_along_normal(mirror_snap, pp, n)
			state["mir_hold"] = hold
			var mid_p: Vector3 = pp - n * ((pp - hold).dot(n) * 0.5)
			_preview_mirror_plane(mid_p, n, {}, hold, _hold_marker_snap(mirror_snap, ""))
		return
	ctx.view.clear_dashed()
	var r := _mirror_axis_and_plane()
	var ax: int = r[0]; var c: float = r[1]
	state["mir_ax"] = ax; state["mir_c"] = c
	var ghost := Geo.mirror_triangles(state["mirror_tris"], ax, c)
	var lo: Vector3 = state["lo"]; var hi: Vector3 = state["hi"]
	for q in ghost: lo = lo.min(q); hi = hi.max(q)
	var u := (ax + 1) % 3; var v := (ax + 2) % 3
	var corners := PackedVector3Array()
	for uv in [[lo[u] - 60, lo[v] - 60], [hi[u] + 60, lo[v] - 60], [hi[u] + 60, hi[v] + 60], [lo[u] - 60, hi[v] + 60]]:
		var pt := Vector3.ZERO
		pt[ax] = c; pt[u] = uv[0]; pt[v] = uv[1]
		corners.append(pt)
	ctx.view.mirror_preview(ghost, corners, ax)
	var landed: Vector3 = state.get("mir_hold", state["ref"])
	landed[ax] = 2.0 * c - landed[ax]
	ctx.view.marker({"hit": true, "point": landed, "snap": _hold_marker_snap(mirror_snap, "")})
	ctx.ui.refresh_measurements()


func _preview_mirror_plane(pp: Vector3, n: Vector3, middle := {}, hold_pt = null, marker_snap := "") -> void:
	"""The ghost and plane for a plane at any angle (a snapped face), or a dashed outline across the object's bounds (middle)."""
	state["mir_p"] = pp; state["mir_n"] = n
	var ghost := Geo.reflect_tris(state["mirror_tris"], pp, n)
	var dot_pt: Vector3 = hold_pt if hold_pt is Vector3 else state["ref"]
	if not middle.is_empty():
		var ax: int = middle["ax"]
		ctx.view.mirror_preview(ghost, PackedVector3Array(), ax)
		ctx.view.dashed(_middle_outline(ax, middle["lo"], middle["hi"]), MIDDLE_COLORS[ax])
		ctx.view.marker({"hit": true, "point": Geo.reflect_point(dot_pt, pp, n), "snap": marker_snap})
		ctx.ui.refresh_measurements()
		return
	ctx.view.clear_dashed()
	var lo: Vector3 = state["lo"]; var hi: Vector3 = state["hi"]
	for q in ghost: lo = lo.min(q); hi = hi.max(q)
	var bs := Geo.plane_basis(n)
	var c := (lo + hi) * 0.5
	c -= n * (c - pp).dot(n)
	var r := (hi - lo).length() * 0.5 + 60.0
	var u: Vector3 = bs[0] * r; var v: Vector3 = bs[1] * r
	var corners := PackedVector3Array([c - u - v, c + u - v, c + u + v, c - u + v])
	ctx.view.mirror_preview(ghost, corners)
	ctx.view.marker({"hit": true, "point": Geo.reflect_point(dot_pt, pp, n), "snap": marker_snap})
	ctx.ui.refresh_measurements()


func commit_mirror_move(ax: int, c: float) -> void:
	var pt := Vector3.ZERO
	pt[ax] = c
	commit_mirror(pt, Geo.axis_vector(ax))


func commit_mirror(pp: Vector3, n: Vector3) -> void:
	"""Mirror the grabbed unit across the plane through pp with normal n (any angle)."""
	ctx.ui.clear_rejection()
	n = Geo.clean_normal(n)                      # draft and op reflect across the same plane (H473)
	var targets: Array = state["mirror_targets"]
	var op := {"type": "mirror", "targets": targets, "plane": {"point": Geo.arr3(pp), "normal": Geo.dir3(n)}}
	var made: Array = []
	if copy:
		for b in targets:
			made.append(ctx.document.next_id("b"))
		op["new_ids"] = made
		if state["starts_mirror_group"]:
			op["group"] = ctx.document.next_id("a")
	else:
		op["replace"] = true
		made = targets.duplicate()
	op = ctx.document.append(op)
	var pieces := []
	var all := PackedVector3Array()
	for i in targets.size():
		var ghost := Geo.reflect_tris(ctx.model.triangles(targets[i]), pp, n)
		all.append_array(ghost)
		pieces.append(_board_piece(ghost, made[i]))
	var landed := Geo.reflect_point(state.get("mir_hold", state["ref"]), pp, n)
	ctx.view.present_draft(op, pieces, {"origin": landed, "tris": all, "is_new": copy, "bodies": made, "attach": "drafts"})
	last_oid = ""
	_end_commit()


func _board_piece(tris: PackedVector3Array, id: String, from := "", by := Vector3.ZERO) -> Dictionary:
	"""`moved`: the board these triangles are, moved by `by` (fitted ends aside), for the draft's exact box (H638)."""
	var piece := {"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": id, "replace": not copy}
	if from != "": piece["moved"] = {"from": from, "by": [by.x, by.y, by.z]}
	return piece


func _end_commit() -> void:
	state["active"] = false
	_snap_mode = "grab"
	ctx.view.clear_guides()
	ctx.view.clear_dashed()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	var cursor := ctx.pick.cursor()
	ctx.ui.refresh_tip(cursor)
	_update_hover_cursor(cursor)


func _can_grab(screen: Vector2, hp: Dictionary) -> bool:
	if hp.get("hit", false) and ctx.model.has_body(hp["body"]):
		return true
	return not ctx.pick.drawing_hit(screen, hp).is_empty()


func _update_hover_cursor(screen: Vector2) -> void:
	var hp := ctx.pick.hit(screen)
	ctx.ui.set_cursor("open" if _can_grab(screen, hp) else "arrow")


func _pick_up_selection(screen: Vector2) -> void:
	var anchor := {}
	var nearest := INF
	for id in ctx.selection.ids():
		var drawing := ctx.model.drawing(id)
		for point in _pickup_points(id, drawing):
			var p := ctx.pick.project(point)
			if p.behind: continue
			var distance := screen.distance_squared_to(p.screen)
			if distance >= nearest: continue
			nearest = distance
			anchor = {"body": id, "point": point, "screen": p.screen, "normal": drawing.get("normal", Vector3.ZERO)}
	if anchor.is_empty(): return
	if anchor.normal == Vector3.ZERO:
		anchor.normal = _pickup_normal(ctx.model.triangles(anchor.body), anchor.point, anchor.screen)
	_pickup_pending = false
	_begin_move(anchor)
	state["from_shortcut"] = true
	_move_move(screen)
	ctx.ui.refresh_tip(screen)


func _pickup_points(id: String, drawing: Dictionary) -> PackedVector3Array:
	if drawing.is_empty():
		return Geo.feature_edges(ctx.model.triangles(id))
	var segments: PackedVector3Array = drawing.segments
	if not segments.is_empty():
		return PackedVector3Array([segments[0], segments[-1]])
	var profile := ctx.model.profile(id)
	var corners: PackedVector3Array = profile.pts
	if profile.get("kind") == "circle":
		# The profile's points include opposite ends of a diameter, including after a move.
		return PackedVector3Array([(corners[0] + corners[floori(corners.size() * 0.5)]) * 0.5])
	return corners


func _pickup_normal(tris: PackedVector3Array, corner: Vector3, screen: Vector2) -> Vector3:
	# Mirror uses the grab face. Use the incident face most directly facing the camera.
	var ray: Vector3 = ctx.pick.ray(screen).direction
	var best := Vector3(0, 0, 1)
	var facing := -1.0
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		if corner != a and corner != b and corner != c: continue
		var normal := (b - a).cross(c - a).normalized()
		var dot := -normal.dot(ray)
		if absf(dot) <= facing: continue
		best = normal if dot >= 0.0 else -normal
		facing = absf(dot)
	return best


func _move_click(screen: Vector2) -> void:
	if not state.get("active", false):
		var hit := ctx.pick.hit(screen)
		var drawing_hit := ctx.pick.drawing_hit(screen, hit)
		var p := ctx.pick.snap(hit, screen) if drawing_hit.is_empty() else drawing_hit
		if not p.get("hit", false) or p["body"] == "": return
		if ctx.model.drawing(p["body"]).is_empty() and not ctx.model.has_body(p["body"]): return
		_begin_move(p)
		press_started(screen)
	else:
		if state.get("from_shortcut", false): _move_move(screen)
		_finish()


func _begin_move(p: Dictionary) -> void:
	last_oid = ""
	var tris := ctx.model.triangles(p["body"])
	var unit := ctx.selection.unit_of(p["body"], true)
	var starts_mirror_group: bool = unit.get("starts_mirror_group", false)
	var mirror_targets: Array = unit.get("mirror_component", [p["body"]])
	var selected := ctx.selection.ids()
	if selected.has(p["body"]) and selected.size() > 1:
		mirror_targets = selected
		if not starts_mirror_group:
			starts_mirror_group = selected.any(func(b): return ctx.selection.unit_of(b, true).get("starts_mirror_group", false))
		unit = {"id": p["body"], "kind": "selection", "bodies": selected}
	elif unit.kind == "component":
		unit.kind = "selection"                # a loose linked component moves through the group path (I82)
		mirror_targets = unit.bodies
	starts_mirror_group = starts_mirror_group or (ctx.selection.context() == ""
		and mirror_targets.all(func(b): return ctx.selection.assembly_of(b) == ""))
	var segments := PackedVector3Array()
	var drawing_ids: Array = unit.bodies.filter(func(id): return not ctx.model.drawing(id).is_empty())
	var cut := ctx.model.cut_at(p["body"], p["point"]) if unit["kind"] == "board" and not selected.has(p["body"]) else {}
	var cut_ref := {}
	if unit["kind"] != "board":
		tris = ctx.model.unit_triangles(unit)
	for id in drawing_ids:
		var profile := ctx.model.drawing(id)
		tris.append_array(profile.tris)
		segments.append_array(profile.segments)
	if not drawing_ids.is_empty():
		copy = false
		mirror = false
	if not cut.is_empty():                       # clicked a hole: move / copy the hole, not the board
		cut_ref = {"body": p["body"], "op": cut["op"], "kind": cut["kind"]}
		tris = ctx.model.cut_triangles(p["body"], cut["op"])
	var lo := Vector3(INF, INF, INF); var hi := -lo
	for q in tris + segments: lo = lo.min(q); hi = hi.max(q)
	var n: Vector3 = p["normal"]
	var fax := 0
	for i in 3:
		if absf(n[i]) > absf(n[fax]): fax = i
	state = {"active": true, "body": p["body"], "tris": tris, "ref": p["point"], "hold": p["point"],
				  "dest": p["point"], "vec": Vector3.ZERO, "lock": -1, "lock_mode": "free", "inferred": -1, "kind": "",
				  "count": 1, "divide": false, "lo": lo, "hi": hi,
				  "face_ax": fax, "face_c": snappedf(p["point"][fax], 0.01), "face_sign": signf(n[fax]),
				  "face_normal": Geo.clean_normal(n) if n.length_squared() > 0.5 else Vector3.ZERO,
				  "cut": cut_ref, "unit": unit, "drawing_ids": drawing_ids, "segments": segments,
				  "mirror_targets": mirror_targets, "mirror_tris": ctx.model.unit_triangles({"bodies": mirror_targets}),
				  "starts_mirror_group": starts_mirror_group}
	ctx.ui.set_cursor("closed")


func _finish() -> void:
	"""The second click, or the release of a drag: the move (or mirror) is made."""
	if mirror and state.get("cut", {}).is_empty():
		if state.get("mir_face", "") != "": commit_mirror(state["mir_p"], state["mir_n"])
		elif state.has("mir_ax"): commit_mirror_move(state["mir_ax"], state["mir_c"])
	else:
		if not pointer_distance_ok(state["vec"].length(), state.get("point_snap", false)): return
		commit_move(state["vec"], state.get("count", 1), state.get("divide", false))


func _move_move(screen: Vector2) -> void:
	if not state.get("active", false):
		var hp := ctx.pick.hit(screen)
		ctx.ui.set_cursor("open" if _can_grab(screen, hp) else "arrow")
		if hp.get("hit", false) and ctx.model.has_body(hp["body"]):
			var bid: String = hp["body"]
			var hc := ctx.model.cut_at(bid, hp["point"])
			if hc.is_empty():
				var tris := ctx.model.triangles(bid)
				var key := ["body", bid]
				if _hover_key == key and _hover_tris == tris: return
				_hover_key = key; _hover_tris = tris
				ctx.view.preview(tris, "hover")
			else:
				var ht := ctx.model.cut_triangles(bid, hc["op"])
				var key := ["cut", bid, hc["op"]]
				if _hover_key == key and _hover_tris == ht: return
				_hover_key = key; _hover_tris = ht
				ctx.view.preview(ht, "cut_highlight", Geo.feature_edges(ht), Color(0.35, 0.15, 0.6))
		else:
			_hover_key = []; _hover_tris = PackedVector3Array()
			ctx.view.clear_preview()
		return
	_hover_key = []; _hover_tris = PackedVector3Array()
	var ref: Vector3 = state["ref"]
	var body: String = state["body"]
	var moving_cut: bool = not state.get("cut", {}).is_empty()
	var mode: String = state.get("lock_mode", "free")
	var lax: int = state["lock"]
	var dest = null
	var kind := ""
	var point_snap := false
	var guide_axis := -1
	if mode == "axis":
		var pt := ctx.pick.point(screen, "" if moving_cut else body)
		var moving: Array = state.get("unit", {}).get("bodies", [body])
		if not pt.is_empty() and pt.get("kind", "") in ["endpoint", "midpoint", "centre", "guide crossing"] \
				and (moving_cut or not moving.has(pt.get("body", ""))):
			var ax_v := Geo.axis_vector(lax)
			dest = ref + ax_v * (pt["point"] - ref).dot(ax_v)
			kind = pt["kind"]
			point_snap = true
		else:
			dest = ctx.pick.axis_dest(screen, ref, lax, body)
			kind = axis_lock_label(state)
	elif mode == "perp":
		var pd: Vector3 = state.get("perp_dir", Vector3.ZERO)
		var pt := ctx.pick.point(screen, "" if moving_cut else body)
		var moving: Array = state.get("unit", {}).get("bodies", [body])
		if not pt.is_empty() and pt.get("kind", "") in ["endpoint", "midpoint", "centre", "guide crossing"] \
				and (moving_cut or not moving.has(pt.get("body", ""))):
			dest = ref + pd * (pt["point"] - ref).dot(pd)
			kind = pt["kind"]
			point_snap = true
		else:
			dest = dir_dest(screen, ref, pd, body)
			kind = axis_lock_label(state)
	else:
		var plane_n := axis_lock_plane_normal(state)
		var pt := ctx.pick.point(screen, "" if moving_cut else body)   # a hole can snap to its own board
		if not pt.is_empty():
			dest = pt["point"]
			if mode == "plane":                       # stay on the locked plane
				dest = dest - plane_n * (dest - ref).dot(plane_n)
			kind = pt["kind"]
			point_snap = true
		else:
			var axes := axis_lock_axes(state)
			var inf := ctx.pick.axis(screen, ref, axes, state.get("inferred", -1))
			state["inferred"] = inf
			if inf >= 0:
				dest = ctx.pick.axis_dest(screen, ref, inf, body)
				kind = "on " + AXIS_LOCK_AXES[inf] + " axis"
				guide_axis = inf
			else:
				var hit := ctx.pick.hit(screen)
				if hit.get("hit", false) and hit["body"] != "" and hit["body"] != body and mode == "free":
					dest = hit["point"]                   # on another board's face
					var fn: Vector3 = hit["normal"]
					if ctx.pick.grid_enabled():
						var vec: Vector3 = dest - ref
						for i in 3:
							if absf(fn[i]) < 0.5: vec[i] = snappedf(vec[i], ctx.pick.grid_step())
						dest = ref + vec
						if ctx.model.drawing(body).get("on", "") == hit["body"]:
							# World-axis rounding can lift a drawing off its sloped board face.
							dest -= fn * (dest - hit["point"]).dot(fn)
					kind = "on face"
				else:
					dest = ctx.pick.plane_dest(screen, ref, plane_n)
					kind = axis_lock_label(state)
	if dest == null: return
	var hold := ref
	if not mirror or moving_cut:
		var ax := _snap_axis(dest)
		hold = _hold_point_on_axis(_snap_mode, ax, dest[ax])
	state["hold"] = hold
	state["dest"] = dest
	state["vec"] = dest - hold
	state["kind"] = kind
	state["point_snap"] = point_snap
	ctx.ui.set_cursor("closed")
	perp_lock_guides(hold, state, guide_axis)
	if mirror and not moving_cut:
		_preview_mirror_move()
		return
	ctx.view.marker({"hit": true, "point": dest, "snap": _hold_marker_snap(_snap_mode, kind)})
	_preview_move()


func _move_offsets(vec: Vector3, count: int, divide: bool, copy: bool) -> Array:
	var out := []
	if not copy:
		out.append(vec)
		return out
	for i in range(1, count + 1):
		out.append(vec * (float(i) / count) if divide else vec * i)
	return out


func _moved_source_ids(unit: Dictionary, body: String) -> Array:
	var bodies: Array = unit["bodies"] if unit["kind"] != "board" else [body]
	return bodies.filter(func(id): return ctx.model.has_body(id))


static func _fit_end_info(tris: PackedVector3Array, fit_pt: Vector3, fit_n: Vector3, is_draft := false) -> Dictionary:
	var dir := fit_n.normalized()
	if dir.length_squared() < 1e-12 or tris.is_empty():
		return {}
	var p_fit := fit_pt.dot(dir)
	var min_p := INF
	var max_p := -INF
	var min_fit_p := INF
	var max_fit_p := -INF
	var min_other_p := INF
	var max_other_p := -INF
	for q in tris:
		var p := q.dot(dir)
		min_p = minf(min_p, p)
		max_p = maxf(max_p, p)
		if absf(p - p_fit) < 0.01:
			min_fit_p = minf(min_fit_p, p)
			max_fit_p = maxf(max_fit_p, p)
		else:
			min_other_p = minf(min_other_p, p)
			max_other_p = maxf(max_other_p, p)
	if min_fit_p == INF:
		if not is_draft:
			return {}
		# An unconfirmed `fit` op hasn't updated body_tris yet: snap the end nearest fit_pt to p_fit.
		var mid_p := (min_p + max_p) * 0.5
		if p_fit >= mid_p:
			return {"outward": dir, "min_depth": p_fit - min_p, "end_point": fit_pt + dir * (max_p - p_fit), "snap_shift": dir * (p_fit - max_p)}
		return {"outward": -dir, "min_depth": max_p - p_fit, "end_point": fit_pt + dir * (min_p - p_fit), "snap_shift": dir * (p_fit - min_p)}
	if min_other_p < p_fit - 0.01:
		return {"outward": dir, "min_depth": min_fit_p - min_p, "end_point": fit_pt, "snap_shift": Vector3.ZERO}
	if max_other_p > p_fit + 0.01:
		return {"outward": -dir, "min_depth": max_p - max_fit_p, "end_point": fit_pt, "snap_shift": Vector3.ZERO}
	return {}


func _fit_plan(moved_ids: Array, vec: Vector3) -> Dictionary:
	var fits := ctx.model.active_fits()
	if fits.is_empty():
		return {"fits_by_board": {}, "followers": [], "rejection": ""}
	var moved_set := {}
	for bid in moved_ids:
		moved_set[bid] = true
	var end_shifts := {}
	var fits_by_board := {}
	var followers := []
	var follower_set := {}
	var rejection := ""
	var remaining := fits.duplicate()
	for _pass in fits.size():
		if remaining.is_empty():
			break
		var next_remaining := []
		var progressed := false
		for f in remaining:
			var bid: String = f.board
			var tid: String = f.target_board
			var target_has_unresolved := remaining.any(func(other): return other.board == tid and other != f)
			if target_has_unresolved and _pass < fits.size() - 1:
				next_remaining.append(f)
				continue
			progressed = true
			if not ctx.model.has_body(bid):
				continue
			var info := _fit_end_info(ctx.model.triangles(bid), f.point, f.normal, f.get("is_draft", false))
			if info.is_empty():
				continue
			var outward: Vector3 = info.outward
			var min_depth: float = info.min_depth
			var board_vec := vec if moved_set.has(bid) else Vector3.ZERO
			var target_vec := vec if moved_set.has(tid) else Vector3.ZERO
			if not moved_set.has(tid) and end_shifts.has(tid):
				for es in end_shifts[tid]:
					if absf((f.target_face.point - es.point).dot(es.normal)) < 0.01:
						target_vec = es.shift
						break
			var t_n: Vector3 = f.target_face.normal
			var denom := outward.dot(t_n)
			if absf(denom) < 1e-6:
				continue
			var d := (target_vec - board_vec).dot(t_n) / denom
			if min_depth + d <= 1e-6:
				rejection = "The entire target plane must be ahead of the starting end"
				d = -(min_depth - 0.001)
			var snap_shift: Vector3 = info.snap_shift
			var adjust: Vector3 = outward * d + snap_shift
			var total_end_shift: Vector3 = board_vec + outward * d
			if not fits_by_board.has(bid):
				fits_by_board[bid] = []
			fits_by_board[bid].append({"point": info.end_point, "normal": f.normal, "adjust": adjust})
			if not end_shifts.has(bid):
				end_shifts[bid] = []
			end_shifts[bid].append({"point": f.point, "normal": f.normal, "shift": total_end_shift})
			if not moved_set.has(bid) and not follower_set.has(bid) and (total_end_shift + snap_shift).length_squared() > 1e-12:
				follower_set[bid] = true
				followers.append(bid)
		remaining = next_remaining
		if not progressed:
			break
	return {"fits_by_board": fits_by_board, "followers": followers, "rejection": rejection}


static func _deform_fitted_tris(src: PackedVector3Array, board_vec: Vector3, board_fits: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	out.resize(src.size())
	for i in src.size():
		var q := src[i]
		var dv := board_vec
		for bf in board_fits:
			if absf((q - bf.point).dot(bf.normal)) < 0.01:
				dv += bf.adjust
		out[i] = q + dv
	return out


func _preview_move() -> void:
	ctx.view.clear_dashed()
	var all := PackedVector3Array()
	var src: PackedVector3Array = state["tris"]
	var unit: Dictionary = state.get("unit", {"kind": "board", "bodies": [state.get("body", "")]})
	var body: String = state.get("body", "")
	if copy and unit.get("kind", "") == "row":
		var aid: String = ctx.selection.assembly_of(body)
		src = ctx.model.unit_triangles({"bodies": ctx.selection.members_of(aid)}) if aid != "" else ctx.model.triangles(body)
	var fit_plan := {}
	var sources := []
	var riders := []
	if not copy and state.get("cut", {}).is_empty():
		sources = _moved_source_ids(unit, body)
		if state.get("attachment_sources") != sources:
			state["attachment_sources"] = sources
			state["attached"] = ctx.selection.attached_descendants(sources)
		riders = state.attached
		fit_plan = _fit_plan(sources + riders, state["vec"])      # riders move too, fitted ends and all (H638)
	var edges := PackedVector3Array()
	if not fit_plan.is_empty() and (not fit_plan.fits_by_board.is_empty() or not fit_plan.followers.is_empty()):
		for sid in sources + riders:
			var s_tris := src if sid == body and unit["kind"] == "board" and state.get("drawing_ids", []).is_empty() else ctx.model.triangles(sid)
			all.append_array(_deform_fitted_tris(s_tris, state["vec"], fit_plan.fits_by_board.get(sid, [])))
		for fid in fit_plan.followers:
			all.append_array(_deform_fitted_tris(ctx.model.triangles(fid), Vector3.ZERO, fit_plan.fits_by_board.get(fid, [])))
		for did in state.get("drawing_ids", []):
			for q in ctx.model.drawing(did).get("tris", PackedVector3Array()):
				all.append(q + state["vec"])
		edges = Geo.feature_edges(all)
	else:
		if not state.has("src_edges") or state.get("src_edges_tris") != src:
			state["src_edges_tris"] = src
			var se := PackedVector3Array()
			if state.get("cut", {}).is_empty():
				var edge_bodies: Array = [body]
				if copy and unit.get("kind", "") == "row":
					var aid: String = ctx.selection.assembly_of(body)
					edge_bodies = ctx.selection.members_of(aid) if aid != "" else [body]
				elif unit.get("kind", "board") != "board":
					edge_bodies = unit.get("bodies", [body])
				for eb in edge_bodies:
					se.append_array(ctx.model.edges(eb))
			if se.is_empty() and not src.is_empty():
				se = Geo.feature_edges(src)
			state["src_edges"] = se
		var src_edges: PackedVector3Array = state["src_edges"]
		var offsets := _move_offsets(state["vec"], state["count"], state["divide"], copy)
		var n_src := src.size()
		var n_edg := src_edges.size()
		all.resize(offsets.size() * n_src)
		edges.resize(offsets.size() * n_edg)
		for oi in offsets.size():
			var off: Vector3 = offsets[oi]
			var base_v := oi * n_src
			for i in n_src: all[base_v + i] = src[i] + off
			var base_e := oi * n_edg
			for i in n_edg: edges[base_e + i] = src_edges[i] + off
		for id in riders:
			for p in ctx.model.triangles(id): all.append(p + state["vec"])
			for p in ctx.model.edges(id): edges.append(p + state["vec"])
	for p in state.get("segments", PackedVector3Array()): edges.append(p + state["vec"])
	ctx.view.preview(all, "draft" if state.get("cut", {}).is_empty() else "cut", edges)
	ctx.ui.refresh_measurements()


func commit_move(vec: Vector3, count := 1, divide := false, reuse_oid := "") -> void:
	if vec.length() < GEOMETRY_TOLERANCE_MM: return
	ctx.ui.clear_rejection()
	if not state.get("cut", {}).is_empty():
		_commit_cut_move(vec, count, divide, reuse_oid)
		return
	var body: String = state.get("body", "")
	var unit: Dictionary = state.get("unit", {"kind": "board", "bodies": [body]})
	# Copying from an assembly row copies the pointed-at assembly, just as copying
	# from a board row copies its pointed-at board.
	var assembly := ctx.selection.assembly_of(body)
	if copy and unit["kind"] == "row" and assembly != "":
		unit = {"id": assembly, "kind": "assembly", "bodies": ctx.selection.members_of(assembly)}
	var assembly_row: bool = unit["kind"] == "row" and assembly != ""
	var targets: Array = unit["bodies"].duplicate() if unit["kind"] in ["selection", "assembly"] or assembly_row else [body]
	var sources: Array = unit["bodies"] if not copy and unit["kind"] != "board" else targets
	sources = sources.filter(func(id): return ctx.model.has_body(id))
	# Boards riding on a moved board's face (H506) move with it, fitted ends and all (H638), so the fit plan counts them.
	if not copy: sources.append_array(ctx.selection.attached_descendants(sources))
	var fit_plan := _fit_plan(sources, vec) if not copy else {"fits_by_board": {}, "followers": [], "rejection": ""}
	if not fit_plan.rejection.is_empty():
		ctx.ui.show_rejection(fit_plan.rejection)
		_end_commit()
		return
	var whole := _whole_assemblies(targets) if copy else []
	var op := {"type": "move", "targets": targets, "selection": unit["kind"] in ["selection", "assembly"] or assembly_row,
			   "vector": [vec.x, vec.y, vec.z], "copy": copy}
	if not whole.is_empty():                     # each wholly copied assembly comes out as a new one (I47)
		var groups := {}
		for aid in whole:
			var ids := []
			for i in count:
				ids.append(ctx.document.next_id("a"))
			groups[aid] = ids if count > 1 else ids[0]
		op["groups"] = groups
	if not copy and (ctx.selection.context().begins_with("row:") or ctx.selection.context().begins_with("component:")):
		op["detach"] = true                          # inside an entered array a copy moves alone (I32)
	var offsets := _move_offsets(vec, count, divide, copy)
	var made := []
	if copy:
		op["count"] = count
		op["divide"] = divide
		for b in targets:
			for i in offsets.size():
				made.append(ctx.document.next_id("b"))
		op["new_ids"] = made
	if reuse_oid != "": op["id"] = reuse_oid
	var pieces := []
	var all := PackedVector3Array()
	var src: PackedVector3Array = state["tris"]
	# A row move has one op target but previews every member. Copies follow the
	# same target-then-offset order used above to allocate their new body IDs.
	var wave_bodies: Array = made if copy else sources.duplicate()
	for source_id in sources:
		var source := src if source_id == body and unit["kind"] == "board" and state.get("drawing_ids", []).is_empty() else ctx.model.triangles(source_id)
		var board_fits: Array = fit_plan.fits_by_board.get(source_id, [])
		for offset in offsets:
			var moved := _deform_fitted_tris(source, offset, board_fits) if not copy and not board_fits.is_empty() else PackedVector3Array()
			if copy or board_fits.is_empty():
				for point in source:
					moved.append(point + offset)
			all.append_array(moved)
			pieces.append(_board_piece(moved, wave_bodies[pieces.size()], source_id, offset))
	for fid in fit_plan.followers:
		var f_moved := _deform_fitted_tris(ctx.model.triangles(fid), Vector3.ZERO, fit_plan.fits_by_board.get(fid, []))
		all.append_array(f_moved)
		pieces.append(_board_piece(f_moved, fid, fid, Vector3.ZERO))
		wave_bodies.append(fid)
	var dest: Vector3 = state.get("hold", state["ref"]) + offsets.back()
	var prediction := {}
	if not pieces.is_empty():
		prediction = {"pieces": pieces, "wave": {"origin": dest, "tris": all, "is_new": copy,
			"bodies": wave_bodies, "attach": "drafts"}}
	var added := ctx.document.append(op, prediction)
	if added.is_empty(): return
	last_oid = added.id
	memo[last_oid] = {"tris": src, "ref": state["ref"], "unit": unit.duplicate(true)}
	_end_commit()


func _commit_cut_move(vec: Vector3, count: int, divide: bool, reuse_oid: String) -> void:
	"""Move a hole, or copy it (FreeCAD makes the copies a Draft array of the cutter)."""
	var cut: Dictionary = state["cut"]
	var body: String = cut["body"]
	var op := {"type": "move", "targets": [], "cut": {"body": body, "op": cut["op"]},
		"vector": [vec.x, vec.y, vec.z], "copy": copy}
	if copy:
		op["count"] = count
		op["divide"] = divide
	if reuse_oid != "": op["id"] = reuse_oid
	var pieces := []
	var src: PackedVector3Array = state["tris"]
	var offsets := _move_offsets(vec, count, divide, copy)
	for off in offsets:
		var moved := PackedVector3Array()
		for q in src: moved.append(q + off)
		pieces.append({"tris": moved, "style": "cut" if cut["kind"] == "cut" else "draft",
			"line_color": Color(0.35, 0.15, 0.6), "body_id": "", "replace": false})
	var dest: Vector3 = state.get("hold", state["ref"]) + offsets.back()
	var wave_tris := ctx.model.triangles(body) if ctx.model.has_body(body) else src
	var wave := {"origin": dest, "tris": wave_tris, "is_new": false, "bodies": [body], "attach": "confirmed"}
	var added := ctx.document.append(op, {"pieces": pieces, "wave": wave})
	if added.is_empty(): return
	last_oid = added.id
	memo[last_oid] = {"tris": src, "ref": state["ref"], "cut": cut}
	_end_commit()


func _whole_assemblies(targets: Array) -> Array:
	"""The assemblies every member of which is being copied, from outside (I47)."""
	var out := []
	if ctx.selection.context().begins_with("assembly:"): return out
	for b in targets:
		var aid: String = ctx.selection.assembly_of(b)
		if aid == "" or out.has(aid): continue
		if ctx.selection.members_of(aid).all(func(member): return targets.has(member)):
			out.append(aid)
	return out


func _amend_last_move(txt: String) -> bool:
	"""SketchUp's after-the-fact typing: a distance, an array count or a divide count."""
	if last_oid == "": return false
	var op := ctx.document.op(last_oid)
	if op.is_empty(): return false
	var vec := Vector3(op["vector"][0], op["vector"][1], op["vector"][2])
	var count: int = op.get("count", 1)
	var divide: bool = op.get("divide", false)
	var t := txt.strip_edges().to_lower()
	var parsed := Units.parse_array_count(txt)
	if not parsed.is_empty():
		if not op["copy"]: return false
		count = parsed["count"]; divide = parsed["divide"]
	elif t.is_valid_float():
		# a new distance along the same direction (for an array this sets the spacing; for divide, the total)
		vec = vec.normalized() * absf(float(t))
	else:
		return false
	var body: String = op["cut"]["body"] if op.has("cut") else op["targets"][0]
	var was: Dictionary = memo.get(op["id"], {})
	if was.is_empty(): return false     # nothing to redo the move from: leave it as it is
	var was_copy: bool = op["copy"]
	if vec.length() < GEOMETRY_TOLERANCE_MM or not ctx.document.begin_amend(last_oid): return false
	copy = was_copy
	state = {"active": false, "body": body, "tris": was["tris"], "ref": was["ref"], "cut": was.get("cut", {}), "unit": was.get("unit", {"id": body, "kind": "board", "bodies": [body]})}
	commit_move(vec, count, divide, op["id"])
	return true
