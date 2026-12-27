extends RefCounted
## The one drawing plane (H877, I166): what an arrow locks and Tab tilts, shared by every drawing tool
## (tools/drawing.gd), so it lasts through finished shapes and a change of drawing tool.
##
## The lock, before the first click: Right / Left / Up square to the red / green / blue axis (SketchUp's arrows,
## G05), Down the face under the pointer; the same key unlocks. The tilt (T296, H372): Tab enters HINGE (pick a board
## edge, drawn line/profile edge, or red/green/blue axis on the ground), then ANGLE (drag or type degrees, 15° snap
## unless Shift), then SET (the next click starts the shape on it, sending `{origin, normal, xdir}`). Tilting drops
## the lock and locking drops the tilt; Esc or a tool that doesn't draw lets both go (`drop`). From Tab until the tilt is set
## or dropped the measurements box is the angle's (H890): a number typed then never reaches the tool, entered or left in it.
##
## A shape under way can turn off the plane it started on (H884): Line to run along a locked axis that points out of it,
## Arc to go through both its ends. `through` works the plane out and `turned` keeps it until that shape is done; the
## lock or tilt underneath stays for the next one.

const ToolContext := preload("res://tool_context.gd")
const Geo := preload("res://tool_geometry.gd")
const Tool := preload("res://tools/tool.gd")
const RotateTool := preload("res://tools/rotate_tool.gd")
const Palette := preload("res://palette.gd")

const SNAP_DEG := RotateTool.SNAP_DEG
const AXIS_SNAP_PX := 12.0
const DEFAULT_PLANE_MM := 220.0
const ON_PLANE_MM := 0.002      # how far off a plane a point may be and still be on it (`through`)

enum Stage { OFF, HINGE, ANGLE, SET }

const LOCK_PLANES := ["red", "green", "blue"]
const LOCK_HINT := "arrows lock the plane, ↓ the face"

var ctx: ToolContext
var stage := Stage.OFF
var hinge := {}
var angle := 0.0
var free := false
var click_screen := Vector2.ZERO
var normal := Vector3(0, 0, 1)
var xdir := Vector3.ZERO
var origin := Vector3.ZERO
var lock := {}        # {} | {"axis": 0/1/2} | {"face": {body, normal, point}; {} = the plane the shape started on}
var _face_seen := PackedVector3Array()      # the stuck face's board when the face was last found on it
var turned := {}      # {} | {"normal", "why"}: the plane the shape under way turned to (H884)


func setup(context: ToolContext) -> void:
	ctx = context


## Something is locked or tilted.
func held() -> bool:
	_check_face()
	return not lock.is_empty() or stage == Stage.SET


## Let the plane go, lock and tilt.
func drop() -> void:
	turned = {}
	_clear_tilt()
	if not lock.is_empty(): _set_lock({})


## A shape was finished or given up: a tilt half chosen goes, and so does "the plane it started on".
func end_gesture() -> void:
	turned = {}
	if is_tilting(): _clear_tilt()
	if lock.has("face") and lock["face"].is_empty(): _set_lock({})


func _clear_tilt() -> void:
	var was_active := stage != Stage.OFF
	var was_tilting := is_tilting()
	stage = Stage.OFF
	hinge = {}
	angle = 0.0
	free = false
	click_screen = Vector2.ZERO
	normal = Vector3(0, 0, 1)
	xdir = Vector3.ZERO
	origin = Vector3.ZERO
	if ctx != null and was_active:
		ctx.view.clear_see_through()
		ctx.view.clear_preview()
		ctx.view.hide_marker()
		if was_tilting: ctx.ui.clear_typed()


func is_active() -> bool:
	return stage != Stage.OFF


func is_tilting() -> bool:
	return stage == Stage.HINGE or stage == Stage.ANGLE


func has_plane() -> bool:
	return stage == Stage.SET


func tab_key(e: InputEventKey, idle: bool) -> bool:
	if not e.pressed or e.echo or e.keycode != KEY_TAB or e.ctrl_pressed or e.meta_pressed or e.alt_pressed:
		return false
	if stage == Stage.OFF:
		if not idle: return false
		if not lock.is_empty(): _set_lock({})
		stage = Stage.HINGE
		_hover_hinge(ctx.pick.cursor())
		_refresh_ui(ctx.pick.cursor())
		return true
	_clear_tilt()
	_refresh_ui(ctx.pick.cursor())
	return true


func mouse_moved(screen: Vector2) -> bool:
	match stage:
		Stage.HINGE:
			_hover_hinge(screen)
			return true
		Stage.ANGLE:
			_drag_angle(screen)
			return true
		Stage.SET:
			var p := pick_point(screen)
			if not p.is_empty(): ctx.view.marker(p)
			else: ctx.view.hide_marker()
			return true
	return false


func click(screen: Vector2) -> bool:
	if stage == Stage.HINGE:
		var h := _pick_hinge(screen)
		if h.is_empty(): return true
		hinge = h
		click_screen = screen
		angle = 0.0
		_apply_angle(0.0)
		stage = Stage.ANGLE
		_preview_plane()
		_refresh_ui(screen)
		return true
	if stage == Stage.ANGLE:
		_drag_angle(screen)
		_confirm_tilt(screen)
		return true
	return false


func typed(txt: String) -> bool:
	if stage == Stage.HINGE:
		ctx.ui.show_status("Click the hinge first, then type the angle")
		return true
	if stage != Stage.ANGLE: return false
	var deg = RotateTool.parse_angle(txt)
	if deg == null:
		ctx.ui.show_status("Type an angle in degrees (30, 30deg, -15)")
		return true
	angle = float(deg)
	_apply_angle(angle)
	_confirm_tilt(ctx.pick.cursor())
	return true


func enter_pressed() -> bool:
	if stage != Stage.ANGLE: return false
	_confirm_tilt(ctx.pick.cursor())
	return true


func pick_point(screen: Vector2) -> Dictionary:
	var ray := ctx.pick.ray(screen)
	var den: float = ray.direction.dot(normal)
	if absf(den) < 1e-6: return {}
	var t: float = (origin - ray.origin).dot(normal) / den
	if t <= 0.0: return {}
	var q: Vector3 = ray.origin + ray.direction * t
	var p := ctx.pick.snap({"hit": true, "point": q, "normal": normal, "body": "", "rect": ""}, screen)
	p["point"] = p["point"] - normal * (p["point"] - origin).dot(normal)
	p["normal"] = normal
	p["body"] = ""
	p["rect"] = ""
	return p


func plane_spec(pt: Vector3, round_origin := true) -> Dictionary:
	var o := Geo.arr3(pt) if round_origin else [pt.x, pt.y, pt.z]
	return {"origin": o, "normal": [normal.x, normal.y, normal.z], "xdir": [xdir.x, xdir.y, xdir.z]}


func hint(base_hint: String) -> String:
	match stage:
		Stage.HINGE:
			return "Tilt plane: click an edge, drawn line, or axis on the ground as the hinge; Tab or Esc cancels"
		Stage.ANGLE:
			return "Tilt plane: drag or type an angle (30, 30deg) + Enter; Shift = no 15° snap, Tab or Esc cancels"
		Stage.SET:
			return "%s (tilted %s°; Tab or Esc drops tilt)" % [base_hint, str(snappedf(angle, 0.1))]
	return base_hint


func tip(base_tip: String) -> String:
	match stage:
		Stage.HINGE:
			return "pick hinge edge"
		Stage.ANGLE:
			return "%s°%s" % [str(snappedf(angle, 0.1)), "" if free else "  (15° steps; Shift frees)"]
		Stage.SET:
			var tilted := "tilted %s°" % str(snappedf(angle, 0.1))
			return "%s\n%s" % [tilted, base_tip] if base_tip != "" else tilted
	var locked := label()
	if locked == "": return base_tip
	return "%s\n%s" % [base_tip, locked] if base_tip != "" else locked


func tab_word(idle: bool) -> String:
	"""What Tab does now, for the key overlay ("" = nothing)."""
	return "Drop tilt" if is_active() else ("Tilt plane" if idle else "")


func toolbar_hint(base_hint: String) -> String:
	if is_active(): return "Tab = drop tilt"
	return "Tab = tilt plane" if base_hint == "" else "%s    Tab = tilt plane" % base_hint


func takes(forms: Array) -> Array:
	"""While tilting, the box takes the angle (tool.gd `takes`); else the tool's own forms."""
	return [{"kind": "degrees"}] if is_tilting() else forms


func vcb_label(base_label: String) -> String:
	return "Angle" if is_tilting() else base_label


func vcb_value(base_value: String) -> String:
	return "%s°" % str(snappedf(angle, 0.1)) if stage == Stage.ANGLE else base_value


# ---------------- the lock: arrows, and sticking to a face (H657, T434) ----------------

## The plane through all of `points`, its normal toward the camera; ZERO when no one plane holds them. Points in a line
## leave a choice: square to red, green or blue, whichever faces the camera most, else upright.
func through(points: PackedVector3Array) -> Vector3:
	var a := points[0]
	var far := a
	for p in points:
		if p.distance_to(a) > far.distance_to(a): far = p
	var along := (far - a).normalized()
	var off := Vector3.ZERO
	for p in points:
		var o := (p - a).slide(along) if along != Vector3.ZERO else Vector3.ZERO
		if o.length() > off.length(): off = o
	var view: Vector3 = ctx.pick.ray(ctx.pick.cursor())["direction"]
	var n := Vector3.ZERO
	if off.length() > ON_PLANE_MM:
		n = along.cross(off).normalized()
	else:
		for k in 3:
			var axis := Geo.axis_vector(k)
			if absf((far - a).dot(axis)) < ON_PLANE_MM and absf(view.dot(axis)) > absf(view.dot(n)): n = axis
		if n == Vector3.ZERO: n = along.cross(Vector3(0, 0, 1)).normalized()
	n = Geo.clean_normal(n)
	for p in points:
		if absf((p - a).dot(n)) > ON_PLANE_MM: return Vector3.ZERO
	return -n if view.dot(n) > 0.0 else n


## The words for the lock ("green plane (locked)"), "" when nothing is locked.
func label() -> String:
	_check_face()
	if not turned.is_empty(): return "plane turned %s" % turned["why"]
	if lock.has("axis"): return "%s plane (locked)" % LOCK_PLANES[int(lock["axis"])]
	if lock.has("face"):
		return "starting plane (locked)" if lock["face"].is_empty() else "on %s (locked)" % face_name(lock["face"])
	return ""


## The lock as the key overlay wants it: [mode, axis] (tool.gd `keys_now` "locked").
func locked_pair() -> Array:
	if lock.has("axis"): return ["plane", int(lock["axis"])]
	return ["perp", -1] if lock.has("face") else ["free", -1]


## An arrow: lock, or unlock with the same one. `starting`: no shape is under way, so Down takes the face under the
## pointer; with one, the plane it started on. True = the key was an arrow.
func lock_key(e: InputEventKey, starting: bool) -> bool:
	if not e.pressed or e.echo or e.ctrl_pressed or e.meta_pressed or e.alt_pressed: return false
	var want := {}
	match e.keycode:
		KEY_RIGHT: want = {"axis": 0}
		KEY_LEFT: want = {"axis": 1}
		KEY_UP: want = {"axis": 2}
		KEY_DOWN: want = {"face": {}}
		_: return false
	if want.has("face") and starting:
		var face := _face_under(ctx.pick.cursor())
		if face.is_empty():
			if lock.has("face"): want = {}
			else:
				ctx.ui.show_status("↓ sticks the drawing to a face: point at a board's face first")
				return true
		else:
			want = {"face": face}
	if _same_lock(want, lock): want = {}
	if is_active(): _clear_tilt()
	_set_lock(want)
	return true


## A lock or tilt that fixes the plane by itself, whatever is under the pointer.
func fixes_the_plane() -> bool:
	_check_face()
	return has_plane() or (lock.has("face") and not lock["face"].is_empty())


## The pointer on that plane (only when `fixes_the_plane`).
func pick_fixed(screen: Vector2) -> Dictionary:
	return pick_point(screen) if has_plane() else _pick_on_face(screen, lock["face"])


## `p`, a pick of what's under the pointer, turned to the locked axis' plane through its point.
func square(p: Dictionary) -> Dictionary:
	if not lock.has("axis") or not p.get("hit", false): return p
	var n := Geo.axis_vector(int(lock["axis"]))
	if (p.get("body", "") != "" or p.get("rect", "") != "") and absf(Vector3(p["normal"]).dot(n)) > 0.999:
		return p          # a face already square to the locked axis: draw on it
	p = p.duplicate()
	p["clicked"] = p.get("body", "")
	p["normal"] = n
	p["body"] = ""
	p["rect"] = ""
	return p


## The plane held, before the first click, for the grid at `p` (tool.gd `drawing_plane`); {} when none.
func idle_plane(p: Dictionary) -> Dictionary:
	if not p.get("hit", false) or not held(): return {}
	if lock.has("axis"): return {"points": [p["point"]], "normal": Geo.axis_vector(int(lock["axis"])), "on": ""}
	return {"points": [p["point"]], "normal": p["normal"], "on": p.get("body", "")}


## Show the lock at the pointer: the axis' plane there, or the stuck face in the hover tint.
func show_at(p: Dictionary) -> void:
	if lock.has("axis") and p.get("hit", false): ctx.view.guides(p["point"], -1, int(lock["axis"]))
	elif lock.has("face") and not lock["face"].is_empty():
		ctx.view.face_highlight(ctx.model.face_triangles(lock["face"]))


## The visible board face a shape on an axis-locked or turned plane lies on, or {} (H788). The first click takes the face beside
## the corner it hits, so the lock's plane can be a board's own end without the pick saying so; left off that board, a
## joined pull made a separate one. `samples`: points over the shape, its start at `start`; `first`: the board clicked,
## which goes before others on the same plane; `cache`: a Dictionary kept for this shape.
func board_under(start: Vector3, samples: PackedVector3Array, first: String, cache: Dictionary) -> Dictionary:
	if (turned.is_empty() and not lock.has("axis")) or samples.is_empty(): return {}
	var axis: Vector3 = Geo.axis_vector(int(lock["axis"])) if turned.is_empty() else turned["normal"]
	var toward: float = Vector3(ctx.pick.ray(ctx.pick.cursor())["origin"] - start).dot(axis)
	if absf(toward) < Tool.GEOMETRY_TOLERANCE_MM: return {}
	var n := axis * signf(toward)      # only a face looking at the camera
	if cache.get("at") != [start, n]:
		cache["at"] = [start, n]
		cache["boards"] = _faces_through(start, n, first)
	for entry in cache["boards"]:
		if overlaps(entry[1], n, samples): return {"body": entry[0], "normal": n, "point": start}
	return {}


## Whether any of `samples` lies over the triangles of a face with normal `n`.
static func overlaps(tris: PackedVector3Array, n: Vector3, samples: PackedVector3Array) -> bool:
	for pt in samples:
		for k in range(0, tris.size(), 3):
			var q := pt - n * (pt - tris[k]).dot(n)
			if Tool.point_in_tri(q, tris[k], tris[k + 1], tris[k + 2]): return true
	return false


func face_name(face: Dictionary) -> String:
	var n: Vector3 = face["normal"]
	var k := n.abs().max_axis_index()
	var side: String = ["right", "back", "top"][k] if n[k] > 0 else ["left", "front", "bottom"][k]
	if absf(n[k]) < 0.99: side = "sloped"
	return "%s face of %s" % [side, ctx.model.board_name(face["body"])]


## Whether a point on the face's plane lies on the face (its edges count), as FreeCAD will look for it.
func on_face(face: Dictionary, pt: Vector3) -> bool:
	return _on_tris(ctx.model.face_triangles(face), face["normal"], pt)


static func _on_tris(tris: PackedVector3Array, n: Vector3, pt: Vector3) -> bool:
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		var q := pt - n * (pt - a).dot(n)
		if Tool.point_in_tri(q, a, b, c): return true
		for seg in [[a, b], [b, c], [c, a]]:
			if q.distance_to(Geometry3D.get_closest_point_to_segment(q, seg[0], seg[1])) < 0.005: return true
	return false


## [[board, its triangles in the plane through `start` facing `n`]] for each shown board with `start` on them.
func _faces_through(start: Vector3, n: Vector3, first: String) -> Array:
	var out := []
	var ids: Array = ctx.model.body_ids()
	if ids.has(first):
		ids.erase(first)
		ids.push_front(first)
	for bid in ids:
		if ctx.selection.is_hidden(bid) or not ctx.selection.in_context(bid): continue
		var tris := ctx.model.triangles(bid)
		var on_plane := PackedVector3Array()
		for i in range(0, tris.size(), 3):
			var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
			if absf((a - start).dot(n)) > 0.005 or absf((b - start).dot(n)) > 0.005 or absf((c - start).dot(n)) > 0.005: continue
			if (c - a).cross(b - a).dot(n) > 0.0: on_plane.append_array([a, b, c])
		if _on_tris(on_plane, n, start): out.append([bid, on_plane])
	return out


static func _same_lock(a: Dictionary, b: Dictionary) -> bool:
	if a.has("axis") and b.has("axis"): return int(a["axis"]) == int(b["axis"])
	if a.has("face") and b.has("face"):
		if a["face"].is_empty() or b["face"].is_empty(): return a["face"].is_empty() == b["face"].is_empty()
		return a["face"]["body"] == b["face"]["body"] and Vector3(a["face"]["normal"]).dot(b["face"]["normal"]) > 0.999 \
			and absf((Vector3(a["face"]["point"]) - Vector3(b["face"]["point"])).dot(b["face"]["normal"])) < 0.01
	return false


func _set_lock(want: Dictionary) -> void:
	lock = want
	_face_seen = PackedVector3Array()
	if ctx == null: return
	ctx.view.clear_guides()
	ctx.view.clear_face_highlight()
	if lock.has("face") and not lock["face"].is_empty():
		ctx.view.face_highlight(ctx.model.face_triangles(lock["face"]))


## A face the plane was stuck to that has gone takes the lock with it: its board deleted or undone, or the face moved by a
## pull, an undo or a retyped length (H884).
func _check_face() -> void:
	if not lock.has("face") or lock["face"].is_empty(): return
	var face: Dictionary = lock["face"]
	var gone: bool = not ctx.model.has_body(face["body"])
	var tris := ctx.model.triangles(face["body"])
	if not gone and (tris == _face_seen or not ctx.model.face_triangles(face).is_empty()):
		_face_seen = tris          # looked for again only when the board changes
		return
	_set_lock({})
	ctx.ui.show_status("The drawing plane let go: " + ("the board it was on is gone" if gone else "the %s has moved" % face_name(face)))


## The board face under the pointer as {body, normal, point} (a profile drawn on a face: that face), else {}.
func _face_under(screen: Vector2) -> Dictionary:
	var h := ctx.pick.hit(screen)
	if not h.get("hit", false): return {}
	var body: String = h.get("body", "")
	if h.get("rect", "") != "": body = ctx.model.profile(h["rect"]).get("on", "")
	if body == "" or not ctx.model.has_body(body): return {}
	var face := ctx.model.face_at(body, h["normal"], h["point"], h.get("tri", -1))
	if face.is_empty(): return {"body": body, "normal": h["normal"], "point": h["point"]}
	return {"body": body, "normal": Vector3(face["normal"]) if face.has("normal") else h["normal"], "point": h["point"]}


## The pointer on a stuck face's plane, snapped to what lies on that plane; on the face it names the board.
func _pick_on_face(screen: Vector2, face: Dictionary) -> Dictionary:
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
	p["body"] = face["body"] if on_face(face, p["point"]) else ""
	return p


func _confirm_tilt(screen: Vector2) -> void:
	stage = Stage.SET
	ctx.ui.clear_typed()
	ctx.view.clear_see_through()
	_preview_plane(false)
	var p := pick_point(screen)
	if not p.is_empty(): ctx.view.marker(p)
	else: ctx.view.hide_marker()
	_refresh_ui(screen)


func _refresh_ui(screen: Vector2) -> void:
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


func _hover_hinge(screen: Vector2) -> void:
	var h := _pick_hinge(screen)
	if h.is_empty():
		ctx.view.clear_see_through()
		ctx.view.hide_marker()
		ctx.ui.refresh_tip(screen)
		return
	ctx.view.see_through(PackedVector3Array([h.a, h.b]), Palette.TILT_HINGE)
	ctx.view.marker({"hit": true, "point": h.hover_point, "snap": "on edge"})
	ctx.ui.refresh_tip(screen)


func _drag_angle(screen: Vector2) -> void:
	var ray := ctx.pick.ray(screen)
	var d: Vector3 = ray.direction
	var hdir: Vector3 = hinge.dir
	var n0: Vector3 = hinge.n0
	var u0: Vector3 = hinge.u0
	var den := d.dot(hdir)
	var deg := 0.0
	var used_ray := false
	if absf(den) >= 0.15:
		var t: float = (Vector3(hinge.origin) - Vector3(ray.origin)).dot(hdir) / den
		if t > 0.0:
			used_ray = true
			var q: Vector3 = Vector3(ray.origin) + d * t
			var v: Vector3 = q - Vector3(hinge.origin)
			v -= hdir * v.dot(hdir)
			if v.length() >= 1.0:
				var vu: float = v.dot(u0)
				var vn: float = v.dot(n0)
				deg = rad_to_deg(atan2(vn, vu if vu >= 0.0 else -vu))
				if vu < 0.0: deg = -deg
	if not used_ray:
		deg = (click_screen.y - screen.y) * 0.5
	free = Input.is_key_pressed(KEY_SHIFT)
	if not free: deg = snappedf(deg, SNAP_DEG)
	angle = deg
	_apply_angle(angle)
	_preview_plane()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


func _apply_angle(deg: float) -> void:
	var hdir: Vector3 = hinge.dir
	var n0: Vector3 = hinge.n0
	var rot := Quaternion(hdir, deg_to_rad(deg))
	normal = (rot * n0).normalized()
	xdir = hdir
	origin = hinge.origin


func _preview_plane(show_hinge := true) -> void:
	var a: Vector3 = hinge.a
	var b: Vector3 = hinge.b
	var span := a.distance_to(b)
	if span < 20.0:
		var mid := (a + b) * 0.5
		a = mid - hinge.dir * (DEFAULT_PLANE_MM * 0.5)
		b = mid + hinge.dir * (DEFAULT_PLANE_MM * 0.5)
		span = DEFAULT_PLANE_MM
	var depth := clampf(span, 120.0, 300.0)
	var u := normal.cross(hinge.dir).normalized()
	var side_u := u if angle >= 0.0 else -u
	var q0 := a
	var q1 := b
	var q2 := b + side_u * depth
	var q3 := a + side_u * depth
	var tris := PackedVector3Array([q0, q1, q2, q0, q2, q3])
	var lines := PackedVector3Array([q0, q1, q1, q2, q2, q3, q3, q0])
	ctx.view.preview(tris, "draft", lines, Palette.DRAFT_EDGE)
	if show_hinge:
		ctx.view.see_through(PackedVector3Array([a, b]), Palette.TILT_HINGE)


func _pick_hinge(screen: Vector2) -> Dictionary:
	var best_gap := maxf(ctx.pick.snap_radius(), AXIS_SNAP_PX)
	var best := {}
	var ray := ctx.pick.ray(screen)
	# 1. Board edges
	for bid in ctx.model.body_ids():
		if ctx.selection.is_hidden(bid): continue
		var edge := ctx.pick.board_edge(screen, bid)
		if edge.is_empty(): continue
		var gap := _segment_screen_gap(screen, edge.a, edge.b)
		if gap < best_gap:
			best_gap = gap
			best = {"a": edge.a, "b": edge.b}
	# 2. Drawn lines and profiles
	for did in ctx.model.drawing_ids():
		if ctx.selection.is_hidden(did): continue
		var segs := _drawing_segments(did)
		for i in range(0, segs.size(), 2):
			var a := segs[i]
			var b := segs[i + 1]
			if a.distance_to(b) < 1e-4: continue
			var gap := _segment_screen_gap(screen, a, b)
			if gap < best_gap:
				best_gap = gap
				best = {"a": a, "b": b}
	# 3. Red / green / blue axes on the ground
	if best.is_empty():
		for ax in 3:
			var dir := Geo.axis_vector(ax)
			var q := _closest_on_segment_to_ray(-dir * 10000.0, dir * 10000.0, ray.origin, ray.direction)
			var proj := ctx.pick.project(q)
			if proj.behind: continue
			var gap := screen.distance_to(proj.screen)
			if gap < best_gap:
				best_gap = gap
				best = {
					"a": q - dir * (DEFAULT_PLANE_MM * 0.5),
					"b": q + dir * (DEFAULT_PLANE_MM * 0.5),
					"hover_point": q,
				}
	if best.is_empty(): return {}
	var a: Vector3 = best.a
	var b: Vector3 = best.b
	if b < a:
		var tmp := a
		a = b
		b = tmp
	var dir := (b - a).normalized()
	var hover_pt: Vector3 = best.get("hover_point", _closest_on_segment_to_ray(a, b, ray.origin, ray.direction))
	var n0: Vector3
	if absf(dir.z) < 0.99:
		n0 = (Vector3(0, 0, 1) - dir * dir.z).normalized()
	else:
		var hit := ctx.pick.hit(screen)
		if hit.get("hit", false) and absf(hit.normal.dot(dir)) < 0.1:
			n0 = (hit.normal - dir * hit.normal.dot(dir)).normalized()
		else:
			n0 = Vector3(0, -1, 0)
	var u0 := n0.cross(dir).normalized()
	return {"a": a, "b": b, "dir": dir, "origin": a, "n0": n0, "u0": u0, "hover_point": hover_pt}


func _drawing_segments(did: String) -> PackedVector3Array:
	var dr := ctx.model.drawing(did)
	if not dr.is_empty():
		var segs: PackedVector3Array = dr.get("segments", PackedVector3Array())
		if not segs.is_empty(): return segs
	var prof := ctx.model.profile(did)
	var out := PackedVector3Array()
	if prof.get("kind", "") in ["rect", "polygon"]:
		var pts: PackedVector3Array = PackedVector3Array(prof.get("pts", []))
		for i in pts.size():
			out.append(pts[i])
			out.append(pts[(i + 1) % pts.size()])
	return out


func _segment_screen_gap(screen: Vector2, a: Vector3, b: Vector3) -> float:
	var sa := ctx.pick.project(a)
	var sb := ctx.pick.project(b)
	if sa.behind or sb.behind: return INF
	var closest := Geometry2D.get_closest_point_to_segment(screen, sa.screen, sb.screen)
	return screen.distance_to(closest)


static func _closest_on_segment_to_ray(p0: Vector3, p1: Vector3, o: Vector3, d: Vector3) -> Vector3:
	var u := p1 - p0
	var w0 := p0 - o
	var a := u.dot(u); var b := u.dot(d); var c := d.dot(d)
	var dd := u.dot(w0); var e := d.dot(w0)
	var denom := a * c - b * b
	var s := clampf((b * e - c * dd) / denom, 0.0, 1.0) if absf(denom) > 1e-8 else 0.0
	return p0 + u * s
