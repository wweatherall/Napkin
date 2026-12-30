extends "res://tools/tool.gd"
## I90: measure from a point, or offset a line parallel to a picked edge along either square axis.

const TOOL := {"id": "guide", "label": "Guide", "key": KEY_T, "order": 45}
const ALONG_EDGE_DEG := 15.0    # drag within this angle of the picked edge -> guide point along it

var state := {}
var _hover := {}
## Tape links (William, 2026-12-17): after a click in a length cell in Properties, the tape's first measurement goes
## into that cell instead of placing a guide.
## Who the tape measures for (H888), one value that main sets whole and nobody edits:
##   {}                       nobody: a measurement places a guide
##   {who: "box", label}      a length cell in Properties
##   {who: "formula", label}  one that holds references (H628): a click on a plain face (no edge, corner or other snap)
##                            is a face reference, {face: {point, normal, body}}; a snapped point starts a tape as before
##   {who: "pull"}            the pull it was picked up in (H620)
var tape_for := {}
## Hands main the reading, which passes it on and sets `tape_for` again: {a: {point, body?}, b: {point, body?}, along?}
## for a live link, or {mm} for a typed distance.
var on_tape: Callable


func reset() -> void:
	state = {}
	forget_last()
	_hover = {}
	press_reset()
	if ctx != null:
		ctx.view.clear_dashed()
		ctx.view.clear_guides()


func hint() -> String:
	match tape_for.get("who", ""):
		"pull":
			return "Tape: click two points (or a point and type a distance); the pull takes that length and follows the boards · Esc goes back to the pull"
		"formula":
			return "Tape: click a face for a face reference, or an edge or point to measure, for %s · Esc cancels" % tape_for.label
		"box":
			return "Tape: measure for %s in Properties, from an edge for a parallel distance or from a point · Esc cancels" % tape_for.label
	if retypable():
		return "Guide: type a distance to move it, 5x to copy it 5 times, or /5 to divide it into 5"
	return "Guide: drag from an edge for a parallel guide, or from a point for a guide point, %s; type a distance" % AXIS_LOCK_HINT


func tip() -> String:
	var body := _tip_body()
	if LeftHand.keys_enabled and retypable() and int(last_action.before.count) > 1:
		return (body + "\n" if body != "" else "") + "%d guides" % int(last_action.before.count)
	return body


func _tip_body() -> String:
	if not _drawing():
		if not _hover.get("hit", false): return ""
		var edge_dir: Vector3 = _hover.get("edge_direction", Vector3.ZERO).slide(_hover.normal).normalized()
		return "Guide point" if edge_dir == Vector3.ZERO else "Parallel guide"
	var prefix := "Guide point" if state.direction == Vector3.ZERO else "Parallel guide"
	var k: String = state.get("kind", "")
	return "%s  %s%s" % [prefix, vcb_value(), ("\n" + k) if k != "" else ""]


func busy() -> bool:
	return _drawing() or retypable()


func holding() -> bool:
	return _drawing()


func keys_now() -> Dictionary:
	return {"axes": _drawing()}


func can_count() -> bool:
	"""Typing x now starts a count: mid-guide, or just after one, until something else is done."""
	return busy()


func takes() -> Array:
	return [{"kind": "count"}, {"kind": "length"}]


func accepts(ch: String) -> bool:
	return super.accepts(ch) or ch.to_lower() == "x"


func _drawing() -> bool:
	return not state.is_empty()


func vcb_value() -> String:
	return ctx.ui.format_length(state.start.distance_to(state.point)) if _drawing() else ""


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if _drawing():
		_drag(screen)
	else:
		_hover = ctx.pick.edge_or_point(screen)
		ctx.view.marker(_hover)
		ctx.ui.refresh_tip(screen)


func click(screen: Vector2) -> void:
	forget_last()
	if _drawing():
		_drag(screen)
		_finish()
		return
	var hit := ctx.pick.edge_or_point(screen)
	if not hit.get("hit", false): return
	if tape_for.get("who", "") == "formula" and hit.get("snap", "") in ["", "grid"] and _body_of(hit, screen) != "":
		var at: Vector3 = hit.point
		var facing: Vector3 = hit.normal
		reset()
		if on_tape.is_valid():
			on_tape.call({"face": {"point": [at.x, at.y, at.z], "normal": [facing.x, facing.y, facing.z], "body": _body_of(hit, screen)}})
		return
	var edge_direction: Vector3 = hit.get("edge_direction", Vector3.ZERO)
	var normal: Vector3 = hit.normal
	edge_direction = edge_direction.slide(normal).normalized()
	state = {"start": hit.point, "point": hit.point, "normal": normal, "start_body": _body_of(hit, screen),
		"end_body": "",
		"edge_direction": edge_direction, "direction": edge_direction,
		"grid_start": hit.get("snap", "") == "grid" and edge_direction == Vector3.ZERO,
		"toward": Vector3.ZERO, "snapped": false,
		"lock": -1, "lock_mode": "free", "inferred": -1, "inferred_dir": -1, "kind": ""}
	press_started(screen)


func key(e: InputEventKey) -> bool:
	if _drawing():
		var perp_dir: Vector3 = state.normal.cross(state.edge_direction).normalized() \
			if state.edge_direction != Vector3.ZERO else state.normal.normalized()
		if perp_lock_key(e, state, perp_dir) or axis_lock_key(e, state):
			_drag(ctx.pick.cursor())
			return true
	return false


func double_click(screen: Vector2) -> void:
	if not _drawing(): click(screen)
	if _drawing() and state.direction != Vector3.ZERO:
		_commit(state.start)


func release(screen: Vector2) -> void:
	if not press_released().get("drag", false) or not _drawing(): return
	_drag(screen)
	_finish()


func typed(txt: String) -> void:
	if not _drawing():
		amend_last(txt)
		return
	var along: Vector3 = state.point - state.start
	if along.length() < GEOMETRY_TOLERANCE_MM: along = state.toward
	if along.length() < GEOMETRY_TOLERANCE_MM and state.get("lock_mode", "free") == "axis":
		along = Geo.axis_vector(state["lock"])
		if _is_along_edge(along, state.edge_direction):
			state.direction = Vector3.ZERO
		else:
			state.direction = state.edge_direction
			along = along - state.direction * along.dot(state.direction)
	elif along.length() < GEOMETRY_TOLERANCE_MM and state.get("lock_mode", "free") == "perp":
		along = state.get("perp_dir", Vector3.ZERO)
	var distance := float(txt)
	if not is_finite(distance) or absf(distance) < GEOMETRY_TOLERANCE_MM or along.length() < GEOMETRY_TOLERANCE_MM:
		return
	_commit(state.start + along.normalized() * distance, true)


func _drag(screen: Vector2) -> void:
	var start: Vector3 = state.start
	var normal: Vector3 = state.normal
	var edge_direction: Vector3 = state.edge_direction
	var mode: String = state.get("lock_mode", "free")
	var lax: int = state.get("lock", -1)
	var guide_axis := -1
	var hit := {}
	var raw_offset := Vector3.ZERO
	var offset := Vector3.ZERO
	if mode in ["axis", "perp"]:
		var dir_v: Vector3 = Geo.axis_vector(lax) if mode == "axis" else state.get("perp_dir", Vector3.ZERO)
		var pt := ctx.pick.point(screen, "")
		var point_snap: bool = not pt.is_empty() and pt.get("kind", "") in Geo.POINT_SNAPS
		var dest = (start + dir_v * (pt["point"] - start).dot(dir_v)) if point_snap \
			else (ctx.pick.axis_dest(screen, start, lax, "") if mode == "axis" else dir_dest(screen, start, dir_v, ""))
		if dest == null: return
		var kind: String = pt["kind"] if point_snap else axis_lock_label(state)
		raw_offset = dest - start; offset = raw_offset
		hit = {"hit": true, "point": dest, "snap": kind}
		state.snapped = point_snap; state.kind = kind
	elif mode == "plane":
		var plane_n := axis_lock_plane_normal(state)
		var pt := ctx.pick.point(screen, "")
		var inf := -1 if not pt.is_empty() else ctx.pick.axis(screen, start, axis_lock_axes(state), state.get("inferred", -1))
		if pt.is_empty(): state["inferred"] = inf
		if inf >= 0: guide_axis = inf
		var dest = (pt["point"] - plane_n * (pt["point"] - start).dot(plane_n)) if not pt.is_empty() \
			else (ctx.pick.axis_dest(screen, start, inf, "") if inf >= 0 else ctx.pick.plane_dest(screen, start, plane_n))
		if dest == null: return
		var kind: String = pt["kind"] if not pt.is_empty() else (("on " + AXIS_LOCK_AXES[inf] + " axis") if inf >= 0 else axis_lock_label(state))
		raw_offset = dest - start; offset = raw_offset
		hit = {"hit": true, "point": dest, "snap": kind}
		state.snapped = not pt.is_empty(); state.kind = kind
	else:
		if edge_direction != Vector3.ZERO:
			var pt := ctx.pick.point(screen, "")
			if not pt.is_empty():
				var dest: Vector3 = pt["point"]
				raw_offset = dest - start; offset = raw_offset
				hit = {"hit": true, "point": dest, "snap": pt["kind"]}
				state.snapped = true; state.kind = pt["kind"]; state["inferred"] = -1; state["inferred_dir"] = -1
			else:
				var ea := _edge_axis(edge_direction)
				var ax := -1; var d_vec := Vector3.ZERO; var kind := ""
				if ea >= 0:
					state["inferred_dir"] = -1
					ax = ctx.pick.axis(screen, start, [(ea + 1) % 3, (ea + 2) % 3], state.get("inferred", -1))
					state["inferred"] = ax
				else:
					state["inferred"] = -1
					var dirs: Array[Vector3] = [normal.cross(edge_direction).normalized(), normal.normalized()]
					var idx := _infer_direction(screen, start, dirs, state.get("inferred_dir", -1))
					state["inferred_dir"] = idx
					if idx >= 0:
						d_vec = dirs[idx]; ax = _edge_axis(d_vec)
						if ax < 0: kind = "square to edge" if idx == 0 else "normal to face"
				if ax >= 0 or d_vec != Vector3.ZERO:
					var dest = ctx.pick.axis_dest(screen, start, ax, "") if ax >= 0 else dir_dest(screen, start, d_vec, "")
					if dest != null:
						if ax >= 0: guide_axis = ax; kind = "on " + AXIS_LOCK_AXES[ax] + " axis"
						raw_offset = dest - start; offset = raw_offset
						hit = {"hit": true, "point": dest, "snap": kind}
						state.snapped = false; state.kind = kind
		if hit.is_empty():
			var ray := ctx.pick.ray(screen)
			var den: float = ray.direction.dot(normal)
			if absf(den) < 1e-6: return
			var q: Vector3 = ray.origin + ray.direction * ((start - ray.origin).dot(normal) / den)
			hit = ctx.pick.snap({"hit": true, "point": q, "normal": normal, "body": "", "rect": ""}, screen)
			offset = (hit.point - start).slide(normal)
			raw_offset = (q - start).slide(normal)
			state.snapped = hit.get("snap", "") not in ["", "grid"]
			state.kind = hit.get("snap", "")
	if mode == "free" and state.get("grid_start", false):
		edge_direction = _grid_line_direction(raw_offset, normal)
	var along_edge := _is_along_edge(raw_offset, edge_direction)
	# A long reach can put a deliberate offset inside the along-edge cone. Honour an exact
	# destination off the line. Keep the angular tolerance for a freehand point along it.
	if along_edge and mode == "free" and state.kind in Geo.POINT_SNAPS:
		along_edge = offset.slide(edge_direction).length() < GEOMETRY_TOLERANCE_MM
	var direction := Vector3.ZERO if along_edge else edge_direction
	state.direction = direction
	if along_edge:
		state.toward = edge_direction * raw_offset.dot(edge_direction)
		state.point = start + edge_direction * offset.dot(edge_direction)
	else:
		state.toward = raw_offset - direction * raw_offset.dot(direction)
		state.point = start + offset - direction * offset.dot(direction)
	perp_lock_guides(start, state, guide_axis)
	if not tape_for.is_empty(): state.end_body = _body_at(screen)
	ctx.view.marker(hit)
	ctx.view.preview_guide(start, state.point, direction)
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


## H525 (140507): from a grid point the drag picks the grid line: dragged within ALONG_EDGE_DEG of a grid axis in the
## face's plane, the guide is a line along the other in-plane axis through where you end (a line across the drag, as
## from an edge); any other drag (or a sloped face) is zero: a guide point.
static func _grid_line_direction(raw_offset: Vector3, normal: Vector3) -> Vector3:
	var k := normal.abs().max_axis_index()
	if absf(normal[k]) < 0.999 or raw_offset.length() < GEOMETRY_TOLERANCE_MM: return Vector3.ZERO
	var best := -1
	for i in 3:
		if i != k and (best < 0 or absf(raw_offset[i]) > absf(raw_offset[best])): best = i
	if absf(raw_offset[best]) < raw_offset.length() * cos(deg_to_rad(ALONG_EDGE_DEG)): return Vector3.ZERO
	for i in 3:
		if i != k and i != best: return Geo.axis_vector(i)
	return Vector3.ZERO


static func _edge_axis(edge_direction: Vector3) -> int:
	if edge_direction.length_squared() < 0.5:
		return -1
	var k := edge_direction.abs().max_axis_index()
	return k if absf(edge_direction[k]) > 0.999 else -1


func _infer_direction(screen: Vector2, anchor: Vector3, dirs: Array[Vector3], current: int) -> int:
	var a_proj := ctx.pick.project(anchor)
	if a_proj.get("behind", false): return -1
	var a2: Vector2 = a_proj["screen"]
	var dv := screen - a2
	if dv.length() < 15.0: return -1
	var best := -1
	var best_ang := INF
	for i in dirs.size():
		if dirs[i].length_squared() < 0.5: continue
		var b_proj := ctx.pick.project(anchor + dirs[i] * 100.0)
		if b_proj.get("behind", false): continue
		var dir2: Vector2 = b_proj["screen"] - a2
		if dir2.length() < 3.0: continue
		var ang := rad_to_deg(dv.angle_to(dir2))
		ang = minf(absf(ang), 180.0 - absf(ang))
		var limit: float = Inference.release_deg if i == current else Inference.infer_deg
		if ang < limit and ang < best_ang:
			best_ang = ang
			best = i
	return best


static func _is_along_edge(raw_offset: Vector3, edge_direction: Vector3) -> bool:
	if edge_direction == Vector3.ZERO or raw_offset.length() < GEOMETRY_TOLERANCE_MM:
		return false
	return absf(raw_offset.normalized().dot(edge_direction)) >= cos(deg_to_rad(ALONG_EDGE_DEG))


func _finish() -> void:
	var distance: float = state.start.distance_to(state.point)
	if distance >= GEOMETRY_TOLERANCE_MM and pointer_distance_ok(distance, state.snapped):
		_commit(state.point)


func _commit(point: Vector3, typed_distance := false) -> void:
	var start: Vector3 = state.start
	var direction: Vector3 = state.direction
	if not tape_for.is_empty():
		var tape := _tape(start, point, typed_distance)
		ctx.ui.clear_rejection()
		reset()
		if tape.is_empty(): return
		if on_tape.is_valid(): on_tape.call(tape)
		return
	ctx.ui.clear_rejection()
	reset()
	_place(start, point - start, direction, 1, false)


## The measurement for a Properties cell: each end with the board it was picked on, and `along` when the tape gave a
## parallel or locked distance rather than the straight one (an edge's parallel, an axis or square lock, an inferred
## axis), so the worker keeps measuring the same way as the boards move. Empty when there's nothing to measure.
func _tape(start: Vector3, point: Vector3, typed_distance: bool) -> Dictionary:
	var span := point - start
	if span.length() < GEOMETRY_TOLERANCE_MM: return {}
	if typed_distance: return {"mm": span.length()}
	var a := {"point": [start.x, start.y, start.z]}
	var b := {"point": [point.x, point.y, point.z]}
	if str(state.get("start_body", "")) != "": a["body"] = str(state.start_body)
	if str(state.get("end_body", "")) != "": b["body"] = str(state.end_body)
	var tape := {"a": a, "b": b}
	var kind := str(state.get("kind", ""))
	if state.direction != Vector3.ZERO or state.get("lock_mode", "free") != "free" or kind.begins_with("on ") \
			or kind in ["square to edge", "normal to face"]:
		var along := span.normalized()
		tape["along"] = [along.x, along.y, along.z]
		# an edge's parallel or a face's normal turns with the board it was taken on; an axis lock stays the world's
		var world_axis: bool = state.get("lock_mode", "free") in ["axis", "plane"] or kind.begins_with("on ")
		if not world_axis and a.has("body"): tape["along_body"] = a.body
	return tape


## The board a picked point is on: its own `body`, else the board under the pointer.
func _body_of(hit: Dictionary, screen: Vector2) -> String:
	var body := str(hit.get("body", ""))
	return body if body != "" else str(ctx.pick.hit(screen).get("body", ""))


## The board the tape's far end is on: a snapped point's board, else the board under the pointer.
func _body_at(screen: Vector2) -> String:
	var pt := ctx.pick.point(screen, "")
	if not pt.is_empty() and str(pt.get("body", "")) != "": return str(pt.body)
	return str(ctx.pick.hit(screen).get("body", ""))


## Append the guide at start + vector and, for a count, its copies as one grouped undo step. x5 puts guides
## at 1..5 x the vector; /5 at 1/5..5/5 of it, the guide itself being the last.
func _place(start: Vector3, vector: Vector3, direction: Vector3, count: int, divide: bool) -> void:
	var ids: Array = []
	var group_id := ""
	for i in range(1, count + 1):
		var factor := float(i) / count if divide else float(i)
		var point := start + vector * factor
		var op := {"type": "guide", "point": [point.x, point.y, point.z]}
		if direction != Vector3.ZERO:
			op.direction = [direction.x, direction.y, direction.z]
		if group_id != "":
			op["undo_group"] = group_id
		var prediction := {"guide": {"point": point, "direction": direction.normalized()}}
		var added: Dictionary = ctx.document.append(op, prediction)
		if not added.is_empty():
			ids.append(added["id"])
			if group_id == "": group_id = added["id"]
	# the guide just placed (of several copies, the last), adjustable by typing while it's the last thing done (I105)
	remember_last(ids[-1] if not ids.is_empty() else "", {"ids": ids, "start": start, "vector": vector, "direction": direction,
		"count": count, "divide": divide})
	ctx.ui.clear_typed()


func amend_last(txt: String) -> void:
	"""After the guide is placed: a new distance replaces it (and its copies); 5x or /5 sets the copies. Its ids change:
	the guides are removed and placed again, not redone in place."""
	if not retypable(): return     # something else was done since, or it was undone (H889)
	var was: Dictionary = last_action.before
	var ids: Array = was.ids
	var vector: Vector3 = was.vector
	var count: int = was.count
	var divide: bool = was.divide
	var parsed := Units.parse_array_count(txt)
	if not parsed.is_empty():
		count = parsed["count"]; divide = parsed["divide"]
	elif txt.strip_edges().is_valid_float():
		var distance := absf(float(txt))
		if distance < GEOMETRY_TOLERANCE_MM or vector.length() < GEOMETRY_TOLERANCE_MM: return
		vector = vector.normalized() * distance
	else:
		return
	var start: Vector3 = was.start
	var direction: Vector3 = was.direction
	ctx.document.remove(ids.filter(func(id): return not ctx.document.op(id).is_empty()))
	_place(start, vector, direction, count, divide)
