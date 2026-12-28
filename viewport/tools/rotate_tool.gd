extends "res://tools/tool.gd"
## Rotate (Q), SketchUp's protractor (T297, H370): click the centre, click the start of the angle, move to turn,
## click or type the angle (`40`, `40deg`, `-15`: a bare number is degrees).
## The protractor lies on the face under the cursor, else the ground; Tab cycles its axis red / green / blue before
## the first click; a lock lasts for one turn (H876). Angles snap to 15 degrees; holding Shift frees them. Option makes
## one linked copy. Esc cancels. A typed angle goes the way the preview is going, a minus the other way (H876).
## Inside a row, Q again switches what turns: the picked copy alone (it leaves the row, I32), every copy in its own
## place, and back. What turns outside a row: the selection, else the unit under the centre click (a board, its row, its assembly), as Move.
## A number typed right after a turn changes its angle (`amend_last`), as Move's distance does.
##
## Uses the tool context and pure geometry helpers. Entry point: commit_turn. The op is `rotate` (worker/rotate.py).

const TOOL := {"id": "rotate", "label": "Rotate", "key": KEY_Q, "order": 52, "show_links": true}   # tool_registry.gd

const Computer := preload("res://computer.gd")
const Profiles := preload("res://profiles.gd")

const SNAP_DEG := 15.0                # the angle's snap step; Shift frees it (William, 2026-12-07)
const PROTRACTOR_PX := 70.0           # the protractor's radius on screen
const AXIS_SNAP_PX := 12.0            # the start of the angle snaps to a red/green/blue axis this close on screen
const AXIS_NAMES := ["red", "green", "blue"]

enum Stage { CENTRE, START, TURN }
const BOARD_ANGLE_PATHS := ["Placement.Yaw", "Placement.Pitch", "Placement.Roll"]

var stage := Stage.CENTRE
var axis_lock := -1                   # Tab: -1 = the face under the cursor, 0/1/2 = red/green/blue
var copy := false
var each := false                     # inside a row, Q: every copy turns in its own place; off = the picked one alone
var state := {}


func reset() -> void:
	stage = Stage.CENTRE
	state = {}
	copy = false
	each = false
	axis_lock = -1
	forget_last()                     # a typed angle amends only the turn just made, in this tool
	ctx.view.clear_see_through()
	ctx.view.clear_guides()
	ctx.view.clear_preview()


func face_icon() -> String:
	return "rotate_copy" if copy else ""


func mode_badge() -> String:
	return "+" if copy else ""


func hint() -> String:
	var axis: String = "face" if axis_lock < 0 else AXIS_NAMES[axis_lock]
	var row := "%s = turn %s, " % [LeftHand.key_of(TOOL), "only this one" if each else "every copy"] if _in_row() and not copy else ""
	return Computer.words("Rotate: click the centre, click the start, then click or type an angle. %sTab/arrows = axis (%s), {alt} = copy, Shift = no 15° snap") % [row, axis]


func toolbar_hint() -> String:
	var row := "%s = %s    " % [LeftHand.key_of(TOOL), "[every copy]" if each else "every copy"] if _in_row() and not copy else ""
	return row + Computer.words("{alt} = %s    Tab/arrows = axis (%s)") % ["[Copy]" if copy else "copy", "face" if axis_lock < 0 else AXIS_NAMES[axis_lock]]


func _in_row() -> bool:
	"""Whether the next turn is of a copy inside an entered row, so Q chooses between it and every copy."""
	var inside: String = ctx.selection.context()
	if stage != Stage.CENTRE: return _detaching() and not ctx.selection.copies_in_row(state.unit.boards).is_empty()
	return inside.begins_with("row:") or inside.begins_with("component:") \
		and not ctx.selection.copies_in_row([inside.substr(10)]).is_empty()


func _detaching() -> bool:
	return ctx.selection.context().begins_with("row:") or ctx.selection.context().begins_with("component:")


func _turning() -> Array:
	"""[{id, from}] of the boards the turn moves: the picked ones, or with `each` every copy of them, where `from`
	carries the picked copy (and the protractor) onto that one."""
	if each and not copy and _in_row(): return ctx.selection.copies_in_row(state.unit.boards)
	return state.unit.shown.map(func(b): return {"id": b, "from": Transform3D.IDENTITY})


func busy() -> bool:
	return stage != Stage.CENTRE or retypable()


func in_gesture() -> bool:
	return stage != Stage.CENTRE


func can_count() -> bool:
	"""Typing x now starts a copy count: just after a turned copy, until something else is done. Not mid-turn: there the key
	that prints x can be Each board's in the left-hand keys (Dvorak)."""
	return stage == Stage.CENTRE and retypable() and last_action.get("before", {}).get("copy", false)


func keys_now() -> Dictionary:
	return {"tab": "Next axis" if stage == Stage.CENTRE else "", "option": "Copy", "option_on": copy, "again": _in_row() and not copy, "again_on": each,
		"locked": ["axis", axis_lock] if axis_lock >= 0 else ["free", -1]}


func mode_now() -> Dictionary:
	return {"mode": "copy" if copy else "rotate"}


func lock_now() -> String:
	return AXIS_LOCK_AXES[axis_lock] + " axis (locked)" if axis_lock >= 0 else "free"


func takes() -> Array:
	return [{"kind": "degrees"}]      # an angle or a copy count, handed over as typed


func accepts(ch: String) -> bool:
	return super.accepts(ch) or ch == "°" or (ch.to_lower() == "x" and can_count())


func vcb_label() -> String:
	if copy and stage == Stage.TURN and state.get("count", 1) > 1:
		return ("Divide /%d" if state.get("divide", false) else "Copy ×%d") % state["count"]
	return "Copy angle" if copy else "Angle"


func vcb_value() -> String:
	if stage != Stage.TURN: return ""
	return "%s°" % str(snappedf(state.get("angle", 0.0), 0.1))


func tip() -> String:
	if stage == Stage.CENTRE:
		if retypable() and last_action.get("before", {}).get("copy", false):
			return "type 5x or /5 for more copies"
		return "+ copy" if copy else "every copy" if each and _in_row() else ""
	if stage == Stage.START: return "start of the angle" + ("\n" + state.kind if state.get("kind", "") not in ["", "centre"] else "")
	var prefix := ""
	if copy:
		var cnt: int = state.get("count", 1)
		if cnt > 1:
			prefix = ("Divide /%d  " if state.get("divide", false) else "Copy ×%d  ") % cnt
		else:
			prefix = "Copy  "
	elif each and _in_row(): prefix = "every copy  "
	return "%s%s°%s" % [prefix, str(snappedf(state.get("angle", 0.0), 0.1)),
		"" if state.get("free", false) else "  (15° steps; Shift frees)"]


static func parse_angle(txt: String) -> Variant:
	return Units.parse_angle(txt)


func key(e: InputEventKey) -> bool:
	if not e.pressed: return false
	if e.keycode == KEY_Q and not e.ctrl_pressed and not e.meta_pressed and not e.alt_pressed and not copy and _in_row():
		each = not each
		forget_last()                     # a typed angle amends a turn of the same kind only
		if stage == Stage.TURN: _preview(state.get("angle", 0.0))
		ctx.ui.refresh_hint()
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if stage == Stage.CENTRE:
		var arrow_axis: int = {KEY_RIGHT: 0, KEY_LEFT: 1, KEY_UP: 2}.get(e.keycode, -1)
		if arrow_axis >= 0:
			axis_lock = -1 if axis_lock == arrow_axis else arrow_axis
			_hover(ctx.pick.cursor())
			ctx.ui.refresh_hint()
			return true
		if e.keycode == KEY_TAB:
			axis_lock = axis_lock + 1 if axis_lock < 2 else -1
			_hover(ctx.pick.cursor())
			ctx.ui.refresh_hint()
			return true
	if e.keycode == KEY_ALT:
		ctrl_tapped()                     # SketchUp: tap Ctrl (Option on a Mac) to toggle copy
		return true
	return false


func ctrl_tapped() -> void:
	if _turning_drawings():
		ctx.ui.show_status("Drawings can be turned. Copy requires boards.")
		return
	copy = not copy
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func mouse_moved(screen: Vector2) -> void:
	match stage:
		Stage.CENTRE: _hover(screen)
		Stage.START: _aim(screen)
		Stage.TURN: _turn(screen)


func click(screen: Vector2) -> void:
	match stage:
		Stage.CENTRE: _begin(screen)
		Stage.START:
			var aim := _direction_at(screen)
			if aim.is_empty(): return
			state["start"] = aim.dir
			state["angle"] = 0.0
			stage = Stage.TURN
			_turn(screen)
		Stage.TURN:
			_turn(screen)
			if absf(state.get("angle", 0.0)) > 1e-9:
				state["way"] = _way()
				commit_turn(state["angle"], state.get("count", 1), state.get("divide", false))


func typed(txt: String) -> void:
	if stage == Stage.CENTRE:
		amend_last(txt)
		return
	var parsed := Units.parse_array_count(txt)
	if not parsed.is_empty():
		if _turning_drawings():
			ctx.ui.show_status("Drawings can be turned. Copy requires boards.")
			return
		copy = true
		state["count"] = parsed["count"]
		state["divide"] = parsed["divide"]
		if stage == Stage.TURN:
			_preview(state.get("angle", 0.0))
		ctx.ui.refresh_measurements()
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return
	var degrees = parse_angle(txt)
	if degrees == null:
		ctx.ui.show_status("Type an angle in degrees (40, 40deg, -15) or a copy count (5x, /5)")
		return
	if absf(degrees) > 1e-9:
		state["way"] = _way()
		commit_turn(degrees * state.way, state.get("count", 1), state.get("divide", false))


func _way() -> float:
	"""The way the preview is going, which a typed angle follows: -1 clockwise about the axis, else 1."""
	return -1.0 if state.get("angle", 0.0) < 0.0 else 1.0


# ---------------------------------------------------------------- the protractor

func _axis_at(p: Dictionary) -> Vector3:
	if axis_lock >= 0: return Geo.axis_vector(axis_lock)
	var n: Vector3 = p.get("normal", Vector3(0, 0, 1))
	return Geo.clean_normal(n) if n.length() > 0.5 else Vector3(0, 0, 1)


func _hover(screen: Vector2) -> void:
	var p := _centre_at(screen)
	if not p.get("hit", false):
		ctx.view.clear_see_through()
		ctx.view.hide_marker()
		return
	ctx.view.marker(p)
	_draw_protractor(p["point"], _axis_at(p), Vector3.ZERO, Vector3.ZERO)


func _board_edges(id: String, tris: PackedVector3Array) -> PackedVector3Array:
	"""The board's existing feature edges, falling back to triangle edges only when a board has none."""
	var segs := ctx.model.edges(id)
	return segs if not segs.is_empty() or tris.is_empty() else Geo.feature_edges(tris)


func _source_edges() -> PackedVector3Array:
	var edges := PackedVector3Array()
	for id in state.get("unit", {}).get("shown", []):
		edges.append_array(_board_edges(id, ctx.model.triangles(id)))
	state["edges"] = edges
	return edges


func _centre_at(screen: Vector2) -> Dictionary:
	"""Where the protractor would go: a corner or a middle as any tool catches it, else the middle of a round end, from
	whichever side the board is seen (H876), else what `snap_point` found."""
	var p := ctx.pick.snap_point(screen)
	if p.get("snap", "") in ["endpoint", "midpoint", "centre"]: return p
	var end := ctx.pick.round_end(screen)
	return p if end.is_empty() else end


func _begin(screen: Vector2) -> void:
	var p := _centre_at(screen)
	if not p.get("hit", false): return
	var unit := _unit_for(p.get("body", ""))
	if unit.is_empty():
		ctx.ui.show_status("Select what to turn first, or click the centre on a board.")
		return
	ctx.ui.clear_rejection()
	forget_last()
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	var segments := PackedVector3Array()
	for id in unit.drawings:
		var drawing := ctx.model.drawing(id)
		tris.append_array(drawing.get("tris", PackedVector3Array()))
		segments.append_array(drawing.get("segments", PackedVector3Array()))
	for id in unit.shown:
		var bt := ctx.model.triangles(id)
		tris.append_array(bt)
		edges.append_array(_board_edges(id, bt))
	if not unit.drawings.is_empty(): copy = false
	state = {"centre": p["point"], "axis": Geo.clean_normal(_axis_at(p)), "unit": unit, "tris": tris, "edges": edges, "segments": segments, "angle": 0.0}
	stage = Stage.START
	_aim(screen)


func _unit_for(body: String) -> Dictionary:
	"""What turns: the selection, else the unit (board, row, assembly) under the centre click, as Move picks up.
	targets go in the op; shown are the boards whose triangles the draft turns; drawings are drawing ids."""
	var ids := ctx.selection.ids()
	var whole_row := false
	if ids.is_empty():
		if body == "" or not ctx.model.has_body(body): return {}
		var u := ctx.selection.unit_of(body, not _detaching())     # inside a row its first copy is one copy like any other
		var kind: String = u.get("kind", "board")
		ids = [body] if kind in ["board", "row"] else u.get("bodies", [body])
		whole_row = kind == "row"
		if whole_row:
			return {"targets": [body], "shown": u.get("bodies", [body]), "drawings": [], "boards": [body]}
	var drawings := ids.filter(func(id): return not ctx.model.drawing(id).is_empty())
	var boards := ids.filter(func(id): return ctx.model.has_body(id))
	return {"targets": ids.duplicate(), "shown": boards, "drawings": drawings, "boards": boards}


func _turning_drawings() -> bool:
	return stage != Stage.CENTRE and not state.get("unit", {}).get("drawings", []).is_empty()


func _plane_basis() -> Array:
	var n: Vector3 = state.get("axis", Vector3(0, 0, 1))
	return Geo.plane_basis(n)


func _direction_at(screen: Vector2) -> Dictionary:
	"""The direction from the centre to the cursor on the protractor's plane: a snapped point (a corner, a midpoint)
	when there is one, a red/green/blue axis in that plane when the cursor lies along it on screen."""
	var c: Vector3 = state["centre"]
	var n: Vector3 = state["axis"]
	var kind := ""
	var target = null
	var pt := ctx.pick.point(screen, "")
	if not pt.is_empty():
		target = pt["point"] - n * (pt["point"] - c).dot(n)
		kind = pt.get("kind", "")
	else:
		target = ctx.pick.plane_dest(screen, c, n)
	if target == null: return {}
	var d: Vector3 = target - c
	if d.length() < 1e-6: return {}
	var axis := -1
	if kind == "":
		var cs := ctx.pick.project(c)
		for i in 3:
			var a := Geo.axis_vector(i)
			if absf(a.dot(n)) > 1e-6: continue          # this axis doesn't lie in the protractor's plane
			var tip_point := ctx.pick.project(c + a * d.length())
			if cs.behind or tip_point.behind: continue
			var line: Vector2 = tip_point.screen - cs.screen
			if line.length() < 1.0: continue
			var off := absf(line.normalized().cross(screen - cs.screen))
			if off <= AXIS_SNAP_PX:
				var sign := signf((screen - cs.screen).dot(line))
				d = a * d.length() * (1.0 if sign >= 0 else -1.0)
				axis = i
				kind = "on " + AXIS_NAMES[i] + " axis"
				break
	return {"dir": d.normalized(), "length": d.length(), "kind": kind, "axis": axis}


func _aim(screen: Vector2) -> void:
	var aim := _direction_at(screen)
	if aim.is_empty(): return
	state["kind"] = aim.kind
	ctx.view.guides(state["centre"], aim.axis, -1)
	ctx.view.marker({"hit": true, "point": state["centre"] + aim.dir * aim.length, "snap": aim.kind})
	_draw_protractor(state["centre"], state["axis"], aim.dir, Vector3.ZERO)
	ctx.ui.refresh_tip(screen)


func _turn(screen: Vector2) -> void:
	var aim := _direction_at(screen)
	if aim.is_empty(): return
	var n: Vector3 = state["axis"]
	var start: Vector3 = state["start"]
	var degrees := rad_to_deg(atan2(n.dot(start.cross(aim.dir)), start.dot(aim.dir)))
	var free := Input.is_key_pressed(KEY_SHIFT)
	if not free: degrees = snappedf(degrees, SNAP_DEG)
	state["angle"] = degrees
	state["free"] = free
	ctx.view.guides(state["centre"], aim.axis, -1)
	var arm := start.rotated(n, deg_to_rad(degrees))
	ctx.view.marker({"hit": true, "point": state["centre"] + arm * aim.length, "snap": aim.kind})
	_draw_protractor(state["centre"], n, start, arm)
	_preview(degrees)
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


func _radius(c: Vector3, n: Vector3) -> float:
	"""The protractor's radius in mm, so it stays about PROTRACTOR_PX across on screen."""
	var u: Vector3 = Geo.plane_basis(n)[0]
	var a := ctx.pick.project(c)
	var b := ctx.pick.project(c + u * 100.0)
	if a.behind or b.behind: return 100.0
	var px: float = a.screen.distance_to(b.screen)
	return 100.0 * PROTRACTOR_PX / px if px > 1e-3 else 100.0


func _draw_protractor(c: Vector3, n: Vector3, start: Vector3, arm: Vector3) -> void:
	"""The ring with a tick every 15 degrees (longer every 90), the start of the angle and the turning arm, in the
	axis's colour, drawn through whatever is in front."""
	var r := _radius(c, n)
	var b := Geo.plane_basis(n)
	var u: Vector3 = start if start != Vector3.ZERO else b[0]
	var v := n.cross(u).normalized()
	var lines := PackedVector3Array()
	var steps := 48
	for i in steps:
		var a0 := TAU * i / steps
		var a1 := TAU * (i + 1) / steps
		lines.append_array([c + (u * cos(a0) + v * sin(a0)) * r, c + (u * cos(a1) + v * sin(a1)) * r])
	for i in 24:
		var a := deg_to_rad(SNAP_DEG * i)
		var dir := u * cos(a) + v * sin(a)
		lines.append_array([c + dir * r * (0.8 if i % 6 == 0 else 0.9), c + dir * r])
	if start != Vector3.ZERO: lines.append_array([c, c + start * r * 1.2])
	if arm != Vector3.ZERO: lines.append_array([c, c + arm * r * 1.2])
	var colour := Palette.DRAWING_LINE
	for i in 3:
		if absf(absf(n.dot(Geo.axis_vector(i))) - 1.0) < 1e-6: colour = [Palette.AXIS_X, Palette.AXIS_Y, Palette.AXIS_Z][i]
	ctx.view.see_through(lines, colour)


func _turned_copy(points: PackedVector3Array, from: Transform3D, degrees: float) -> PackedVector3Array:
	"""A board turned about the protractor's place on its own copy."""
	return _turned(points, from * state["centre"], Basis((from.basis * state["axis"]).normalized(), deg_to_rad(degrees)))


static func _turned(points: PackedVector3Array, centre: Vector3, turn: Basis) -> PackedVector3Array:
	var out := PackedVector3Array()
	out.resize(points.size())
	for i in points.size(): out[i] = centre + turn * (points[i] - centre)
	return out


static func _turn_piece(tris: PackedVector3Array, body: String, replace: bool, edges := PackedVector3Array()) -> Dictionary:
	var piece := {"tris": tris, "style": "draft", "line_color": Palette.DRAFT_EDGE,
		"body_id": body, "replace": replace}
	if not edges.is_empty(): piece["edges"] = edges
	return piece


static func _turn_wave(centre: Vector3, tris: PackedVector3Array, is_copy: bool, bodies: Array) -> Dictionary:
	return {"origin": centre, "tris": tris, "is_new": is_copy, "bodies": bodies, "attach": "drafts"}


func property_prediction(change: Dictionary, placement: Dictionary) -> Dictionary:
	"""Turn the mesh from the inspected Placement to the requested FreeCAD yaw-pitch-roll pose."""
	var axis := BOARD_ANGLE_PATHS.find(change.get("property", ""))
	if axis < 0 or placement.is_empty(): return {}
	var source := ctx.model.triangles(change.body)
	if source.is_empty(): return {}
	var angles: Array = placement.angles.duplicate()
	angles[axis] = fmod(float(change.value), 360.0)
	var next := Quaternion(Vector3.BACK, deg_to_rad(angles[0])) \
		* Quaternion(Vector3.UP, deg_to_rad(angles[1])) \
		* Quaternion(Vector3.RIGHT, deg_to_rad(angles[2]))
	var q: Array = placement.quaternion
	var before := Quaternion(q[0], q[1], q[2], q[3])
	var centre := Vector3(placement.centre[0], placement.centre[1], placement.centre[2])
	var turn := Basis((next * before.inverse()).normalized())
	var tris := _turned(source, centre, turn)
	var edges := _turned(_board_edges(change.body, source), centre, turn)
	return {"pieces": [_turn_piece(tris, change.body, true, edges)],
		"wave": _turn_wave(centre, tris, false, [change.body])}


static func _rotate_angles(degrees: float, count: int, divide: bool, is_copy: bool) -> Array:
	if not is_copy or count <= 1:
		return [degrees]
	var out := []
	if divide and absf(absf(degrees) - 360.0) < 1e-6:
		for i in range(1, count):
			out.append(degrees * float(i) / count)
		return out
	for i in range(1, count + 1):
		out.append(degrees * float(i) / count if divide else degrees * i)
	return out


func _preview(degrees: float) -> void:
	"""The amber draft turns at once (G01); with Option the original stays put and the turned copy/copies are drawn."""
	var count: int = state.get("count", 1)
	var divide: bool = state.get("divide", false)
	var preview_key := [degrees, copy, each, count, divide]
	if state.get("preview_key") == preview_key: return
	state["preview_key"] = preview_key
	if each and not copy and _in_row():
		if not state.has("each_src"):
			var src := []
			for t in _turning():
				var bt := ctx.model.triangles(t.id)
				src.append({"tris": bt, "edges": _board_edges(t.id, bt), "from": t.from})
			state["each_src"] = src
		var every := PackedVector3Array()
		var every_edges := PackedVector3Array()
		for s in state["each_src"]:
			every.append_array(_turned_copy(s.tris, s.from, degrees))
			every_edges.append_array(_turned_copy(s.edges, s.from, degrees))
		ctx.view.preview(every, "draft", every_edges)
		return
	var src_edges: PackedVector3Array = state["edges"] if state.has("edges") else _source_edges()
	var angles := _rotate_angles(degrees, count, divide, copy)
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	for ang in angles:
		var turn := Basis(state["axis"], deg_to_rad(ang))
		tris.append_array(_turned(state["tris"], state["centre"], turn))
		edges.append_array(_turned(src_edges, state["centre"], turn))
		edges.append_array(_turned(state["segments"], state["centre"], turn))
	ctx.view.preview(tris, "draft", edges)


# ---------------------------------------------------------------- the op

func commit_turn(degrees: float, count := 1, divide := false, reuse_oid := "") -> void:
	var unit: Dictionary = state["unit"]
	var c: Vector3 = state["centre"]
	var n: Vector3 = state["axis"]
	var angles := _rotate_angles(degrees, count, divide, copy)
	var op := {"type": "rotate", "targets": unit.targets.duplicate(), "centre": Geo.arr3(c), "axis": [n.x, n.y, n.z],
		"angle": degrees}
	if _detaching():
		op["detach"] = true                       # inside an entered row a station turns alone (I32), as Move
		if not state.has("in_row"): state["in_row"] = _in_row()
		if not copy and state.in_row: op["each"] = each      # ... or every copy in its own place
	var made := []
	if copy:
		op["copy"] = true
		if count > 1 or divide:
			op["count"] = count
			op["divide"] = divide
		var reused: Dictionary = state.get("made", {})
		for b in unit.boards:
			for k in angles.size():
				var key := "%s#%d" % [b, k]
				made.append(reused[key] if reused.has(key) else ctx.document.next_id("b"))
		op["new_ids"] = made
		var groups := {}
		for aid in ctx.selection.whole_groups(unit.boards): groups[aid] = angles.map(func(_a): return ctx.document.next_id("a"))
		if not groups.is_empty(): op["groups"] = groups
	if reuse_oid != "": op["id"] = reuse_oid
	var pieces := []
	var all := PackedVector3Array()
	if not state.has("turning"): state["turning"] = _turning()       # kept for a typed angle after the turn
	var turning: Array = state.turning
	var sources: Array = unit.boards if copy else turning.map(func(t): return t.id)
	var bodies: Array = made if copy else sources
	var kept := {}
	var kept_edges := {}
	var was: Dictionary = last_action.before if reuse_oid != "" and last_action.get("id", "") == reuse_oid else {}
	for i in sources.size():
		var before: PackedVector3Array = was.tris.get(sources[i], PackedVector3Array()) if not was.is_empty() \
			else ctx.model.triangles(sources[i])
		var before_edges: PackedVector3Array = was.get("edges", {}).get(sources[i], PackedVector3Array()) if not was.is_empty() \
			else _board_edges(sources[i], before)
		kept[sources[i]] = before
		kept_edges[sources[i]] = before_edges
		for k in angles.size():
			var turn := Basis(n, deg_to_rad(angles[k]))
			var turned := _turned(before, c, turn) if copy \
				else _turned_copy(before, turning[i].from, angles[k])
			var turned_edges := _turned(before_edges, c, turn) if copy \
				else _turned_copy(before_edges, turning[i].from, angles[k])
			all.append_array(turned)
			var bid: String = bodies[i * angles.size() + k]
			pieces.append(_turn_piece(turned, bid, not copy, turned_edges))
	var made_for := {}
	if copy:
		for i in unit.boards.size():
			for k in angles.size():
				made_for["%s#%d" % [unit.boards[i], k]] = made[i * angles.size() + k]
	var prediction := {}
	if not pieces.is_empty():
		prediction = {"pieces": pieces, "wave": _turn_wave(c, all, copy, bodies)}
	if not unit.drawings.is_empty():
		prediction["drawing_transform"] = Profiles.turn_transform(op)
	ctx.ui.clear_rejection()
	op = ctx.document.append(op, prediction)
	if op.is_empty(): return
	# what the turn started from (source triangles, gesture state, copy IDs), for a typed angle after it
	remember_last(op["id"], {"tris": kept, "edges": kept_edges, "state": state.duplicate(true), "copy": copy, "each": each,
		"count": count, "divide": divide, "made": made_for})
	stage = Stage.CENTRE
	state = {}
	axis_lock = -1                    # the next turn is a new one: no lock, as Move's ends with its move (H876)
	ctx.ui.refresh_hint()
	ctx.view.clear_see_through()
	ctx.view.clear_guides()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func amend_last(txt: String) -> void:
	"""SketchUp's after-the-fact typing: a new angle or a polar copy count (5x / /5) for the turn just made."""
	if not retypable(): return
	var oid: String = last_action.id
	var op := ctx.document.op(oid)
	var was: Dictionary = last_action.before
	var degrees: float = float(op.get("angle", 0.0))
	var count: int = int(op.get("count", 1))
	var divide: bool = bool(op.get("divide", false))
	var parsed := Units.parse_array_count(txt)
	if not parsed.is_empty():
		if not was.copy: return
		count = parsed["count"]
		divide = parsed["divide"]
	else:
		var new_deg = parse_angle(txt)
		if new_deg == null or absf(new_deg) <= 1e-9:
			ctx.ui.show_status("Type an angle in degrees (40, 40deg, -15) or a copy count (5x, /5)")
			return
		degrees = new_deg * was.state.get("way", 1.0)          # as the first typing did: the preview's way, not the last number's
	if not ctx.document.begin_amend(oid): return
	state = was.state.duplicate(true)
	state["made"] = was.made
	copy = was.copy
	each = was.each
	commit_turn(degrees, count, divide, oid)
