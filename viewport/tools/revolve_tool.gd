extends "res://tools/tool.gd"
## Revolve (T607, H847): a drawing spun round a centre line, into a new board, onto a board, or out of one.
##
## Either order: click a drawing (or have it selected) and draw the centre line, or draw the line and the drawing is
## guessed. The line counts as an edge, so it splits the drawing into closed areas (`../revolve_shape.gd`): one side
## closed is used, two are asked about, none shows the dashed lines that would close it. The solid shows as soon as the
## side is known; Return or a click makes it, one `revolve` op (worker/revolve.py).
## Entry points: TOOL, enter_pressed, commit.
const Shape := preload("res://revolve_shape.gd")
const PushTool := preload("res://tools/push_tool.gd")
const Profiles := preload("res://profiles.gd")

const TOOL := {"id": "revolve", "label": "Revolve", "key": KEY_NONE, "order": 41, "show_links": true}
const ENCLOSE := "Enclose the area next to the dotted line to complete the revolve"      # William's words
const POINT_SNAPS := Geo.POINT_SNAPS
const MODES := ["new", "join", "cut"]
const MODE_WORDS := {"new": "New board", "join": "Join", "cut": "Cut"}
const LIVE_STEPS := 24         # facets in a whole turn while the centre line follows the pointer
const PICK_PX := 6.0           # how near an edge the pointer picks it, as inference.gd drawing_hit
const DASH_PX := 8.0           # how long the centre line's dots are on screen
const KEEP_GUESS := 0.8        # another drawing must be this much nearer before the guess changes

## {} while nothing is picked, else some of: ids (the drawings), picked (chosen, not guessed), n / p / on (the plane),
## a / b (the line's ends while it's drawn), pending (what this press does if it's a click), axis {point, dir}, close
## (lines that close it), side, left_out (areas clicked out), own (the start of a closing line you draw), lock.
var state := {}
var angle := 360.0
var mode := "new"
var _parked := {}              # an unclosed revolve left for another drawing tool: it carries on when you come back
var _split := {}               # the last split: {sides: {1: [], -1: []}, ends, offer}
var _seen := []                # the strokes _sorted was worked out from
var _sorted := []              # the drawings on screen
var _targets := []             # boards the solid reaches into, the most first
var _target := ""
var _over := ""                # the drawing or line under the pointer, for the tip
var _hover_side := 0


# ---------------- the tool's interface ----------------
func reset() -> void:
	if ctx != null and state.has("axis") and _step() == "close" and not ctx.ui.tool_active("revolve"):
		_parked = {"state": state.duplicate(true), "angle": angle, "strokes": _drawing().get("strokes", [])}
	elif not state.is_empty(): _parked = {}
	_drop()
	forget_last()


func _drop() -> void:
	state = {}
	angle = 360.0
	mode = "new"
	_split = {}
	_targets = []
	_target = ""
	_over = ""
	_hover_side = 0
	press_reset()
	if ctx == null: return
	ctx.view.clear_preview()
	ctx.view.clear_dashed()
	ctx.view.clear_guides()
	ctx.view.clear_see_through()
	ctx.view.clear_face_highlight()


func _step() -> String:
	"""Where the gesture is: "start", "line" (a drawing picked), "drawing" (the line follows the pointer), "close",
	"side" (both are closed), "ready"."""
	if state.has("a"): return "drawing"
	if not state.has("axis"): return "line" if state.has("ids") else "start"
	if state.get("side", 0) != 0: return "ready"
	return "side" if _split.get("sides", {}).get(1, []).size() > 0 else "close"


func busy() -> bool: return state.has("a") or state.has("axis") or state.get("picked", false)
func in_gesture() -> bool: return busy() or state.has("pending")    # The click is used on release (T433).
func holding() -> bool: return busy()
func edits_from_outside() -> bool: return state.has("axis") and mode != "new"
func takes() -> Array: return [{"kind": "degrees"}]
func accepts(ch: String) -> bool: return super.accepts(ch) or ch == "°"
func vcb_label() -> String: return "Angle"
func vcb_value() -> String: return "%s°" % str(snappedf(angle, 0.01)) if busy() else ""
func mode_badge() -> String: return "" if mode == "new" or not state.has("axis") else {"join": "joined", "cut": "cut"}[mode]
func mode_now() -> Dictionary: return {"mode": mode, "step": _step()}


func keys_now() -> Dictionary:
	return {"axes": state.has("a"), "option": MODE_WORDS[_next_mode()] if _step() == "ready" and not _targets.is_empty() else ""}


func hint() -> String:
	match _step():
		"line": return "Revolve: draw the centre line: click an edge or a round board to use its line, or two points; %s" % AXIS_LOCK_HINT
		"drawing": return "Revolve: click the centre line's other end; %s; Esc cancels" % AXIS_LOCK_HINT
		"close": return ENCLOSE
		"side": return "Revolve: click the side to spin"
		"ready": return "Revolve: click or Return makes it · type degrees for less than a whole turn · Esc cancels"
	return "Revolve: click a drawing, or draw the centre line first"


func tip() -> String:
	match _step():
		"start":
			if _drawings().is_empty(): return "" if retypable() else "Draw an outline first, then revolve it"
			return {"drawing": "Click to spin this drawing", "whole": "Click to use this as the centre line"}.get(_over, "Click two points for the centre line")
		"line": return "Click to use this as the centre line" if _over == "whole" else "Click the start of the centre line"
		"drawing": return "Click the other end of the centre line"
		"close":
			if state.has("own"): return "Click the other end of the closing line"
			return ENCLOSE + ("\nReturn accepts the dashes · Click two points to close it yourself" if not _split.offer.is_empty() else "\nClick two points to add a closing line")
		"side": return "Click to spin this side" if _hover_side != 0 else "Click the side to spin"
		"ready":
			if _over == "drawing": return "Click to spin this drawing instead"
			if _over == "side": return "Click to spin this side instead"
			var what: String = MODE_WORDS[mode]
			if mode != "new": what = "%s %s" % ["Join to" if mode == "join" else "Cut", ctx.model.board_name(_target)]
			if _over == "in": what += "\nClick to leave this area out"
			elif _over == "out": what += "\nClick to add this area"
			if not _targets.is_empty(): return what + " · ⌥ " + MODE_WORDS[_next_mode()].to_lower()
			if _over == "": what += "\nReturn to finish · Type degrees, minus to reverse"
			return what
	return ""


func key(e: InputEventKey) -> bool:
	if e.keycode == KEY_ALT:
		if _step() != "ready": return false
		if _targets.is_empty():
			ctx.ui.show_status("It doesn't reach a board, so there is nothing to join or cut")
			return true
		mode = _next_mode()
		_show()
		_refresh()
		return true
	if state.has("a") and axis_lock_key(e, state):
		if state.get("lock_mode", "") == "plane":       # the line already has its plane
			state["lock"] = -1
			state["lock_mode"] = "free"
		elif state.get("lock_mode", "") == "axis" and lock_dir(state, state.n) == Vector3.ZERO:
			ctx.ui.show_status("That axis points straight out of the drawing's plane")
		_follow_line(ctx.pick.cursor())
		_refresh()
		return true
	return false


func _next_mode() -> String:
	return MODES[(MODES.find(mode) + 1) % 3]


func _refresh() -> void:
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


# ---------------- the drawings ----------------
func _drawings() -> Array:
	"""Every drawing you could spin: in reach, shown, and not used up."""
	var strokes := []
	for id in ctx.model.drawing_ids():
		if ctx.selection.is_hidden(id) or not ctx.selection.in_context(id): continue
		var d: Dictionary = ctx.model.drawing(id)
		if d.is_empty(): continue
		var pts := PackedVector3Array()
		if not d.segments.is_empty():
			pts.append(d.segments[0])
			for i in range(1, d.segments.size(), 2): pts.append(d.segments[i])
		else:
			var profile: Dictionary = ctx.model.profile(id)
			if profile.get("kind", "rect") == "line" or profile.get("pts", []).is_empty(): continue     # its lines are there themselves
			pts = PackedVector3Array(profile.pts)
			pts.append(pts[0])
		if pts.size() > 1: strokes.append({"id": id, "on": d.on, "n": d.normal, "pts": pts})
	if strokes != _seen:
		_seen = strokes
		_sorted = Shape.drawings(strokes)
	return _sorted


func _drawing() -> Dictionary:
	"""The one being spun as it stands now, with what you've drawn onto it since; {} when it's gone."""
	var ids: Array = state.get("ids", [])
	var parts := _drawings().filter(func(d): return d.ids.any(func(id): return ids.has(id)))
	return {} if parts.is_empty() else Shape.merged(parts)


func _take_selected() -> void:
	"""Started with drawings selected: they're the ones to spin."""
	var ids := ctx.selection.ids()
	var parts := _drawings().filter(func(d): return d.ids.any(func(id): return ids.has(id)))
	if not parts.is_empty(): _choose(Shape.merged(parts), false)


func _choose(drawing: Dictionary, picked := true) -> void:
	state.merge({"ids": drawing.ids.duplicate(), "n": drawing.n, "p": drawing.p, "on": drawing.on}, true)
	if picked: state["picked"] = true


func _under(screen: Vector2) -> Dictionary:
	"""The drawing under the pointer: an edge of it, its fill, or a closed area its lines make."""
	var found: Dictionary = ctx.pick.drawing_hit(screen, ctx.pick.hit(screen))
	if found.is_empty(): return {}
	for d in _drawings():
		if d.ids.has(found.body): return d
	return {}


func _is_line(drawing: Dictionary) -> bool:
	return drawing.strokes.size() == 1 and drawing.strokes[0].pts.size() == 2


func _nearest(q: Vector3) -> Dictionary:
	var best := {}
	var gap := INF
	for d in _drawings():
		var away: float = Shape.distance_to(d, q) + absf((q - d.p).dot(d.n))
		if away < gap: gap = away; best = d
	return best


func _guess(a: Vector3, b: Vector3) -> Dictionary:
	"""The drawing a centre line is for: the one it starts in or on, else the first it crosses, else the nearest in its
	plane. The last guess stays while it's as good, so it doesn't flicker as the line moves."""
	var near := _drawings().filter(func(d): return Shape.in_plane(d, state.n, state.p) and not _is_line(d))
	if near.is_empty(): return {}
	var last: Array = state.get("ids", [])
	var start := {}
	for d in near:
		var on_it: bool = Shape.distance_to(d, a) <= 0.01
		if not on_it: on_it = Shape.split(d, {"point": a, "dir": d.n.cross(Vector3(0.6, 0.48, 0.64)).normalized()}).any(func(area): return Shape.holds(area, a))
		if on_it and (start.is_empty() or Shape.box_of(d).get_longest_axis_size() < Shape.box_of(start).get_longest_axis_size()): start = d
	if not start.is_empty(): return start
	var best := {}
	var gap := INF
	for d in near:
		var met: float = Shape.first_crossing(d, a, b)
		if met < INF and d.ids.any(func(id): return last.has(id)): return d
		if met < gap: gap = met; best = d
	if not best.is_empty(): return best
	for d in near:
		var away: float = Shape.distance_to(d, a)
		if d.ids.any(func(id): return last.has(id)): away *= KEEP_GUESS
		if away < gap: gap = away; best = d
	return best


# ---------------- pointing ----------------
func _on_plane(screen: Vector2) -> Dictionary:
	"""The pointer on the drawing's plane, snapped as Line snaps, and to the drawing's middle."""
	var ray: Dictionary = ctx.pick.ray(screen)
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-6: return {"hit": false}
	var q: Vector3 = ray.origin + ray.direction * ((state.p - ray.origin).dot(state.n) / den)
	var p: Dictionary = ctx.pick.snap({"hit": true, "point": q, "normal": state.n, "body": state.on, "rect": ""}, screen)
	p.point -= state.n * (p.point - state.p).dot(state.n)
	if state.has("ids") and not ctx.pick.snapping_off() and not p.get("snap", "") in ["endpoint", "midpoint"]:
		var drawing := _drawing()
		if not drawing.is_empty():
			var mid := Shape.middle(drawing)
			var at: Dictionary = ctx.pick.project(mid)
			if not at.behind and at.screen.distance_to(screen) < ctx.pick.snap_radius():
				p.point = mid
				p["snap"] = "centre"
	return p


func _start_point(screen: Vector2) -> Dictionary:
	"""Where the centre line would start; with no drawing picked, in the plane of the one it starts on or nearest to."""
	if not state.has("ids"):
		var free := ctx.pick.snap(ctx.pick.hit(screen), screen)
		if not free.get("hit", false): return free
		var d := _nearest(free.point)
		if d.is_empty(): return {"hit": false}
		state.merge({"n": d.n, "p": d.p, "on": d.on}, true)
	return _on_plane(screen)


func _whole_line(screen: Vector2) -> Dictionary:
	"""A straight edge, line, guide or round board's axis under the pointer, to use whole: {a, b, drawing}; {} when none
	lies in the drawing's plane (any drawing's, with none picked)."""
	if ctx.pick.snapping_off(): return {}
	var at := PackedVector3Array()
	var gap := PICK_PX
	for d in _drawings():
		for s in d.strokes:
			if s.pts.size() > 12: continue       # an arc or a circle; a polygon has at most a few sides worth using
			for i in range(1, s.pts.size()):
				var a: Dictionary = ctx.pick.project(s.pts[i - 1])
				var b: Dictionary = ctx.pick.project(s.pts[i])
				if a.behind or b.behind: continue
				# At a corner either edge could win. Let the point start a line instead.
				if minf(screen.distance_to(a.screen), screen.distance_to(b.screen)) < PICK_PX: return {}
				var away: float = Geometry2D.get_closest_point_to_segment(screen, a.screen, b.screen).distance_to(screen)
				if away < gap: gap = away; at = PackedVector3Array([s.pts[i - 1], s.pts[i]])
	if at.is_empty():
		var hit := ctx.pick.snap(ctx.pick.hit(screen), screen)
		if hit.get("snap", "") in POINT_SNAPS: return {}
		var board: String = ctx.pick.hit_board(screen).get("body", "")
		if board != "" and ctx.selection.in_context(board):
			var edge: Dictionary = ctx.pick.board_edge(screen, board)
			if not edge.is_empty(): at = _straight(ctx.model.edge_segments(edge))
			if at.is_empty(): at = _round_axis(screen, board)
		if at.is_empty() and hit.has("edge_direction") and hit.get("body", "") == "":
			at = PackedVector3Array([hit.point, hit.point + hit.edge_direction * 100.0])      # a guide, or a model axis
	if at.is_empty(): return {}
	var planes := [_drawing()] if state.has("ids") else _drawings().filter(func(d): return not _is_line(d))
	var best := {}
	var nearest := INF
	var ray := ctx.pick.ray(screen)
	for d in planes:
		if d.is_empty() or not Shape.coplanar(at, d.n, d.p): continue
		var q = Plane(d.n, d.p).intersects_ray(ray.origin, ray.direction)
		if q == null: continue
		var distance := Shape.distance_to(d, q)
		if distance < nearest:
			best = {"a": at[0], "b": at[1], "drawing": d}
			nearest = distance
	return best


func _straight(segments: PackedVector3Array) -> PackedVector3Array:
	if segments.size() < 2: return PackedVector3Array()
	var dir := (segments[1] - segments[0]).normalized()
	var lo := segments[0]
	var hi := segments[0]
	for q in segments:
		if (q - segments[0]).slide(dir).length() > 0.01: return PackedVector3Array()
		if (q - lo).dot(dir) < 0.0: lo = q
		if (q - hi).dot(dir) > 0.0: hi = q
	return PackedVector3Array([lo, hi])


func _round_axis(screen: Vector2, board: String) -> PackedVector3Array:
	"""The axis of the round face under the pointer (a dowel, a turned leg, a hole), from the circles that bound it."""
	var hit := ctx.pick.hit_board(screen)
	var face := ctx.model.face_at(board, hit.normal, hit.point, hit.get("tri", -1))
	if face.is_empty(): return PackedVector3Array()
	var segments := ctx.model.face_edges(face)
	var chain := PackedVector3Array()
	for i in range(0, segments.size(), 2):
		if not chain.is_empty() and chain[-1].distance_to(segments[i]) > 0.001:
			var found := Shape.circle_axis(chain)
			if not found.is_empty(): return PackedVector3Array([found.point, found.point + found.dir * 100.0])
			chain.clear()
		if chain.is_empty(): chain.append(segments[i])
		chain.append(segments[i + 1])
	var last := Shape.circle_axis(chain)
	return PackedVector3Array() if last.is_empty() else PackedVector3Array([last.point, last.point + last.dir * 100.0])


func _plane_point(screen: Vector2) -> Vector3:
	var ray: Dictionary = ctx.pick.ray(screen)
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-6: return Vector3.INF
	return ray.origin + ray.direction * ((state.p - ray.origin).dot(state.n) / den)


func _area_at(screen: Vector2) -> Dictionary:
	var q := _plane_point(screen)
	if not q.is_finite(): return {}
	for side in [1, -1]:
		for area in _split.get("sides", {}).get(side, []):
			if Shape.holds(area, q): return area
	return {}


# ---------------- moving, clicking ----------------
func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	_resume()
	if state.is_empty(): _take_selected()
	if state.has("pending"):
		if not _press.get("moved", false): return
		state.erase("pending")          # pressed and dragged: it draws the line from there (I43)
		state["a"] = state.press_point
	_still_there()
	match _step():
		"start", "line": _hover_start(screen)
		"drawing": _follow_line(screen)
		"close": _follow_own(screen)
		_: _hover_ready(screen)


func _hover_start(screen: Vector2) -> void:
	var whole := _whole_line(screen)
	var d := {} if state.has("ids") else _under(screen)
	if not d.is_empty() and not _is_line(d): whole = {}
	else: d = {}
	_over = "drawing" if not d.is_empty() else ("whole" if not whole.is_empty() else "")
	if whole.is_empty(): ctx.view.clear_dashed()
	else: ctx.view.dashed(PackedVector3Array([whole.a, whole.b]) if whole.drawing.is_empty() else Shape.across(whole.drawing, _axis(whole.a, whole.b)), Palette.DRAWING_LINE)
	var lit := _drawing() if state.has("ids") else d
	ctx.view.see_through(PackedVector3Array() if lit.is_empty() else Shape.segments(lit), Palette.SELECTED_LINE)
	if _over == "":
		var had := state.duplicate()
		var p := _start_point(screen)
		if not had.has("ids"): state = had
		ctx.view.marker(p)
	else: ctx.view.hide_marker()


func click(screen: Vector2) -> void:
	_resume()
	if state.is_empty(): _take_selected()
	match _step():
		"start", "line": _press_start(screen)
		"drawing":
			_follow_line(screen)
			_finish_line()
		"close": _click_close(screen)
		_: _click_ready(screen)
	_refresh()


func _press_start(screen: Vector2) -> void:
	if _drawings().is_empty():
		ctx.ui.show_status("Draw an outline first, then revolve it")
		return
	forget_last()
	_hover_start(screen)
	var over := _over
	var whole := _whole_line(screen)
	var under := _under(screen)
	var p := _start_point(screen)
	if not p.get("hit", false): return
	press_started(screen)
	state["press_point"] = p.point
	if over == "": state["a"] = p.point; state["b"] = p.point
	else: state["pending"] = {"drawing": under} if over == "drawing" else whole


func release(screen: Vector2) -> void:
	var press := press_released()
	if press.is_empty(): return
	if state.has("pending") and not (press.drag and press.moved):
		var does: Dictionary = state.pending
		state = {"ids": state.ids, "picked": true} if state.has("ids") else {}
		if does.has("a"):
			_choose(does.drawing, state.get("picked", false))
			_set_axis(_axis(does.a, does.b))
		else: _choose(does.drawing)
		mouse_moved(screen)
	elif press.drag and (state.has("a") or state.has("pending") or state.has("own")):
		mouse_moved(screen)
		if state.has("own"): _finish_own()
		else: _finish_line()
	_refresh()


func _axis(a: Vector3, b: Vector3) -> Dictionary:
	return {"point": a, "dir": (b - a).normalized()}


func _pull_line(screen: Vector2, from: Vector3) -> Vector3:
	"""The other end of a line drawn from `from`, along a locked axis when there is one."""
	var along := lock_dir(state, state.n)
	if along != Vector3.ZERO:
		var dest = dir_dest(screen, from, along, "")
		state["snapped"] = false
		if dest == null: return from
		ctx.view.marker({"hit": true, "point": dest, "snap": axis_lock_label(state)})
		return dest
	var p := _on_plane(screen)
	if not p.get("hit", false): return from
	state["snapped"] = p.get("snap", "") in POINT_SNAPS or p.get("snap", "") == "on edge"
	ctx.view.marker(p)
	return p.point


func _follow_line(screen: Vector2) -> void:
	state["b"] = _pull_line(screen, state.a)
	if state.a.distance_to(state.b) < ACCIDENTAL_DRAG_MM:
		ctx.view.clear_dashed()
		return
	if not state.get("picked", false):
		var d := _guess(state.a, state.b)
		if not d.is_empty(): _choose(d, false)
	state.erase("side")     # a side inferred for the previous preview is not a choice
	_set_axis(_axis(state.a, state.b))


func _finish_line() -> void:
	if not state.has("a") or not state.has("b"): return
	if not pointer_distance_ok(state.a.distance_to(state.b), state.get("snapped", false)) or not state.has("axis"): return
	for k in ["a", "b", "pending", "press_point", "lock", "lock_mode"]: state.erase(k)
	ctx.view.hide_marker()
	_set_axis(state.axis)


# ---------------- the centre line is known ----------------
func _set_axis(axis: Dictionary) -> void:
	state["axis"] = axis
	_work_out()
	_show()


func _work_out() -> void:
	"""Split the drawing along the line and settle the side."""
	var drawing := _drawing()
	if drawing.is_empty():
		_drop()
		return
	_choose(drawing, state.get("picked", false))
	var sides := {1: [], -1: []}
	for area in Shape.split(drawing, state.axis, state.get("close", [])): sides[area.side].append(area)
	_split = {"sides": sides, "ends": PackedVector3Array(), "offer": [], "strokes": drawing.strokes}
	if sides[1].is_empty() and sides[-1].is_empty():
		state["side"] = 0
		_split.ends = Shape.open_ends(drawing, state.axis)
		_split.offer = Shape.closing_lines(drawing, state.axis)
	elif sides[1].is_empty() or sides[-1].is_empty(): state["side"] = 1 if sides[-1].is_empty() else -1
	if state.get("side", 0) != 0 and not state.has("a"): _find_boards()
	if not state.has("mode_set") and _step() == "ready":       # on a board's face it starts as Push/Pull would
		state["mode_set"] = true
		mode = "join" if drawing.on != "" and not PushTool.separate and _targets.has(drawing.on) else "new"
		if mode != "new": _target = drawing.on


func _still_there() -> bool:
	"""The drawing can go or change under the gesture (undo, a delete, FreeCAD's save): work it out again, or stop."""
	if not state.has("axis") or _drawing().get("strokes", []) == _split.strokes: return true
	_work_out()
	if state.is_empty():
		ctx.ui.show_status("The drawing to spin is gone")
		_refresh()
		return false
	_show()
	return true


func _areas() -> Array:
	"""The areas to spin: the chosen side's, less those clicked out."""
	var out: Array = state.get("left_out", [])
	return _split.get("sides", {}).get(state.get("side", 0), []).filter(
		func(area): return not out.any(func(q): return Shape.holds(area, q)))


func _find_boards() -> void:
	"""Which boards the solid reaches into, for Join and Cut."""
	var areas := _areas()
	_targets = []
	if areas.is_empty(): return
	var points := Shape.samples(areas, state.axis, angle)
	var reach := Shape.box(points)
	for group in Shape.bodies(areas): reach = reach.merge(Shape.box(Shape.solid(group, state.n, state.axis, angle, LIVE_STEPS).tris))
	var hits := []
	for id in ctx.model.body_ids():
		if ctx.selection.is_hidden(id) or not ctx.selection.in_context(id): continue
		var tris := ctx.model.triangles(id)
		if tris.is_empty(): continue
		var size := Shape.box(tris)
		if not size.grow(0.01).intersects(reach): continue
		var inside := 0
		for q in points:
			if size.has_point(q) and _in_solid(q, tris): inside += 1
			if inside >= 4: break
		hits.append([id, inside])
	var deep := hits.filter(func(h): return h[1] > 0)
	if deep.is_empty(): deep = hits            # it may still touch one, or reach in by less than the samples show
	_targets = deep.map(func(h): return h[0])
	if not _targets.has(_target): _target = state.on if _targets.has(state.on) else ("" if _targets.is_empty() else _targets[0])
	if _targets.is_empty(): mode = "new"


static func _in_solid(q: Vector3, tris: PackedVector3Array) -> bool:
	var dir := Vector3(0.5773, 0.2113, 0.7887)
	var crossed := 0
	for i in range(0, tris.size(), 3):
		if Geometry3D.ray_intersects_triangle(q, dir, tris[i], tris[i + 1], tris[i + 2]) != null: crossed += 1
	return crossed % 2 == 1


func _hover_ready(screen: Vector2) -> void:
	var area := _area_at(screen)
	var before := [_over, _hover_side, _target]
	_over = ""
	_hover_side = area.get("side", 0)
	if _step() == "ready":
		if not area.is_empty() and area.side == state.side:
			if _split.sides[state.side].size() > 1: _over = "in" if _areas().has(area) else "out"
		elif not area.is_empty(): _over = "side"
		elif _other(screen).size() > 0: _over = "drawing"
		var board: String = ctx.pick.hit_board(screen).get("body", "")
		if _targets.has(board): _target = board
	if before != [_over, _hover_side, _target]: _show()


func _other(screen: Vector2) -> Dictionary:
	"""Another drawing under the pointer."""
	var d := _under(screen)
	return {} if d.is_empty() or d.ids.any(func(id): return state.ids.has(id)) else d


func _switch(d: Dictionary) -> void:
	"""Spin another drawing round the same line, if the line lies in its plane."""
	var line := PackedVector3Array([state.axis.point, state.axis.point + state.axis.dir * 100.0])
	if not Shape.coplanar(line, d.n, d.p):
		ctx.ui.show_status("The centre line isn't in that drawing's plane. Esc, then pick that drawing and draw its own line")
		return
	var axis: Dictionary = state.axis
	state = {}
	_choose(d)
	_set_axis(axis)


func _click_ready(screen: Vector2) -> void:
	_hover_ready(screen)
	var area := _area_at(screen)
	var other := _other(screen) if area.is_empty() else {}
	if not other.is_empty(): _switch(other)
	elif not area.is_empty() and area.side != state.get("side", 0):
		state["side"] = area.side
		state.erase("left_out")
		_work_out()
		_hover_ready(screen)
		_show()
	elif not area.is_empty() and _split.sides[area.side].size() > 1:
		var out: Array = state.get("left_out", [])
		var back := out.filter(func(q): return not Shape.holds(area, q))
		if back.size() == out.size(): back.append(area.inside)
		if back.size() == _split.sides[area.side].size():
			ctx.ui.show_status("At least one area has to spin")
			return
		state["left_out"] = back
		_work_out()
		_hover_ready(screen)
		_show()
	elif _step() == "ready": commit()


func enter_pressed() -> void:
	match _step():
		"close":
			if state.has("own"): return
			if _split.offer.is_empty():
				ctx.ui.show_status(ENCLOSE)
				return
			state["close"] = _split.offer
			_set_axis(state.axis)
			_refresh()
		"side": ctx.ui.show_status("Click the side to spin")
		"ready": commit()


# ---------------- closing it yourself ----------------
func _click_close(screen: Vector2) -> void:
	"""Another drawing: spin that one. Anywhere else draws a line to close this one."""
	var p := _on_plane(screen)
	if not state.has("own"):
		var other := {} if p.get("snap", "") in ["endpoint", "midpoint"] else _other(screen)
		if not other.is_empty() and not _is_line(other):
			_switch(other)
			return
		if not p.get("hit", false): return
		state["own"] = {"a": p.point, "b": p.point, "snap": p.get("snap", "") in POINT_SNAPS or p.get("snap", "") == "on edge"}
		press_started(screen)
		return
	_follow_own(screen)
	_finish_own()


func _follow_own(screen: Vector2) -> void:
	if not state.has("own"):
		ctx.view.marker(_on_plane(screen))
		return
	state.own.b = _pull_line(screen, state.own.a)
	_show()


func _finish_own() -> void:
	var own: Dictionary = state.own
	if not pointer_distance_ok(own.a.distance_to(own.b), state.get("snapped", false)) or own.a.distance_to(own.b) < GEOMETRY_TOLERANCE_MM: return
	var op := {"type": "line", "plane": Geo.plane_ref(own.a, state.n, state.on, Vector3.ZERO, false), "end": [own.b.x, own.b.y, own.b.z],
		"snap_start": own.snap, "snap_end": state.get("snapped", false)}
	var made := ctx.document.append(op, Profiles.line_prediction(op))
	state.erase("own")
	if made.is_empty(): return
	state.ids.append(made.id)
	_work_out()
	_show()


func _resume() -> void:
	"""Back from drawing the closing lines with another tool: carry on, if the drawing is still there."""
	if _parked.is_empty() or not state.is_empty(): return
	var was := _parked
	_parked = {}
	state = was.state
	state.erase("own")
	angle = was.angle
	var drawing := _drawing()
	if drawing.is_empty() or not was.strokes.all(func(s): return drawing.strokes.has(s)):
		_drop()
		return
	_work_out()
	_show()
	ctx.ui.refresh_hint()


# ---------------- what you see ----------------
func _show() -> void:
	if not state.has("axis"): return
	var drawing := _drawing()
	if drawing.is_empty(): return
	var axis: Dictionary = state.axis
	var line := Shape.across(drawing, axis, maxf(5.0, Shape.box_of(drawing).get_longest_axis_size() * 0.15))
	ctx.view.dashed(line, Palette.DRAWING_LINE)
	var side: int = state.get("side", 0)
	if side == 0: side = _hover_side
	var areas: Array = _areas() if state.get("side", 0) != 0 else _split.sides.get(side, [])
	var closed := PackedVector3Array()
	for c in state.get("close", []): closed.append_array(_dashes(c[0], c[1]))
	if areas.is_empty():
		ctx.view.clear_face_highlight()
		if _step() == "side" or not (_split.sides[1] + _split.sides[-1]).is_empty():
			ctx.view.clear_preview()
			ctx.view.see_through(Shape.segments(drawing), Palette.SELECTED_LINE)
			return
		for c in _split.offer: closed.append_array(_dashes(c[0], c[1]))
		if state.has("own"): closed.append_array([state.own.a, state.own.b])
		for q in _split.ends: closed.append_array(_mark(q))
		ctx.view.preview(PackedVector3Array(), "profile", PackedVector3Array())
		ctx.view.see_through(closed, Palette.TILT_HINGE)
		return
	var tint := PackedVector3Array()
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	for area in areas: tint.append_array(area.tris)
	for group in Shape.bodies(areas):
		var made := Shape.solid(group, state.n, axis, angle, LIVE_STEPS if state.has("a") else Shape.STEPS)
		tris.append_array(made.tris)
		edges.append_array(made.edges)
	var cut: bool = mode == "cut" and state.get("side", 0) != 0
	ctx.view.face_highlight(tint)
	ctx.view.preview(tris, "cut" if cut else "draft", edges, Palette.CUT_OUTLINE if cut else Palette.DRAFT_EDGE)
	# the centre line runs inside the solid: dotted through whatever is in front
	var ends := [ctx.pick.project(line[0]), ctx.pick.project(line[1])]
	var long := 600.0 if ends[0].behind or ends[1].behind else float(ends[0].screen.distance_to(ends[1].screen))
	closed.append_array(_dashes(line[0], line[1], clampi(int(long / DASH_PX), 5, 199) | 1))
	if cut: closed.append_array(edges)
	ctx.view.see_through(closed, Palette.CUT_OUTLINE if cut else Palette.DRAFT_EDGE)


static func _dashes(a: Vector3, b: Vector3, count := 9) -> PackedVector3Array:
	var out := PackedVector3Array()
	for i in range(0, count, 2): out.append_array([a.lerp(b, float(i) / count), a.lerp(b, float(i + 1) / count)])
	return out


func _mark(q: Vector3) -> PackedVector3Array:
	"""A small ring round an open end, the same size on screen at any zoom."""
	var at: Dictionary = ctx.pick.project(q)
	if at.behind: return PackedVector3Array()
	var ray: Dictionary = ctx.pick.ray(at.screen + Vector2(7, 0))
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-6: return PackedVector3Array()
	var r: float = q.distance_to(ray.origin + ray.direction * ((q - ray.origin).dot(state.n) / den))
	return ctx.model.circle_geometry(q, state.n, r).lines


# ---------------- making it ----------------
func typed(txt: String) -> void:
	if not busy():
		amend_last(txt)
		return
	var degrees := _degrees(txt)
	if degrees == 0.0:
		ctx.ui.show_rejection("Type 0.01 to 360 degrees, minus to turn the other way")
		return
	angle = degrees
	if _step() == "ready":
		# Keep the chosen cut or join. FreeCAD will refuse a shorter turn that misses.
		commit()
		return
	if state.has("axis"): _show()
	_refresh()


static func _degrees(txt: String) -> float:
	"""A typed angle, or 0 when it isn't one that can be spun."""
	var degrees = Units.parse_angle(txt)
	if degrees == null or absf(degrees) < 0.01 or absf(degrees) > 360.0: return 0.0
	return degrees


func commit() -> void:
	if not _still_there(): return
	var areas := _areas()
	if areas.is_empty(): return
	var groups := Shape.bodies(areas)
	var into := _target if mode != "new" else ""
	if into != "" and ctx.selection.edit_blocked(into): return
	var before := {"areas": areas, "groups": groups, "n": state.n, "axis": state.axis, "mode": mode, "into": into}
	var profile := {"drawing": state.ids.duplicate(), "normal": Geo.arr3(state.n), "areas": areas.map(func(a): return Geo.arr3(a.inside))}
	var close: Array = state.get("close", [])
	if not close.is_empty(): profile["close"] = close.map(func(c): return [Geo.arr3(c[0]), Geo.arr3(c[1])])
	var op := {"type": "revolve", "kind": "profile", "profile": profile}
	if into == "":
		var made := groups.map(func(_group): return ctx.document.next_id("b"))
		op["body"] = made[0]
		in_entered_group(op)
		if made.size() > 1: op["new_ids"] = made.slice(1)
	else:
		op["into"] = into
		if mode == "cut": op["cut"] = true
		if ctx.selection.outside_push_scope(into): op["outside"] = true
	_turn(op, before, angle)
	ctx.ui.clear_rejection()
	var added := ctx.document.append(op, _prediction(op, before))
	_drop()
	ctx.selection.set_ids([])
	if not added.is_empty(): remember_last(added.id, before)
	_refresh()


func _turn(op: Dictionary, made: Dictionary, degrees: float) -> void:
	"""The op's axis and angle: FreeCAD's angle is positive, so the other way is the axis pointing the other way."""
	var d: Vector3 = made.axis.dir * signf(degrees)
	op["axis"] = {"point": [made.axis.point.x, made.axis.point.y, made.axis.point.z], "direction": [d.x, d.y, d.z]}
	op["angle"] = absf(degrees)


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	var degrees := _degrees(txt)
	if degrees == 0.0 or not last_action.get("before", {}).has("areas"): return {}
	_turn(op, last_action.before, degrees)
	return _prediction(op, last_action.before)


func _prediction(op: Dictionary, made: Dictionary) -> Dictionary:
	"""The spun solids as they'll be: new boards, or what a board gains or loses."""
	var d := Vector3(op.axis.direction[0], op.axis.direction[1], op.axis.direction[2])
	var turned := float(op.angle) * (1.0 if d.dot(made.axis.dir) > 0.0 else -1.0)
	var into: String = made.into
	var ids: Array = [op.get("body", "")] + op.get("new_ids", [])
	var cut: bool = op.get("cut", false)
	var pieces := []
	var all := PackedVector3Array()
	for i in made.groups.size():
		var shape := Shape.solid(made.groups[i], made.n, made.axis, turned)
		var piece := {"body_id": ids[i] if into == "" else "", "tris": shape.tris, "edges": shape.edges, "replace": false,
			"style": "cut" if cut else "draft", "line_color": Palette.CUT_OUTLINE if cut else Palette.DRAFT_EDGE}
		if into == "": piece["volume_mm3"] = Shape.volume(made.groups[i], made.axis, turned)
		all.append_array(shape.tris)
		pieces.append(piece)
		if into != "" and not op.get("outside", false):
			for copy in ctx.view.linked_push_geometry(into, shape.tris):
				pieces.append(piece.merged({"tris": copy, "edges": PackedVector3Array()}, true))
	var wave := {"origin": made.areas[0].inside, "tris": all if into == "" else ctx.model.triangles(into), "is_new": into == "",
		"bodies": ids if into == "" else [into], "attach": "drafts" if into == "" else "confirmed", "oriented": into == ""}
	return {"pieces": pieces, "wave": wave}
