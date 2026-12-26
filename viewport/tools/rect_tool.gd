extends "res://tools/tool.gd"
const Profiles := preload("res://profiles.gd")
const TiltPlane := preload("res://tilt_plane.gd")
## Rectangle (R): click a face or the ground, then click or type  width, height  + Return.
## Pressing R again toggles Rotated Rectangle (3-point: start, first edge, width; I64).
## Started with a click, it ends with a click; started with a press-and-drag (or a press held down), it ends
## when you let go (tool.gd, I43).
##
## Context-only: `takes` says whether the box wants a pair now; optional `"x"` unit first-edge vector
## for rotated rects; `retype_op` is the after-the-fact dimension typing.
## Entry points: commit_rect, takes.
##
## The plane (H657, T434), as SketchUp's Rectangle: Right / Left / Up lock it square to the red / green / blue axis
## (the same keys as Line's and Move's axis locks, G05); Down sticks it to the face under the pointer, so the pointer
## can leave the face without the rectangle falling onto the ground behind; the same key again unlocks, and a lock
## lasts one rectangle. Pressed after the first click, an arrow stands the rectangle up through its first corner
## (Down: back on the plane it started on). A first click that slips just off the face you were on (a narrow face's
## edge) still starts on that face when its edge or corner is within snap reach (`_keep_face`).

const NEEDS := "A rectangle needs a width and a height"
const TOOL := {"id": "rect", "label": "Rectangle", "key": KEY_R, "order": 30, "show_links": true}   # the toolbar, the Tools menu and the key (tool_registry.gd)
const VARIANTS := [
	{"id": "rect", "label": "Rectangle", "keys": "{key}", "icon": "rect"},
	{"id": "rotated", "label": "Rotated Rectangle", "keys": "{key}, {key}", "icon": "rect_rotated"},
]   # T290: the toolbar arrow and the Tools submenu


enum Stage { IDLE, EDGE, WIDTH }

var state := {}
var stage := Stage.IDLE
var rotated := false
var tilt := TiltPlane.new()
var lock := {}        # {} | {"axis": 0/1/2} (plane square to red/green/blue) | {"face": {body, normal, point}} (H657)
var _support := ""    # what a first click would start on, for the tip: "on right face of b1" / "freestanding on the ground" (H695)
var _hovering := false  # the support face is tinted
var _off_face := false  # the drawn rectangle lies wholly off the face it started on (H695)
var _lands := {}     # locked to an axis plane: the board face the rectangle so far lies on, {body, normal, point} (H788)
var _locked_at := {}  # before the first click with an axis locked: {point} under the pointer, for the plane's grid (T621)
var _last_face := {}  # the board face the pointer was last over before the first click: {body, normal, point}

const LOCK_PLANES := ["red", "green", "blue"]
const LOCK_HINT := "arrows lock the plane, ↓ the face"


func setup_context(context: ToolContext) -> void:
	super.setup_context(context)
	tilt.setup(context)


func reset() -> void:
	_clear_gesture()


func _clear_gesture() -> void:
	state = {}
	stage = Stage.IDLE
	press_reset()
	forget_last()
	tilt.reset()
	_set_lock({})
	_last_face = {}
	_lands = {}
	_support = ""
	_hovering = false
	_off_face = false
	if ctx != null: ctx.view.clear_preview()


func variant() -> String:
	return "rotated" if rotated else "rect"


func set_variant(id: String) -> void:
	_clear_gesture()
	rotated = id == "rotated"
	ctx.view.hide_marker()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func toolbar_hint() -> String:
	return tilt.toolbar_hint("%s = %s" % [LeftHand.key_of(TOOL), "Rectangle" if rotated else "Rotated Rectangle"])


func tip() -> String:
	var base := tilt.tip("Rotated Rectangle" if rotated else "Rectangle")
	var label := lock_label()
	var out := base if label == "" else "%s\n%s" % [base, label]
	if label == "" and _support != "" and not tilt.is_active(): out += "\n" + _support
	if not _lands.is_empty(): out += "\non " + _face_name(_lands)
	if _off_face: out += "\nnothing of it lies on the face: it would hang in the air, and Push/Pull could not pull it"
	return out


static func support_text(p: Dictionary, face_name: String) -> String:
	"""What the first corner sits on, from a pick (H695, G13)."""
	if not p.get("hit", false): return ""
	if p.get("rect", "") != "": return "on a drawn profile"
	if p.get("body", "") != "": return "on " + face_name
	if p.get("frame_plane", false):
		var n := Vector3(p["normal"]).abs()
		if n.x > 0.999: return "in vertical frame plane (red)"
		if n.y > 0.999: return "in vertical frame plane (green)"
		return "in vertical frame plane"
	return "freestanding on the ground" if absf(Vector3(p["normal"]).z) > 0.999 else "freestanding (plane through the point)"


static func overlaps_face(tris: PackedVector3Array, n: Vector3, origin: Vector3, x: Vector3, y: Vector3, du: float, dv: float) -> bool:
	"""Whether a rectangle drawn in the face's plane has any of its area on the face (a grid of samples inside it)."""
	const N := 8
	for i in N:
		for j in N:
			var pt: Vector3 = origin + x * (du * (i + 0.5) / N) + y * (dv * (j + 0.5) / N)
			for k in range(0, tris.size(), 3):
				var q := pt - n * (pt - tris[k]).dot(n)
				if point_in_tri(q, tris[k], tris[k + 1], tris[k + 2]): return true
	return false


func lock_label() -> String:
	if lock.has("axis"): return "%s plane (locked)" % LOCK_PLANES[int(lock["axis"])]
	if lock.has("face"):
		return "starting plane (locked)" if lock["face"].is_empty() else "on %s (locked)" % _face_name(lock["face"])
	return ""


func lock_now() -> String:
	var label := lock_label()
	return label if label != "" else "free"


func _face_name(face: Dictionary) -> String:
	var n: Vector3 = face["normal"]
	var k := n.abs().max_axis_index()
	var side: String = ["right", "back", "top"][k] if n[k] > 0 else ["left", "front", "bottom"][k]
	if absf(n[k]) < 0.99: side = "sloped"
	return "%s face of %s" % [side, ctx.model.board_name(face["body"])]


func hint() -> String:
	var base := "Rotated Rectangle: click start, click end of first edge, then click width" if rotated \
		else "Rectangle: click a face or the ground, then click or type  width, height  + Enter"
	return tilt.hint("%s; %s for %s; %s" % [base, LeftHand.key_of(TOOL), "Rectangle" if rotated else "Rotated Rectangle", LOCK_HINT])


func key(event: InputEventKey) -> bool:
	if tilt.key(event, stage == Stage.IDLE):
		forget_last()
		if tilt.is_active(): _set_lock({})
		return true
	if _plane_key(event): return true
	if event.keycode != KEY_R or event.ctrl_pressed or event.meta_pressed or event.alt_pressed:
		return false
	# Once typing a length, letters can belong to its unit.
	if not ctx.ui.typed_text().is_empty(): return false
	set_variant("rect" if rotated else "rotated")
	return true


func busy() -> bool:
	return tilt.is_tilting() or stage != Stage.IDLE


func in_gesture() -> bool:
	return stage != Stage.IDLE or tilt.is_active() or not lock.is_empty()   # (after a rectangle, typing amends it; that isn't a gesture)


func holding() -> bool:
	return busy()


func keys_now() -> Dictionary:
	return {"axes": stage != Stage.IDLE and not (rotated and stage == Stage.WIDTH), "tab": tilt.tab_word(stage == Stage.IDLE),
		"locked": ["plane", int(lock["axis"])] if lock.has("axis") else (["perp", -1] if lock.has("face") else ["free", -1])}


func takes() -> Array:
	"""Width, height; a rotated one's first edge alone, then its width alone or both."""
	var pair := "must" if not rotated or stage == Stage.IDLE else ("may" if stage != Stage.EDGE else "")
	return tilt.takes([{"kind": "length", "pair": pair}])


func accepts(ch: String) -> bool:
	return (super.accepts(ch) or ch == "°") if tilt.is_tilting() else super.accepts(ch)


func enter_pressed() -> void:
	tilt.enter_pressed()


func drawing_plane() -> Dictionary:
	if stage == Stage.IDLE:      # a locked plane shows before the first click too
		if not lock.has("axis") or _locked_at.is_empty(): return {}
		return {"points": [_locked_at.point], "normal": Geo.axis_vector(int(lock["axis"])), "on": ""}
	var points: Array = [state["origin"], state["end"]] if state.get("rotated", false) else [state["origin"]]
	return {"points": points, "normal": state["n"], "on": state["on"]}


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if stage == Stage.EDGE:
		_edge_drag(screen)
	elif stage == Stage.WIDTH:
		_rect_drag(screen)
	elif not tilt.mouse_moved(screen):
		var p := _pick_start(screen)
		_show_support(p)
		_locked_at = {"point": p["point"]} if p.get("hit", false) else {}
		if p.get("hit", false):
			ctx.view.marker(p)
			if lock.has("axis"): ctx.view.guides(p["point"], -1, int(lock["axis"]))
		else:
			ctx.view.hide_marker()


func _show_support(p: Dictionary) -> void:
	"""Say, and tint, the face the rectangle would start on, or that it is freestanding (H695)."""
	var fname := ""
	var on_board: bool = p.get("hit", false) and p.get("body", "") != "" and p.get("rect", "") == "" and ctx.model.has_body(p["body"])
	if on_board: fname = _face_name({"body": p["body"], "normal": p["normal"]})
	var text := support_text(p, fname)
	if not lock.has("face"):
		var want := on_board and not tilt.has_plane()
		if _hovering and not want: ctx.view.clear_face_highlight()
		if want: ctx.view.face_highlight(ctx.model.face_triangles({"body": p["body"], "normal": p["normal"], "point": p["point"]}))
		_hovering = want
	if text != _support:
		_support = text
		ctx.ui.refresh_tip(ctx.pick.cursor())


func click(screen: Vector2) -> void:
	if stage == Stage.IDLE:
		if tilt.click(screen): return
		forget_last()
		var tilted := tilt.has_plane()
		var p := _pick_start(screen)
		if not p.get("hit", false): return
		var on: String = p["body"]
		if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
		if ctx.selection.edit_blocked(on): return
		var n: Vector3 = p["normal"]
		var touch: Dictionary = p.get("touch", {})
		var xdir := tilt.xdir if tilted else Vector3.ZERO
		if tilted: ctx.view.clear_preview()
		if rotated:
			state = {"active": true, "origin": p["point"], "end": p["point"], "n": n, "x": Vector3.ZERO, "y": Vector3.ZERO,
				"touch": touch, "on": on, "du": 0.0, "dv": 0.0, "rotated": true, "point_snap": false, "tilted": tilted, "xdir": xdir}
			state["start"] = {"n": n, "on": on, "x": Vector3.ZERO, "y": Vector3.ZERO, "tilted": tilted}
			stage = Stage.EDGE
			ctx.ui.refresh_measurements()
		else:
			var b := [xdir, n.cross(xdir).normalized()] if tilted else Geo.plane_basis(n)
			state = {"active": true, "touch": touch, "origin": p["point"], "n": n, "x": b[0], "y": b[1], "on": on,
				"du": 0.0, "dv": 0.0, "rotated": false, "point_snap": false, "tilted": tilted, "xdir": xdir}
			state["start"] = {"n": n, "on": on, "x": b[0], "y": b[1], "tilted": tilted}
			state["clicked"] = p.get("clicked", on)
			if on != "" and p["rect"] == "" and not tilted and touch.is_empty():
				state["face"] = {"body": on, "normal": n, "point": p["point"]}
			stage = Stage.WIDTH
			press_started(screen)
	elif stage == Stage.EDGE:
		follow(screen)
		var v := _plane_vec(state["end"] - state["origin"])
		if v.length() < GEOMETRY_TOLERANCE_MM or not pointer_distance_ok(v.length(), state.get("point_snap", false)):
			return
		_lock_edge(v.normalized(), v.length())
	else:
		follow(screen)
		_finish_rect()


func release(screen: Vector2) -> void:
	if rotated or stage != Stage.WIDTH: return
	if not press_released().get("drag", false): return   # a click: the rectangle ends with the next click
	follow(screen)
	_finish_rect()     # a drag: it ends here


func typed(txt: String) -> void:
	if tilt.typed(txt): return
	if stage == Stage.IDLE:
		amend_last(txt)
		return
	if rotated and stage == Stage.EDGE:
		var length := float(txt)
		var v := _plane_vec(state["end"] - state["origin"])
		if not size_ok(length, "A rectangle needs a width") or v.length() < GEOMETRY_TOLERANCE_MM: return
		_lock_edge(v.normalized(), length)
		return
	var parts := txt.split(",")
	if rotated and stage == Stage.WIDTH and parts.size() == 1:
		var width := absf(float(parts[0]))
		if not size_ok(width, "A rectangle needs a height"): return
		var sv := -1.0 if state["dv"] < 0 else 1.0
		commit_rect(state["du"], width * sv)
		return
	if parts.size() != 2: return
	# A minus flips that side's direction from where the pointer is (22,-5 goes the other way up from 22,5; H695).
	var fw := float(parts[0]); var fh := float(parts[1])
	var w := absf(fw); var h := absf(fh)
	if not size_ok(minf(w, h), NEEDS): return
	var su := 1.0 if rotated else (-1.0 if state["du"] < 0 else 1.0)
	var sv := -1.0 if state["dv"] < 0 else 1.0
	if fw < 0 and not rotated: su = -su
	if fh < 0: sv = -sv
	commit_rect(w * su, h * sv)


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	"""SketchUp's after-the-fact typing (I65): width, height, each going the way that side already goes."""
	var parts := txt.split(",")
	if parts.size() != 2 or not (parts[0].strip_edges().is_valid_float() and parts[1].strip_edges().is_valid_float()): return {}
	if not size_ok(minf(float(parts[0]), float(parts[1])), NEEDS): return {}
	for i in 2:
		op.size[i] = float(parts[i])
		if op.corner[i] < 0.0: op.corner[i] = -float(parts[i])
	return {"profile": Profiles.rect_profile(op)}


func vcb_label() -> String:
	var base := "Dimensions"
	if rotated:
		if stage == Stage.EDGE: base = "Length"
		elif stage == Stage.WIDTH: base = "Width"
	return tilt.vcb_label(base)


func vcb_value() -> String:
	if tilt.is_tilting(): return tilt.vcb_value("")
	if stage == Stage.EDGE:
		return ctx.ui.format_length(state["du"])
	if stage == Stage.WIDTH:
		if rotated: return ctx.ui.format_length(absf(state["dv"]))
		return "%s, %s" % [ctx.ui.format_length(absf(state["du"])), ctx.ui.format_length(absf(state["dv"]))]
	if retypable():
		var size: Array = ctx.document.op(last_action.id).size
		return "%s, %s" % [ctx.ui.format_length(size[0]), ctx.ui.format_length(size[1])]
	return ""


func _plane_hit(screen: Vector2) -> Dictionary:
	var ray := ctx.pick.ray(screen)
	var o: Vector3 = ray["origin"]
	var d: Vector3 = ray["direction"]
	var n: Vector3 = state["n"]
	var den := d.dot(n)
	if absf(den) < 1e-6: return {}
	var t: float = (state["origin"] - o).dot(n) / den
	var q: Vector3 = o + d * t
	var p := ctx.pick.snap({"hit": true, "point": q, "normal": n, "body": state["on"], "rect": ""}, screen)
	return {"q": q, "p": p}


func _plane_vec(v: Vector3) -> Vector3:
	var n: Vector3 = state["n"]
	return v - n * v.dot(n)


func _edge_drag(screen: Vector2) -> void:
	var hit := _plane_hit(screen)
	if hit.is_empty(): return
	var p: Dictionary = hit["p"]
	var v := _plane_vec(p["point"] - state["origin"])
	if p.get("snap", "grid") != "grid" and v.length() < GEOMETRY_TOLERANCE_MM:
		p = ctx.pick.on_grid({"hit": true, "point": hit["q"], "normal": state["n"], "body": state["on"], "rect": ""})
		v = _plane_vec(p["point"] - state["origin"])
	ctx.view.marker(p)
	state["point_snap"] = p.get("snap", "") in ["endpoint", "midpoint", "on edge"]
	state["end"] = state["origin"] + v
	state["du"] = v.length()
	ctx.view.preview(PackedVector3Array(), "profile", PackedVector3Array([state["origin"], state["end"]]), Palette.DRAWING_LINE)
	ctx.ui.refresh_measurements()


func _lock_edge(dir: Vector3, length: float) -> void:
	press_reset()
	state["x"] = dir
	state["y"] = state["n"].cross(dir).normalized()
	state["du"] = length
	state["dv"] = 0.0
	state["point_snap"] = false
	stage = Stage.WIDTH
	ctx.view.hide_marker()
	_preview_rect(length, 0.0)
	ctx.ui.refresh_measurements()


func _rect_drag(screen: Vector2) -> void:
	var hit := _plane_hit(screen)
	if hit.is_empty(): return
	var p: Dictionary = hit["p"]
	var v: Vector3 = p["point"] - state["origin"]
	var bad_snap: bool = absf(v.dot(state["y"])) < GEOMETRY_TOLERANCE_MM if state.get("rotated", false) \
		else (absf(v.dot(state["x"])) < GEOMETRY_TOLERANCE_MM or absf(v.dot(state["y"])) < GEOMETRY_TOLERANCE_MM)
	if p.get("snap", "grid") != "grid" and bad_snap:
		# a point snap that leaves a side at zero (the start corner, the edge you started on) can't make a
		# rectangle: ignore it and follow the cursor (I44)
		p = ctx.pick.on_grid({"hit": true, "point": hit["q"], "normal": state["n"], "body": state["on"], "rect": ""})
		v = p["point"] - state["origin"]
	ctx.view.marker(p)
	state["point_snap"] = p.get("snap", "") in ["endpoint", "midpoint", "on edge"]
	if not state.get("rotated", false):
		state["du"] = v.dot(state["x"])
	state["dv"] = v.dot(state["y"])
	_preview_rect(state["du"], state["dv"])
	ctx.ui.refresh_measurements()


func _face_miss(du: float, dv: float) -> bool:
	"""True when the rectangle began on a board's face but none of it lies on that face (H695)."""
	var f: Dictionary = state.get("face", {})
	if f.is_empty() or state.get("on", "") != f["body"] or not Vector3(state["n"]).is_equal_approx(f["normal"]): return false
	if not ctx.model.has_body(f["body"]): return false
	var tris := ctx.model.face_triangles(f)
	if tris.is_empty(): return false
	return not overlaps_face(tris, state["n"], state["origin"], state["x"], state["y"], du, dv)


func _locked_face(du: float, dv: float) -> Dictionary:
	"""The visible board face an axis-locked rectangle lies on, or {} (H788). The first click takes the face beside the
	corner it hits, so the lock's plane can be a board's own end without the pick saying so; left off that board, a
	joined pull made a separate one. The board first clicked goes before others on the same plane."""
	if not lock.has("axis") or state.is_empty() or state["on"] != "" or state.get("tilted", false): return {}
	if absf(du) < GEOMETRY_TOLERANCE_MM or absf(dv) < GEOMETRY_TOLERANCE_MM: return {}
	var origin: Vector3 = state["origin"]
	var axis: Vector3 = state["n"]
	var toward: float = Vector3(ctx.pick.ray(ctx.pick.cursor())["origin"] - origin).dot(axis)
	if absf(toward) < GEOMETRY_TOLERANCE_MM: return {}
	var n := axis * signf(toward)      # only a face looking at the camera
	if state.get("plane_faces", {}).get("n") != n: state["plane_faces"] = {"n": n, "boards": _faces_through(origin, n)}
	for entry in state["plane_faces"]["boards"]:
		if overlaps_face(entry[1], n, origin, state["x"], state["y"], du, dv): return {"body": entry[0], "normal": n, "point": origin}
	return {}


func _faces_through(origin: Vector3, n: Vector3) -> Array:
	"""[[board, its triangles in the plane through `origin` facing `n`]] for each shown board with `origin` on them."""
	var out := []
	var ids: Array = ctx.model.body_ids()
	var first: String = state.get("clicked", "")
	if ids.has(first):
		ids.erase(first)
		ids.push_front(first)
	for bid in ids:
		if ctx.selection.is_hidden(bid) or not ctx.selection.in_context(bid): continue
		var tris := ctx.model.triangles(bid)
		var on_plane := PackedVector3Array()
		for i in range(0, tris.size(), 3):
			var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
			if absf((a - origin).dot(n)) > 0.005 or absf((b - origin).dot(n)) > 0.005 or absf((c - origin).dot(n)) > 0.005: continue
			if (c - a).cross(b - a).dot(n) > 0.0: on_plane.append_array([a, b, c])
		if _on_tris(on_plane, n, origin): out.append([bid, on_plane])
	return out


func _preview_rect(du: float, dv: float) -> void:
	var miss := _face_miss(du, dv) if stage == Stage.WIDTH and not state.get("rotated", false) else false
	if miss != _off_face:
		_off_face = miss
		ctx.ui.refresh_tip(ctx.pick.cursor())
	var lands := _locked_face(du, dv)
	if lands.get("body", "") != _lands.get("body", ""):
		_lands = lands
		ctx.ui.refresh_tip(ctx.pick.cursor())
	var pts := Geo.rect_points(state["origin"], state["x"], state["y"], du, dv)
	var tris := PackedVector3Array([pts[0], pts[1], pts[2], pts[0], pts[2], pts[3]])
	ctx.view.preview(tris, "profile", PackedVector3Array([pts[0], pts[1], pts[1], pts[2], pts[2], pts[3], pts[3], pts[0]]), Palette.DRAWING_LINE)


func _finish_rect() -> void:
	var d: float = absf(state["dv"]) if state.get("rotated", false) else minf(absf(state["du"]), absf(state["dv"]))
	if not pointer_distance_ok(d, state.get("point_snap", false)): return
	commit_rect(state["du"], state["dv"])


func commit_rect(du: float, dv: float, reuse_oid := "") -> void:
	if absf(du) < GEOMETRY_TOLERANCE_MM or absf(dv) < GEOMETRY_TOLERANCE_MM: return
	if reuse_oid == "" and not state.get("rotated", rotated) and _face_miss(du, dv):
		ctx.ui.show_rejection("no part of that rectangle lies on the face it started on: it would hang in the air and Push/Pull could not pull it. Try the other sign on a side, or start it further in")
		return
	var is_rotated: bool = state.get("rotated", rotated)
	var lands := _locked_face(du, dv)
	if not lands.is_empty():
		# The face looks the other way along the axis, or the same: the same rectangle, measured on the face's own axes.
		var across: Vector3 = state["x"] * du + state["y"] * dv
		var b := Geo.plane_basis(lands["normal"])
		if is_rotated: b = [state["x"], Vector3(lands["normal"]).cross(state["x"])]
		state["n"] = lands["normal"]; state["on"] = lands["body"]; state["x"] = b[0]; state["y"] = b[1]
		du = across.dot(b[0]); dv = across.dot(b[1])
	var n: Vector3 = state["n"]
	var xdir: Vector3 = state["xdir"] if state.get("tilted", false) else Vector3.ZERO
	var plane := Geo.plane_ref(state["origin"], n, state["on"], xdir)
	var op := {"type": "rect", "plane": plane,
			   "corner": [minf(0, du), minf(0, dv)], "size": [absf(du), absf(dv)]}
	if is_rotated:
		var x: Vector3 = state["x"]
		op["x"] = [x.x, x.y, x.z]  # unrounded: a 0.001 step turns a snapped corner up to ~0.7 mm off over 1 m
	if reuse_oid != "": op["id"] = reuse_oid
	op = ctx.document.append(op, {"profile": Profiles.rect_profile(op)})
	remember_last(op["id"])
	state = {}
	stage = Stage.IDLE
	_off_face = false
	_lands = {}
	_support = ""
	tilt.reset()
	_set_lock({})
	ctx.view.clear_preview()
	ctx.ui.refresh_measurements()


# ---------------- the plane: arrow-key locks, sticking to a face (H657, T434) ----------------

func _plane_key(e: InputEventKey) -> bool:
	"""Right / Left / Up: the plane square to red / green / blue; Down: the face under the pointer (mid-rectangle,
	the plane it started on). The same key again unlocks. True = handled."""
	if not e.pressed or e.echo or e.ctrl_pressed or e.meta_pressed or e.alt_pressed: return false
	var want := {}
	match e.keycode:
		KEY_RIGHT: want = {"axis": 0}
		KEY_LEFT: want = {"axis": 1}
		KEY_UP: want = {"axis": 2}
		KEY_DOWN: want = {"face": {}}
		_: return false
	if rotated and stage == Stage.WIDTH: return true     # the first edge already fixed the plane
	var screen := ctx.pick.cursor()
	if want.has("face") and stage == Stage.IDLE:
		var face := _face_under(screen)
		if face.is_empty():
			if lock.has("face"): want = {}
			else:
				ctx.ui.show_status("↓ sticks the rectangle to a face: point at a board's face first")
				return true
		else:
			want = {"face": face}
	if _same_lock(want, lock): want = {}
	if tilt.is_active(): tilt.reset()
	_set_lock(want)
	if stage == Stage.IDLE:
		mouse_moved(screen)
	else:
		_replan()
		if stage == Stage.WIDTH: _rect_drag(screen)
		else: _edge_drag(screen)
	ctx.ui.refresh_hint()
	ctx.ui.refresh_tip(screen)
	return true


static func _same_lock(a: Dictionary, b: Dictionary) -> bool:
	if a.has("axis") and b.has("axis"): return int(a["axis"]) == int(b["axis"])
	if a.has("face") and b.has("face"):
		if a["face"].is_empty() or b["face"].is_empty(): return a["face"].is_empty() == b["face"].is_empty()
		return a["face"]["body"] == b["face"]["body"] and Vector3(a["face"]["normal"]).dot(b["face"]["normal"]) > 0.999 \
			and absf((Vector3(a["face"]["point"]) - Vector3(b["face"]["point"])).dot(b["face"]["normal"])) < 0.01
	return false


func _set_lock(want: Dictionary) -> void:
	lock = want
	if ctx == null: return
	ctx.view.clear_guides()
	ctx.view.clear_face_highlight()
	if lock.has("face") and not lock["face"].is_empty():
		ctx.view.face_highlight(ctx.model.face_triangles(lock["face"]))


func _face_under(screen: Vector2) -> Dictionary:
	"""The board face under the pointer as {body, normal, point} (a profile drawn on a face: that face), else {}."""
	var h := ctx.pick.hit(screen)
	if not h.get("hit", false): return {}
	var body: String = h.get("body", "")
	if h.get("rect", "") != "": body = ctx.model.profile(h["rect"]).get("on", "")
	if body == "" or not ctx.model.has_body(body): return {}
	var face := ctx.model.face_at(body, h["normal"], h["point"], h.get("tri", -1))
	if face.is_empty(): return {"body": body, "normal": h["normal"], "point": h["point"]}
	return {"body": body, "normal": Vector3(face["normal"]) if face.has("normal") else h["normal"], "point": h["point"]}


func _replan() -> void:
	"""Mid-rectangle: put its plane through the first corner as the lock says."""
	var start: Dictionary = state.get("start", {})
	if start.is_empty(): return
	var n: Vector3 = start["n"]
	var keep: bool = not lock.has("axis") or (start["on"] != "" and absf(n.dot(Geo.axis_vector(int(lock["axis"])))) > 0.999)
	if keep:
		state["n"] = n; state["on"] = start["on"]; state["x"] = start["x"]; state["y"] = start["y"]
		state["tilted"] = start["tilted"]
	else:
		n = Geo.axis_vector(int(lock["axis"]))
		var b := Geo.plane_basis(n)
		state["n"] = n; state["on"] = ""; state["tilted"] = false
		if not state.get("rotated", false): state["x"] = b[0]; state["y"] = b[1]
		ctx.view.guides(state["origin"], -1, int(lock["axis"]))


func _pick_start(screen: Vector2) -> Dictionary:
	"""Where a first click would start the rectangle, and on what plane."""
	if tilt.has_plane(): return tilt.pick_point(screen)
	if lock.has("face") and not lock["face"].is_empty(): return _pick_on_face(screen, lock["face"])
	var p := draw_start(screen)
	if lock.has("axis"):
		if not p.get("hit", false): return p
		var n := Geo.axis_vector(int(lock["axis"]))
		if (p.get("body", "") != "" or p.get("rect", "") != "") and absf(Vector3(p["normal"]).dot(n)) > 0.999:
			return p          # a face already square to the locked axis: draw on it
		p = p.duplicate()
		p["clicked"] = p.get("body", "")
		p["normal"] = n
		p["body"] = ""
		p["rect"] = ""
		return p
	if p.get("hit", false):
		p = _keep_face(p, screen)
		if p.get("body", "") != "" or p.get("rect", "") != "":
			return p
	var frame := _infer_frame_plane(screen)
	if not frame.is_empty():
		return ctx.pick.snap(frame, screen)
	return p


func _pick_on_face(screen: Vector2, face: Dictionary) -> Dictionary:
	"""The pointer on a stuck face's plane, snapped to what lies on that plane; on the face it names the board."""
	var n: Vector3 = face["normal"]
	var o: Vector3 = face["point"]
	var ray := ctx.pick.ray(screen)
	var den: float = Vector3(ray["direction"]).dot(n)
	if absf(den) < 1e-6: return {"hit": false}
	var t: float = (o - Vector3(ray["origin"])).dot(n) / den
	if t <= 0.0: return {"hit": false}
	var q: Vector3 = Vector3(ray["origin"]) + Vector3(ray["direction"]) * t
	var p := ctx.pick.snap({"hit": true, "point": q, "normal": n, "body": face["body"], "rect": ""}, screen)
	p["point"] = Vector3(p["point"]) - n * (Vector3(p["point"]) - o).dot(n)
	p["normal"] = n
	p["rect"] = ""
	p["body"] = face["body"] if _on_face(face, p["point"]) else ""
	return p


func _keep_face(p: Dictionary, screen: Vector2) -> Dictionary:
	"""A first click a few pixels off a face you were just on (it landed on the ground metres behind) starts on that face
	when one of its edges or corners is within snap reach (H657: William's miss beside a 2-inch post, bundle 201626;
	H710: also when the snapped point is a corner/edge of that face resting on the ground, bundle 201753)."""
	if p.get("body", "") != "" and p.get("rect", "") == "" and ctx.model.has_body(p["body"]):
		_last_face = {"body": p["body"], "normal": p["normal"], "point": p["point"]}
		return p
	if p.get("body", "") != "" or p.get("rect", "") != "" or _last_face.is_empty(): return p
	var f := _last_face
	if not ctx.model.has_body(f["body"]) or ctx.selection.is_hidden(f["body"]): return p
	var near := ctx.pick.point(screen, "", {"n": f["normal"], "p": f["point"]})
	if near.is_empty() or not _on_face(f, near["point"]): return p
	if not p.get("snap", "grid") in ["", "grid"] and near.get("body", "") != f["body"]: return p
	return {"hit": true, "point": near["point"], "normal": f["normal"], "body": f["body"], "rect": "", "snap": near["kind"]}


func _infer_frame_plane(screen: Vector2) -> Dictionary:
	"""When the cursor is in an empty gap bounded by coplanar vertical board faces (e.g. a door frame opening),
	infer that vertical plane so Rectangle doesn't fall back to the ground behind it (H722, William 223732)."""
	var ray := ctx.pick.ray(screen)
	var ro: Vector3 = ray["origin"]
	var rd: Vector3 = ray["direction"]
	if rd.length_squared() < 1e-8: return {}
	var best := {}
	var best_t := INF
	for pl in _vertical_planes():
		var n: Vector3 = pl["n"]
		var den := rd.dot(n)
		if den >= -0.01: continue            # must face the camera
		var t: float = (float(pl["d"]) - ro.dot(n)) / den
		if t <= 0.0 or t >= best_t: continue
		var q: Vector3 = ro + rd * t
		var qu := q.dot(pl["u"])
		var qv := q.z
		var has_l := false; var has_r := false; var has_d := false; var has_u := false
		var ext: PackedFloat32Array = pl["ext"]
		for i in range(0, ext.size(), 4):
			var umin := ext[i]; var umax := ext[i + 1]; var vmin := ext[i + 2]; var vmax := ext[i + 3]
			if vmin <= qv and qv <= vmax:
				if umax < qu: has_l = true
				elif umin > qu: has_r = true
			if umin <= qu and qu <= umax:
				if vmax < qv: has_d = true
				elif vmin > qv: has_u = true
			if has_l and has_r and has_d and has_u:
				break
		if has_l and has_r and has_d and has_u:
			best_t = t
			best = {"hit": true, "point": q, "normal": n, "body": "", "rect": "", "frame_plane": true}
	return best


var _planes_from := {}     # the shown boards' triangles _plane_cache was made from
const BIN_ROW := 1 << 32   # _vertical_planes' bins: offsets in 0.5 mm steps stay well within one row
var _plane_cache: Array = []

func _vertical_planes() -> Array:
	"""The shown boards' vertical faces grouped into planes (within 0.5 mm), each with its unit vector u along the
	plane and its triangles' extents [umin, umax, vmin, vmax] in (u, Z). Grouped again only when a board's triangles
	or the hidden set change, not each frame: on a curved board nearly every triangle is a plane of its own, and
	grouping them on every hover took 3.4 s a frame (H802). Only planes of four triangles or more are kept: a
	triangle can show the gap at most one of its four sides, so fewer can't bound one."""
	var key := {}
	for bid in ctx.model.body_ids():
		if not ctx.selection.is_hidden(bid): key[bid] = ctx.model.triangles(bid)
	if key == _planes_from: return _plane_cache
	_planes_from = key
	var pn := PackedVector3Array()    # each plane's normal, offset and triangles' extents
	var pd := PackedFloat64Array()
	var pu := PackedVector3Array()
	var pcount := PackedInt32Array()
	var tri_plane := PackedInt32Array()    # each vertical triangle's plane, and its extents in (u, Z)
	var tri_ext := PackedFloat32Array()
	var bins := {}            # heading in 2-degree steps * BIN_ROW + offset in 0.5 mm steps -> indices of planes there
	for bid in key:
		var tris: PackedVector3Array = key[bid]
		for i in range(0, tris.size() - 2, 3):
			var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
			var tn := (b - a).cross(c - a)
			var tlen := tn.length()
			if tlen < 1e-6: continue
			tn /= tlen
			if absf(tn.z) > 0.01: continue       # vertical faces only
			var d := tn.dot(a)
			# the first plane made that it lies in (normals within 0.81 degrees, offsets within 0.5 mm): only the
			# bins next to its own can hold one
			var hb := floori(rad_to_deg(atan2(tn.y, tn.x)) / 2.0)
			var db := floori(d / 0.5)
			var j := -1
			for dh in range(-1, 2):
				for dd in range(-1, 2):
					var near: Variant = bins.get(posmod(hb + dh, 180) * BIN_ROW + db + dd)
					if near == null: continue
					for q in near:
						if (j == -1 or q < j) and pn[q].dot(tn) > 0.9999 and absf(pd[q] - d) < 0.5: j = q
			if j == -1:
				j = pn.size()
				var n := Geo.clean_normal(tn)
				pn.append(n); pd.append(d); pu.append(n.cross(Vector3(0, 0, 1)).normalized()); pcount.append(0)
				var k := posmod(floori(rad_to_deg(atan2(n.y, n.x)) / 2.0), 180) * BIN_ROW + db
				if bins.has(k): bins[k].append(j)
				else: bins[k] = [j]
			var u := pu[j]
			var u0 := a.dot(u); var u1 := b.dot(u); var u2 := c.dot(u)
			tri_plane.append(j); pcount[j] += 1
			tri_ext.append_array([minf(u0, minf(u1, u2)), maxf(u0, maxf(u1, u2)), minf(a.z, minf(b.z, c.z)), maxf(a.z, maxf(b.z, c.z))])
	var ext := {}       # plane -> its triangles' extents, for the planes kept
	for t in tri_plane.size():
		var j := tri_plane[t]
		if pcount[j] < 4: continue
		if not ext.has(j): ext[j] = PackedFloat32Array()
		var e: PackedFloat32Array = ext[j]
		e.append_array(tri_ext.slice(t * 4, t * 4 + 4))
		ext[j] = e
	_plane_cache = []
	for j in ext:
		_plane_cache.append({"n": pn[j], "d": pd[j], "u": pu[j], "ext": ext[j]})
	return _plane_cache


func _on_face(face: Dictionary, pt: Vector3) -> bool:
	"""Whether a point on the face's plane lies on the face (its edges count), as FreeCAD will look for it."""
	return _on_tris(ctx.model.face_triangles(face), face["normal"], pt)


static func _on_tris(tris: PackedVector3Array, n: Vector3, pt: Vector3) -> bool:
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		var q := pt - n * (pt - a).dot(n)
		if point_in_tri(q, a, b, c): return true
		for seg in [[a, b], [b, c], [c, a]]:
			if q.distance_to(Geometry3D.get_closest_point_to_segment(q, seg[0], seg[1])) < 0.005: return true
	return false
