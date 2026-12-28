extends "res://tools/tool.gd"
## Select (Space): click a drawing or a board (from outside, its whole assembly or array row) to select it; Shift-click adds or
## removes; click empty space to clear. Inside a board, pick geometry and grow the pick with repeated clicks.
## Double-click enters an edit level; Esc clears geometric picks before leaving, or plain-click empty space outside it.
##
## Context-only: left-to-right box requires all projected triangles contained; right-to-left tests intersection.
## Entry points: Tool event methods, box_ids.

const Computer := preload("res://computer.gd")
const TOOL := {"id": "select", "label": "Select", "key": KEY_SPACE, "order": 10}   # the toolbar, the Tools menu and the key (tool_registry.gd)


const GROWTH := ["part", "neighbors", "board"]
const GROW_MS := 500
const SIDE_PX := 6.0        # how near a side of a drawing a click takes it, as inference.gd `drawing_hit` for a line

var _last_part := {}
var _last_press := 0
var _growth_step := 0
var _hover_key := []
var _hover_tris := PackedVector3Array()


func hint() -> String:
	return Computer.words("Select: click or drag a box (right = enclosed, left = crossing), Shift adds. Double-click goes one level in: a group, a board, then the drawing that made the face; inside a drawing a click takes one line; click outside to leave. {cmd_word}G groups")


func mouse_moved(screen: Vector2) -> void:
	if pressed and screen.distance_to(anchor) > 6.0:
		dragging = true
		_hover_key = []
		_hover_tris = PackedVector3Array()
		_show_box(screen)
		return
	var bid := _picked_id(screen)
	var side := _side_at(screen)
	if not side.is_empty():
		_hover_key = []
		ctx.view.preview(PackedVector3Array(), "hover", PackedVector3Array([side.a, side.b]), Palette.SELECTED_LINE)
		return
	if bid == "" or bid == ctx.selection.entered_board() or _selected(bid):
		ctx.view.clear_preview()
		_hover_key = []
		_hover_tris = PackedVector3Array()
		return
	var drawing := ctx.model.drawing(bid)
	if drawing.is_empty():
		var unit: Dictionary = ctx.selection.unit_of(bid)
		var tris := ctx.model.unit_triangles(unit)
		var key := ["board", bid, unit.get("id", ""), unit.get("kind", "")]
		if _hover_key == key and _hover_tris == tris: return
		_hover_key = key
		_hover_tris = tris
		ctx.view.clear_preview()
		ctx.view.preview(tris, "hover")
	else:
		var key := ["drawing", bid]
		if _hover_key == key and _hover_tris == drawing.tris: return
		_hover_key = key
		_hover_tris = drawing.tris
		ctx.view.clear_preview()
		ctx.view.preview(drawing.tris, "hover", drawing.segments, Palette.SELECTED_LINE)


func _selected(bid: String) -> bool:
	"""All that a click on this would pick is selected: it is lit already, and a hover over that would blur the two (T578)."""
	var ids: Array = ctx.selection.ids()
	return ids.has(bid) and ctx.selection.unit_of(bid).get("bodies", [bid]).all(func(b): return ids.has(b))


func _picked_id(screen: Vector2) -> String:
	var hit := ctx.pick.hit(screen)
	var drawing := ctx.pick.drawing_hit(screen, hit)
	if not drawing.is_empty(): return drawing.body
	if hit.get("rect", "") != "": hit = ctx.pick.hit_board(screen)
	var body: String = hit.get("body", "")
	return body if ctx.selection.in_context(body) and not ctx.selection.is_hidden(body) else ""


func _part_at(screen: Vector2, bid: String) -> Dictionary:
	var body := ctx.selection.entered_board()
	if body == "" or ctx.selection.is_hidden(body) or (bid != "" and bid != body): return {}
	var edge := ctx.pick.board_edge(screen, body)
	if not edge.is_empty(): return ctx.model.whole_edge(edge)     # a curve's piece means its whole edge (T282)
	return _face_at(screen, body) if bid != "" else {}


## Inside a drawing, the side of a rectangle or polygon under the pointer as {body: the drawing, a, b}; {} when a line or arc
## is nearer, or there is none (H884).
func _side_at(screen: Vector2) -> Dictionary:
	if not ctx.selection.in_drawing(): return {}
	var best := {}
	var nearest := minf(ctx.pick.snap_radius(), SIDE_PX)
	for id in ctx.model.drawing_ids():
		if ctx.selection.is_hidden(id) or not ctx.selection.in_context(id): continue
		var whole := ctx.model.sides_of(id)
		var lines: PackedVector3Array = whole if not whole.is_empty() else ctx.model.drawing(id).get("segments", PackedVector3Array())
		for i in range(0, lines.size(), 2):
			var a := ctx.pick.project(lines[i])
			var b := ctx.pick.project(lines[i + 1])
			if a.behind or b.behind: continue
			var gap := screen.distance_to(Geometry2D.get_closest_point_to_segment(screen, a.screen, b.screen))
			if gap >= nearest: continue
			nearest = gap
			best = {} if whole.is_empty() else {"body": id, "a": lines[i], "b": lines[i + 1]}
	return best


func _face_at(screen: Vector2, body: String) -> Dictionary:
	var hit := ctx.pick.hit_board(screen)
	return ctx.model.face_at(body, hit.normal, hit.point, hit.get("tri", -1)) if hit.get("body", "") == body else {}


func _same_part(pick: Dictionary, other: Dictionary) -> bool:
	if pick == other: return true
	if pick.body != other.get("body") or pick.has("a") != other.has("a"): return false
	if pick.has("a"):
		return Geo.edge_key(pick.a, pick.b) == Geo.edge_key(other.a, other.b)
	# A new triangulation can move the canonical interior point of the same face.
	return pick == ctx.model.face_at(other.body, other.normal, other.point)


func _select_part(part: Dictionary, cmd: bool, native_double: bool) -> void:
	if cmd:
		_last_part = {}
		var edges := ctx.selection.edges()
		var faces := ctx.selection.faces()
		var parts := edges if part.has("a") else faces
		var match_index := parts.find_custom(func(other): return _same_part(part, other))
		if match_index == -1: parts.append(part)
		else: parts.remove_at(match_index)
		ctx.selection.set_parts(edges, faces)
		return
	var now := Time.get_ticks_msec()
	var within_time := now - _last_press <= GROW_MS or (native_double and _growth_step == 0)
	var has_selection := not (ctx.selection.edges().is_empty() and ctx.selection.faces().is_empty() and ctx.selection.ids().is_empty())
	var again := within_time and has_selection and _same_part(part, _last_part)
	if again and double_click_opens and not part.has("a"):          # one level in: the drawing that made this face (H864)
		_last_part = {}
		ctx.ui.open_drawing(part.body, {"normal": part.normal, "point": part.point})
		return
	_growth_step = mini(_growth_step + 1, GROWTH.size() - 1) if again else 0
	_last_part = part
	_last_press = now
	match GROWTH[_growth_step]:
		"part":
			if part.has("a"): ctx.selection.set_parts([part], [])
			else: ctx.selection.set_parts([], [part])
		"neighbors":
			ctx.selection.set_parts([], ctx.model.adjacent_faces(part))
		"board":
			ctx.selection.set_ids([part.body])


func click(screen: Vector2) -> void:
	_click(screen, false)
	mouse_moved(screen)          # the hover gives way to the selection, or comes back on a board let go


func _click(screen: Vector2, native_double: bool) -> void:
	anchor = screen; pressed = true; dragging = false; _leave_on_release = 0
	before = ctx.selection.ids()
	before_edges = ctx.selection.edges()
	before_faces = ctx.selection.faces()
	var cmd := Computer.command_held()
	additive = Input.is_key_pressed(KEY_SHIFT) or cmd
	var bid := _picked_id(screen)
	var line := ctx.pick.centre_line(screen)          # a spun board's dotted centre line: the way back to its outline (H864)
	if not line.is_empty() and ctx.selection.in_context(line.body) and (bid == "" or bid == line.body) \
			and (bid == "" or ctx.selection.entered_board() != bid):
		if native_double:
			reset()
			var face := _face_at(screen, line.body)       # the line runs in front of the board: the face there says which (H875)
			ctx.ui.open_drawing(line.body, {"object": line.object} if face.is_empty() else
				{"normal": face.normal, "point": face.point, "or_object": line.object})
			return
		bid = line.body
	var part := {} if bid == line.get("body", "-") and ctx.selection.entered_board() == bid else _part_at(screen, bid)
	if not part.is_empty():
		_select_part(part, cmd, native_double)
		return
	_last_part = {}
	var side := _side_at(screen)
	if not side.is_empty():
		var sides: Array = before_edges.duplicate() if additive else []
		var again := sides.find_custom(func(e): return _same_part(side, e))
		if again == -1: sides.append(side)
		else: sides.remove_at(again)
		ctx.selection.set_parts(sides, [])
		return
	if native_double:
		reset()
		ctx.selection.enter(bid)
		if ctx.selection.entered_board() != "": ctx.view.clear_preview()
		return
	var unit := ctx.selection.unit_of(bid)
	if unit.is_empty():
		if not additive:
			ctx.selection.set_ids([])
			_leave_on_release = levels_outside(screen)
		return
	var ids: Array = unit["bodies"].duplicate()
	if ids.has(bid):
		ids.erase(bid)
		ids.push_front(bid)
	var sel: Array = ctx.selection.ids()
	if additive:
		var all_in := ids.all(func(b): return sel.has(b))
		for b in ids:
			if all_in: sel.erase(b)
			elif not sel.has(b): sel.append(b)
	else:
		sel = ids.duplicate()
	ctx.selection.set_ids(sel)


func double_click(screen: Vector2) -> void:
	if dragging: reset()
	_click(screen, true)


var anchor := Vector2.ZERO
var pressed := false
var dragging := false
var additive := false
var _leave_on_release := 0      # levels a plain click on empty space leaves when let go (T317, T433)
var before: Array = []
var before_edges: Array = []
var before_faces: Array = []


func in_gesture() -> bool:
	return dragging


func reset() -> void:
	if dragging:
		if before_edges.is_empty() and before_faces.is_empty(): ctx.selection.set_ids(before)
		else: ctx.selection.set_parts(before_edges, before_faces)
	_last_part = {}
	_hover_key = []
	_hover_tris = PackedVector3Array()
	_leave_on_release = 0
	pressed = false; dragging = false
	ctx.view.clear_selection_box()


func _show_box(screen: Vector2) -> void:
	ctx.view.selection_box(anchor, screen)


func levels_outside(screen: Vector2) -> int:
	"""How many entered levels, the current one first, a click at `screen` falls outside of. A level's extent is its
	boards' rectangle on screen, as SketchUp's is its bounding box: a click outside the group and its parent leaves
	both at once (T433); one inside the parent but outside the group leaves just the group."""
	var n := 0
	for level in range(ctx.selection.depth(), 0, -1):
		if _on_screen_rect(screen, ctx.selection.level_bodies(level)): break
		n += 1
	return n


func leave_outside(screen: Vector2) -> int:
	"""Another tool's click that did nothing (T433): leave the levels it falls outside of, as Esc would. Returns how many."""
	var n := levels_outside(screen)
	if n > 0: ctx.selection.leave(n)
	return n


func _on_screen_rect(screen: Vector2, bodies: Array) -> bool:
	var lo := Vector2(INF, INF)
	var hi := -lo
	var any := false
	for b in bodies:
		if ctx.selection.is_hidden(b): continue
		var drawing := ctx.model.drawing(b)
		var corners: PackedVector3Array = ctx.model.triangles(b) if drawing.is_empty() else drawing.segments + drawing.tris
		for v in corners:
			var p := ctx.pick.project(v)
			if p["behind"]: continue
			any = true
			lo = lo.min(p["screen"])
			hi = hi.max(p["screen"])
	return any and Rect2(lo, hi - lo).has_point(screen)


func release(screen: Vector2) -> void:
	if not pressed: return
	if screen.distance_to(anchor) > 6.0: dragging = true
	if dragging:
		_last_part = {}
		var ids := box_ids(anchor, screen)
		if additive:
			for b in before:
				if not ids.has(b): ids.append(b)
		ctx.selection.set_ids(ids, true)
	elif _leave_on_release > 0:
		ctx.selection.leave(_leave_on_release)
	_leave_on_release = 0
	pressed = false; dragging = false
	ctx.view.clear_selection_box()


func box_ids(start: Vector2, finish: Vector2) -> Array:
	var rect := Rect2(start, finish - start).abs()
	var crossing := finish.x < start.x
	var units := {}
	for b in ctx.model.body_ids():
		if not ctx.selection.in_context(b) or ctx.selection.is_hidden(b): continue
		var unit := ctx.selection.unit_of(b)
		var key: String = str(unit.kind) + ":" + str(unit.id)
		units[key] = unit
	var ids: Array = []
	for unit in units.values():
		var contained := true
		var intersects := false
		var any := false
		for b in unit["bodies"]:
			if ctx.selection.is_hidden(b): continue
			var tris: PackedVector3Array = ctx.model.triangles(b)
			for i in range(0, tris.size(), 3):
				var triangle := PackedVector2Array()
				for j in 3:
					var point := ctx.pick.project(tris[i + j])
					if point["behind"]:
						contained = false
						continue
					triangle.append(point["screen"])
				if triangle.size() != 3: continue
				any = true
				for v in triangle:
					if not rect.has_point(v): contained = false
				if _triangle_crosses(rect, triangle): intersects = true
		if any and (intersects if crossing else contained):
			for b in unit["bodies"]:
				if not ctx.selection.is_hidden(b) and not ids.has(b): ids.append(b)
	for id in ctx.model.drawing_ids():
		if not ctx.selection.in_context(id) or ctx.selection.is_hidden(id): continue
		var drawing := ctx.model.drawing(id)
		if drawing.is_empty(): continue
		if _drawing_in_box(drawing, rect, crossing): ids.append(id)
	return ids


func _drawing_in_box(drawing: Dictionary, rect: Rect2, crossing: bool) -> bool:
	var points: PackedVector3Array = drawing.tris if drawing.segments.is_empty() else drawing.segments
	var stride := 3 if drawing.segments.is_empty() else 2
	var corners := PackedVector2Array([rect.position, Vector2(rect.end.x, rect.position.y), rect.end,
		Vector2(rect.position.x, rect.end.y)])
	for i in range(0, points.size(), stride):
		var projected := PackedVector2Array()
		for j in stride:
			var p := ctx.pick.project(points[i + j])
			if p.behind:
				if not crossing: return false
			else:
				projected.append(p.screen)
				if rect.has_point(p.screen):
					if crossing: return true
				elif not crossing: return false
		if projected.size() != stride or not crossing: continue
		if stride == 3 and _triangle_crosses(rect, projected): return true
		if stride == 2 and _crosses_border(projected[0], projected[1], corners): return true
	return not crossing and not points.is_empty()


static func _triangle_crosses(rect: Rect2, tri: PackedVector2Array) -> bool:
	for v in tri:
		if rect.has_point(v): return true
	var corners := PackedVector2Array([rect.position, Vector2(rect.end.x, rect.position.y), rect.end,
									 Vector2(rect.position.x, rect.end.y)])
	for corner in corners:
		if Geometry2D.is_point_in_polygon(corner, tri): return true
	for i in 3:
		if _crosses_border(tri[i], tri[(i + 1) % 3], corners): return true
	return false


static func _crosses_border(a: Vector2, b: Vector2, corners: PackedVector2Array) -> bool:
	for j in 4:
		if Geometry2D.segment_intersects_segment(a, b, corners[j], corners[(j + 1) % 4]) != null:
			return true
	return false
