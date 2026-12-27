extends "res://tools/drawing.gd"
const Profiles := preload("res://profiles.gd")
## Rectangle (R): click a face or the ground, then click or type  width, height  + Return.
## Pressing R again toggles Rotated Rectangle (3-point: start, first edge, width; I64).
## Started with a click, it ends with a click; started with a press-and-drag (or a press held down), it ends
## when you let go (tool.gd, I43).
##
## Context-only: `takes` says whether the box wants a pair now; optional `"x"` unit first-edge vector
## for rotated rects; `retype_op` is the after-the-fact dimension typing.
## Entry points: commit_rect, takes.
##
## The plane is the drawing tools' (drawing.gd, draw_plane.gd). Rectangle's own: pressed after the first click, an
## arrow stands the rectangle up through its first corner (Down: back on the plane it started on). A first click that
## slips just off the face you were on (a narrow face's edge) still starts on that face when its edge or corner is
## within snap reach (`_keep_face`).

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
var _support := ""    # what a first click would start on, for the tip: "on right face of b1" / "freestanding on the ground" (H695)
var _hovering := false  # the support face is tinted
var _off_face := false  # the drawn rectangle lies wholly off the face it started on (H695)
var _last_face := {}  # the board face the pointer was last over before the first click: {body, normal, point}



func reset_shape() -> void:
	state = {}
	stage = Stage.IDLE
	_last_face = {}
	_support = ""
	_hovering = false
	_off_face = false
	if ctx != null: ctx.view.clear_preview()


func variant() -> String:
	return "rotated" if rotated else "rect"


func set_variant(id: String) -> void:
	reset()
	rotated = id == "rotated"
	ctx.view.hide_marker()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func shape_toolbar_hint() -> String:
	return "%s = %s" % [LeftHand.key_of(TOOL), "Rectangle" if rotated else "Rotated Rectangle"]


func shape_tip() -> String:
	return "Rotated Rectangle" if rotated else "Rectangle"


func tip() -> String:
	var out := super.tip()
	if not draw_plane.held() and not draw_plane.is_active() and _support != "": out += "\n" + _support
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
	"""Whether a rectangle drawn in the face's plane has any of its area on the face."""
	return DrawPlane.overlaps(tris, n, _samples(origin, x, y, du, dv))


static func _samples(origin: Vector3, x: Vector3, y: Vector3, du: float, dv: float) -> PackedVector3Array:
	"""A grid of points inside the rectangle."""
	const N := 8
	var out := PackedVector3Array()
	for i in N:
		for j in N:
			out.append(origin + x * (du * (i + 0.5) / N) + y * (dv * (j + 0.5) / N))
	return out


func shape_hint() -> String:
	var base := "Rotated Rectangle: click start, click end of first edge, then click width" if rotated \
		else "Rectangle: click a face or the ground, then click or type  width, height  + Enter"
	return "%s; %s for %s; %s" % [base, LeftHand.key_of(TOOL), "Rectangle" if rotated else "Rotated Rectangle", DrawPlane.LOCK_HINT]


func shape_key(event: InputEventKey) -> bool:
	if stage != Stage.IDLE and event.keycode in ARROW_KEYS:
		if rotated and stage == Stage.WIDTH: return true     # the first edge already fixed the plane
		if not draw_plane.lock_key(event, false): return false
		var screen := ctx.pick.cursor()
		_replan()
		if stage == Stage.WIDTH: _rect_drag(screen)
		else: _edge_drag(screen)
		ctx.ui.refresh_hint()
		ctx.ui.refresh_tip(screen)
		return true
	if event.keycode != KEY_R or event.ctrl_pressed or event.meta_pressed or event.alt_pressed:
		return false
	# Once typing a length, letters can belong to its unit.
	if not ctx.ui.typed_text().is_empty(): return false
	set_variant("rect" if rotated else "rotated")
	return true


func started() -> bool:
	return stage != Stage.IDLE


func axes_now() -> bool:
	return stage != Stage.IDLE and not (rotated and stage == Stage.WIDTH)


func shape_takes() -> Array:
	"""Width, height; a rotated one's first edge alone, then its width alone or both."""
	var pair := "must" if not rotated or stage == Stage.IDLE else ("may" if stage != Stage.EDGE else "")
	return [{"kind": "length", "pair": pair}]


func shape_plane() -> Dictionary:
	var points: Array = [state["origin"], state["end"]] if state.get("rotated", false) else [state["origin"]]
	return {"points": points, "normal": state["n"], "on": state["on"]}


func shape_move(screen: Vector2) -> void:
	if stage == Stage.EDGE: _edge_drag(screen)
	else: _rect_drag(screen)


func hover(screen: Vector2) -> Dictionary:
	var p := start_pick(screen)
	_show_support(p)
	if p.get("hit", false): ctx.view.marker(p)
	else: ctx.view.hide_marker()
	return p


func _show_support(p: Dictionary) -> void:
	"""Say, and tint, the face the rectangle would start on, or that it is freestanding (H695)."""
	var fname := ""
	var on_board: bool = p.get("hit", false) and p.get("body", "") != "" and p.get("rect", "") == "" and ctx.model.has_body(p["body"])
	if on_board: fname = draw_plane.face_name({"body": p["body"], "normal": p["normal"]})
	var text := support_text(p, fname)
	if not draw_plane.lock.has("face"):
		var want: bool = on_board and not draw_plane.has_plane()
		if _hovering and not want: ctx.view.clear_face_highlight()
		if want: ctx.view.face_highlight(ctx.model.face_triangles({"body": p["body"], "normal": p["normal"], "point": p["point"]}))
		_hovering = want
	if text != _support:
		_support = text
		ctx.ui.refresh_tip(ctx.pick.cursor())


func shape_click(screen: Vector2) -> void:
	if stage == Stage.IDLE:
		forget_last()
		var tilted: bool = draw_plane.has_plane()
		var p := start_pick(screen)
		if not p.get("hit", false): return
		var on: String = p["body"]
		if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
		if ctx.selection.edit_blocked(on): return
		var n: Vector3 = p["normal"]
		var touch: Dictionary = p.get("touch", {})
		var xdir: Vector3 = draw_plane.xdir if tilted else Vector3.ZERO
		if tilted: ctx.view.clear_preview()
		if rotated:
			state = {"active": true, "origin": p["point"], "end": p["point"], "n": n, "x": Vector3.ZERO, "y": Vector3.ZERO,
				"touch": touch, "on": on, "du": 0.0, "dv": 0.0, "rotated": true, "point_snap": false, "tilted": tilted, "xdir": xdir}
			state["start"] = {"n": n, "on": on, "x": Vector3.ZERO, "y": Vector3.ZERO, "tilted": tilted}
			state["clicked"] = p.get("clicked", on)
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


func shape_typed(txt: String) -> void:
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


func shape_label() -> String:
	if rotated and stage == Stage.EDGE: return "Length"
	if rotated and stage == Stage.WIDTH: return "Width"
	return "Dimensions"


func shape_value() -> String:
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
	"""The board face an axis-locked rectangle lies on, or {} (H788, drawing.gd `board_for`)."""
	if state.is_empty() or absf(du) < GEOMETRY_TOLERANCE_MM or absf(dv) < GEOMETRY_TOLERANCE_MM: return {}
	return board_for(state, state["origin"], _samples(state["origin"], state["x"], state["y"], du, dv))


func _preview_rect(du: float, dv: float) -> void:
	var miss := _face_miss(du, dv) if stage == Stage.WIDTH and not state.get("rotated", false) else false
	if miss != _off_face:
		_off_face = miss
		ctx.ui.refresh_tip(ctx.pick.cursor())
	note_lands(_locked_face(du, dv))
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
	var board := _locked_face(du, dv)
	if not board.is_empty():
		# The face looks the other way along the axis, or the same: the same rectangle, measured on the face's own axes.
		var across: Vector3 = state["x"] * du + state["y"] * dv
		var b := Geo.plane_basis(board["normal"])
		if is_rotated: b = [state["x"], Vector3(board["normal"]).cross(state["x"])]
		state["n"] = board["normal"]; state["on"] = board["body"]; state["x"] = b[0]; state["y"] = b[1]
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
	lands = {}
	_support = ""
	draw_plane.end_gesture()
	ctx.view.clear_preview()
	ctx.ui.refresh_measurements()


func _replan() -> void:
	"""Mid-rectangle: put its plane through the first corner as the lock says."""
	var start: Dictionary = state.get("start", {})
	if start.is_empty(): return
	var n: Vector3 = start["n"]
	var lock: Dictionary = draw_plane.lock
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


func free_pick(p: Dictionary, screen: Vector2) -> Dictionary:
	"""With nothing locked: the face just left (`_keep_face`), else the board face or profile under the pointer, else an
	opening's own plane."""
	if p.get("hit", false):
		p = _keep_face(p, screen)
		if p.get("body", "") != "" or p.get("rect", "") != "":
			return p
	var frame := _infer_frame_plane(screen)
	if not frame.is_empty():
		return ctx.pick.snap(frame, screen)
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
	if near.is_empty() or not draw_plane.on_face(f, near["point"]): return p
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
