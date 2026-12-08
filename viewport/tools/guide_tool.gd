extends "res://tools/tool.gd"
## I90: measure from a point, or offset a line parallel to a picked edge in its face plane.

const TOOL := {"id": "guide", "label": "Guide", "tip": "Guide (T)", "key": KEY_T, "order": 45}
const ALONG_EDGE_DEG := 15.0    # drag within this angle of the picked edge -> guide point along it

const MoveTool := preload("res://tools/move_tool.gd")

var state := {}
var last := {}     # the guide just placed, still adjustable by typing: {"ids", "start", "vector", "direction", "count", "divide"} (I105)


func reset() -> void:
	state = {}
	last = {}
	press_reset()
	if ctx != null: ctx.view.clear_dashed()


func hint() -> String:
	if not last.is_empty():
		return "Guide: type a distance to move it, 5x to copy it 5 times, or /5 to divide it into 5"
	return "Guide: drag from an edge for a parallel guide, or from a point for a guide point; type a distance"


func busy() -> bool:
	return not state.is_empty() or not last.is_empty()


func accepts(ch: String) -> bool:
	return super.accepts(ch) or ch.to_lower() == "x"


func parse_array_count(txt: String) -> Dictionary:
	return MoveTool.parse_array_count(txt)


func _drawing() -> bool:
	return not state.is_empty()


func vcb_value() -> String:
	return ctx.ui.format_length(state.start.distance_to(state.point)) if _drawing() else ""


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if _drawing():
		_drag(screen)
	else:
		ctx.view.marker(ctx.pick.snap(ctx.pick.hit(screen), screen))


func click(screen: Vector2) -> void:
	last = {}
	if _drawing():
		_drag(screen)
		_finish()
		return
	var hit := ctx.pick.snap(ctx.pick.hit(screen), screen)
	if not hit.get("hit", false): return
	var edge_direction: Vector3 = hit.get("edge_direction", Vector3.ZERO)
	var normal: Vector3 = hit.normal
	edge_direction = edge_direction.slide(normal).normalized()
	state = {"start": hit.point, "point": hit.point, "normal": normal,
		"edge_direction": edge_direction, "direction": edge_direction,
		"toward": Vector3.ZERO, "snapped": false}
	press_started(screen)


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
		_amend_last(txt)
		return
	var along: Vector3 = state.point - state.start
	if along.length() < GEOMETRY_TOLERANCE_MM: along = state.toward
	var distance := float(txt)
	if not is_finite(distance) or absf(distance) < GEOMETRY_TOLERANCE_MM or along.length() < GEOMETRY_TOLERANCE_MM:
		return
	_commit(state.start + along.normalized() * distance)


func _drag(screen: Vector2) -> void:
	var start: Vector3 = state.start
	var normal: Vector3 = state.normal
	var edge_direction: Vector3 = state.edge_direction
	var ray := ctx.pick.ray(screen)
	var den: float = ray.direction.dot(normal)
	if absf(den) < 1e-6: return
	var q: Vector3 = ray.origin + ray.direction * ((start - ray.origin).dot(normal) / den)
	var hit := ctx.pick.snap({"hit": true, "point": q, "normal": normal, "body": "", "rect": ""}, screen)
	var offset: Vector3 = (hit.point - start).slide(normal)
	var raw_offset := (q - start).slide(normal)
	var along_edge := _is_along_edge(raw_offset, edge_direction)
	var direction := Vector3.ZERO if along_edge else edge_direction
	state.direction = direction
	if along_edge:
		state.toward = edge_direction * raw_offset.dot(edge_direction)
		state.point = start + edge_direction * offset.dot(edge_direction)
	else:
		state.toward = raw_offset - direction * raw_offset.dot(direction)
		state.point = start + offset - direction * offset.dot(direction)
	state.snapped = hit.get("snap", "") not in ["", "grid"]
	ctx.view.marker(hit)
	ctx.view.preview_guide(start, state.point, direction)
	ctx.ui.refresh_measurements()


static func _is_along_edge(raw_offset: Vector3, edge_direction: Vector3) -> bool:
	if edge_direction == Vector3.ZERO or raw_offset.length() < GEOMETRY_TOLERANCE_MM:
		return false
	return absf(raw_offset.normalized().dot(edge_direction)) >= cos(deg_to_rad(ALONG_EDGE_DEG))


func _finish() -> void:
	var distance: float = state.start.distance_to(state.point)
	if distance >= GEOMETRY_TOLERANCE_MM and pointer_distance_ok(distance, state.snapped):
		_commit(state.point)


func _commit(point: Vector3) -> void:
	var start: Vector3 = state.start
	var direction: Vector3 = state.direction
	ctx.ui.clear_rejection()
	reset()
	_place(start, point - start, direction, 1, false)


## Append the guide at start + vector and, for a count, its copies (each an ordinary guide op: the
## journal has no grouped undo, so Undo takes them back one at a time). x5 puts guides at 1..5 x the
## vector; /5 at 1/5..5/5 of it, the guide itself being the last.
func _place(start: Vector3, vector: Vector3, direction: Vector3, count: int, divide: bool) -> void:
	var ids: Array = []
	for i in range(1, count + 1):
		var factor := float(i) / count if divide else float(i)
		var point := start + vector * factor
		var op := {"type": "guide", "point": [point.x, point.y, point.z]}
		if direction != Vector3.ZERO:
			op.direction = [direction.x, direction.y, direction.z]
		var added: Dictionary = ctx.document.append(op)
		if not added.is_empty(): ids.append(added["id"])
	last = {"ids": ids, "start": start, "vector": vector, "direction": direction, "count": count, "divide": divide}
	ctx.ui.clear_typed()
	ctx.document.sync()


## After the guide is placed: a new distance replaces it (and its copies); 5x or /5 sets the copies.
func _amend_last(txt: String) -> void:
	if last.is_empty(): return
	var ids: Array = last.ids
	if ids.is_empty() or ctx.document.op(ids[-1]).is_empty():     # undone since
		last = {}
		return
	var vector: Vector3 = last.vector
	var count: int = last.count
	var divide: bool = last.divide
	var parsed := parse_array_count(txt)
	if not parsed.is_empty():
		count = parsed["count"]; divide = parsed["divide"]
	elif txt.strip_edges().is_valid_float():
		var distance := absf(float(txt))
		if distance < GEOMETRY_TOLERANCE_MM or vector.length() < GEOMETRY_TOLERANCE_MM: return
		vector = vector.normalized() * distance
	else:
		return
	var start: Vector3 = last.start
	var direction: Vector3 = last.direction
	for i in ids.size():
		if not ctx.document.op(ids[i]).is_empty(): ctx.document.remove(ids[i], i == ids.size() - 1)
	_place(start, vector, direction, count, divide)
