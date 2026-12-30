extends "res://tools/tool.gd"
## Edit the outline (T615, H864): the drawing a step of a board was made from, open in place, the solid faint round it.
##
## The level below a board: Select opens it with a double-click on a face (../open_drawing.gd asks the worker which
## drawing made it), so it has no button of its own. Drag a point, a side, an arc's middle or the centre line; click a
## side and type its length; double-click a side for a new point; Delete takes a point or a side out. What you see spins
## up as you drag, and each finished change is an `edit_drawing` op of its own: nothing is left to save. With a side out
## the outline is open: only the window knows, the solid stays as it was, and Revolve's hint says how to close it.
## Esc stops what is unfinished, else goes back to the board. The maths is ../outline_edit.gd's.
## Entry points: open, level, escape, delete_picked, take_back, document_changed, enter_pressed, left.
const Outline := preload("res://outline_edit.gd")
const RevolveTool := preload("res://tools/revolve_tool.gd")
const Shape := preload("res://revolve_shape.gd")

const TOOL := {"id": "edit_drawing", "label": "Edit outline", "key": KEY_NONE, "order": 900, "hidden": true, "show_links": true}
const HOLD_PX := 9.0           # how near a point, a side or the centre line the pointer takes hold of it
const LINE_UP_PX := 6.0        # how near a dragged point comes to another's height before it lines up with it
const LIVE_STEPS := 36         # facets in a whole turn while dragging

var body := ""                 # the board whose drawing is open, "" when none is
var drawing := {}              # the worker's `drawing_at` answer (its geometry is `outline`)
var outline: Array = []
var axis = null                # the v of a spun outline's centre line
var picked := {}               # the last thing clicked: {kind: point | middle | centre | pole | side | axis, ...}
var _over := {}                # the same, under the pointer
var _drag := {}                # {held, from: [u, v], outline, axis}: a drag under way, and what Esc gives back
var _open_steps: Array = []    # the outlines before each change since a side was taken out: only the window has them
var _made := {}                # an edit_drawing op's ID ("" before any) -> the drawing after it, for undo and redo
var _at := ""                  # the op the outline on screen is from
var _committing := false


# ---------------- coming in and going out ----------------
func open(board: String, found: Dictionary) -> void:
	body = board
	_made = {}
	_at = ctx.document.last_drawing_edit(found.object)
	picked = {}
	_adopt(found)
	_made[_at] = _state()
	ctx.view.faint(body, _copy_ids())
	_show()


func _adopt(found: Dictionary) -> void:
	drawing = found.duplicate(true)
	drawing["z"] = 1.0 if _vec(found.x).cross(_vec(found.y)).dot(_vec(found.n)) > 0.0 else -1.0
	outline = drawing.geometry
	axis = 0.0 if drawing.has("spin") else null
	drawing.erase("geometry")


func _state() -> Dictionary:
	return {"drawing": drawing.duplicate(true), "outline": outline.duplicate(true), "axis": axis}


func _restore(state: Dictionary) -> void:
	drawing = state.drawing.duplicate(true)
	outline = state.outline.duplicate(true)
	axis = state.axis


func left() -> void:
	"""Another tool is chosen: the drawing closes. Everything finished is in the model already."""
	if body == "": return
	body = ""
	drawing = {}
	outline = []
	picked = {}
	_over = {}
	_drag = {}
	_open_steps = []
	_made = {}
	press_reset()
	ctx.view.faint("")
	ctx.view.clear_preview()
	ctx.view.clear_see_through()
	ctx.view.hide_marker()
	ctx.ui.set_cursor("")


func reset() -> void:
	"""The gesture stops; the drawing stays open until another tool is chosen (`left`)."""
	if not _drag.is_empty():
		outline = _drag.outline
		axis = _drag.axis
		_drag = {}
	press_reset()
	if body != "": _show()


func level() -> Dictionary:
	return {} if body == "" else {"kind": "drawing", "id": drawing.object, "label": "%s outline" % drawing.label}


func escape() -> void:
	"""Esc (William, 25 Dec 2026): only what is unfinished stops; with nothing unfinished, up one level."""
	if ctx.ui.typed_text() != "": ctx.ui.clear_typed()
	elif not _drag.is_empty(): reset()
	else: ctx.ui.leave_drawing()
	_refresh()


func document_changed(idle: bool) -> void:
	"""An undo, a redo or a refusal: the outline goes back with the solid. Once FreeCAD has caught up it is asked again,
	so what is on screen is always the sketch as it is."""
	if body == "" or _committing: return
	var last: String = ctx.document.last_drawing_edit(drawing.object)
	if last != _at:
		_drag = {}
		_open_steps = []
		press_reset()
		_at = last
		picked = {}
		if _made.has(last): _restore(_made[last])
		ctx.view.faint(body, _copy_ids())
		_show()
		_refresh()
	if idle: ctx.document.ask_drawing(body, drawing.object, _on_drawing.bind(body, _at))


func _on_drawing(resp: Dictionary, counts: bool, asked: String, at: String) -> void:
	if not counts or body != asked or at != _at or not _drag.is_empty() or not _open_steps.is_empty(): return
	if not resp.get("ok", false) or resp.get("drawing") == null:
		ctx.ui.leave_drawing()
		ctx.ui.show_status(str(resp.get("reason", resp.get("error", ""))) if str(resp.get("reason", "")) != "" else "That outline is gone")
		return
	_keep_picked(func(): _adopt(resp.drawing))
	_made[_at] = _state()
	ctx.view.faint(body, _copy_ids())
	_show()


func _keep_picked(change: Callable) -> void:
	"""What is picked stays picked over a change of frame (the centre line moved) or of the lines' order."""
	var at = world(picked.at) if picked.has("at") else null
	var was: int = outline[picked.i].get("was", -1) if picked.get("kind", "") == "side" else -1
	change.call()
	_over = {}
	if at != null:
		var kind: String = picked.kind
		picked = {}
		for spot in Outline.spots(outline):
			if spot.kind == kind and world(spot.at).distance_to(at) < 0.01: picked = {"kind": kind, "at": spot.at}
	elif was >= 0:
		var i := outline.find_custom(func(g): return g.get("was", -1) == was)
		picked = {} if i < 0 else {"kind": "side", "i": i}


func _still_there(what: Dictionary) -> bool:
	if what.get("kind", "") == "side": return what.i < outline.size()
	return what.is_empty() or what.kind == "axis" or _spot(what).size() > 0


# ---------------- the frame ----------------
static func _vec(a: Array) -> Vector3: return Vector3(a[0], a[1], a[2])


func _copies() -> Array:
	return drawing.get("copies", []).filter(func(c): return not ctx.selection.is_hidden(c.body))


func _copy_ids() -> Array:
	return _copies().map(func(c): return String(c.body))


static func _world_in(f: Dictionary, p: Array) -> Vector3:
	return _vec(f.origin) + _vec(f.x) * float(p[0]) + _vec(f.y) * float(p[1])


func world(p: Array) -> Vector3:
	return _world_in(drawing, p)


func _frame_of(f: Dictionary) -> Transform3D:
	return Transform3D(_vec(f.x), _vec(f.y), _vec(f.n) * float(drawing.get("z", 1.0)), _vec(f.origin))


func _frame() -> Transform3D:
	return _frame_of(drawing)


func middle() -> Vector3:
	var box := Rect2()
	for i in outline.size():
		for q in Outline.path(outline[i]): box = Rect2(q, Vector2.ZERO) if i == 0 and box == Rect2() else box.expand(q)
	var c := box.get_center()
	return world([c.x, c.y])


func normal() -> Vector3: return _vec(drawing.n)


func _on_plane(screen: Vector2) -> Array:
	"""The pointer on the drawing's plane as [u, v]; [] when the plane is seen edge on."""
	var ray: Dictionary = ctx.pick.ray(screen)
	var n := _vec(drawing.n)
	var den: float = ray.direction.dot(n)
	if absf(den) < 1e-4: return []
	return _uv(ray.origin + ray.direction * ((_vec(drawing.origin) - ray.origin).dot(n) / den))


func _uv(q: Vector3) -> Array:
	var d := q - _vec(drawing.origin)
	return [snappedf(d.dot(_vec(drawing.x)), 1e-5), snappedf(d.dot(_vec(drawing.y)), 1e-5)]     # the pointer's float32 noise goes


func _on_screen(p: Array) -> Vector2:
	var at: Dictionary = ctx.pick.project(world(p))
	return Vector2(INF, INF) if at.behind else at.screen


func _snapped(screen: Vector2, still: Array) -> Array:
	"""The pointer as a point of the outline: on one of `still` (the points that aren't moving) or level with one, else
	where inference.gd snaps it: another board's corner, an edge, a guide, the grid."""
	var p := _on_plane(screen)
	if p.is_empty() or ctx.pick.snapping_off(): return p
	var lines := still.duplicate()
	if axis != null: lines.append([p[0], axis])
	for q in still:
		if _on_screen(q).distance_to(screen) < ctx.pick.snap_radius():
			ctx.view.marker({"hit": true, "point": world(q), "snap": "endpoint"})
			return q.duplicate()
	var plane := {"p": _vec(drawing.origin), "n": _vec(drawing.n)}
	var other: Dictionary = ctx.pick.point(screen, body, plane)
	if other.has("point") and other.get("snap", other.get("kind", "")) in ["endpoint", "midpoint", "centre", "guide crossing", "intersection"]:
		ctx.view.marker({"hit": true, "point": other.point, "snap": other.get("snap", other.get("kind", ""))})
		return _uv(other.point)
	var free := p.duplicate()
	if ctx.pick.grid_enabled(): p = _uv(ctx.pick.on_grid({"hit": true, "point": world(p), "normal": plane.n, "body": body, "rect": ""}).point)
	var held := [false, false]
	for q in lines:
		for k in 2:
			var level_with := free.duplicate()
			level_with[k] = q[k]
			if not held[k] and _on_screen(level_with).distance_to(screen) < LINE_UP_PX:
				p[k] = q[k]
				held[k] = true
	ctx.view.marker({"hit": true, "point": world(p), "snap": "on edge" if held[0] or held[1] else "on face"})
	return p


# ---------------- what is under the pointer ----------------
func _under(screen: Vector2) -> Dictionary:
	var best := {}
	var gap := HOLD_PX
	for spot in Outline.spots(outline):
		var away := _on_screen(spot.at).distance_to(screen)
		if spot.kind == "middle": away += 1.0          # a corner wins over an arc's middle beside it
		if away < gap: gap = away; best = {"kind": spot.kind, "at": spot.at}
	if not best.is_empty(): return best
	gap = HOLD_PX
	for i in outline.size():
		if Outline.along_axis(outline[i], axis): continue          # the centre line itself is there
		var path := Outline.path(outline[i])
		for k in range(1, path.size()):
			var a := _on_screen([path[k - 1].x, path[k - 1].y])
			var b := _on_screen([path[k].x, path[k].y])
			if not a.is_finite() or not b.is_finite(): continue
			var away := Geometry2D.get_closest_point_to_segment(screen, a, b).distance_to(screen)
			if away < gap: gap = away; best = {"kind": "side", "i": i}
	if best.is_empty() and axis != null:
		var line := _axis_line()
		var a := _on_screen(line[0])
		var b := _on_screen(line[1])
		if a.is_finite() and b.is_finite() and Geometry2D.get_closest_point_to_segment(screen, a, b).distance_to(screen) < HOLD_PX:
			best = {"kind": "axis"}
	return best


func _spot(what: Dictionary) -> Dictionary:
	"""The point of the outline as it is now that `what` names."""
	if not what.has("at"): return {}
	for spot in Outline.spots(outline):
		if spot.kind == what.kind and Outline.near(spot.at, what.at): return spot
	return {}


func _axis_line() -> Array:
	var lo := INF
	var hi := -INF
	for g in outline:
		for q in Outline.path(g): lo = minf(lo, q.x); hi = maxf(hi, q.x)
	var past := 0.06 * (hi - lo) + 2.0
	return [[lo - past, axis], [hi + past, axis]]


func _on_board(screen: Vector2) -> bool:
	var ray: Dictionary = ctx.pick.ray(screen)
	var tris := ctx.model.triangles(body)
	for i in range(0, tris.size(), 3):
		if Geometry3D.ray_intersects_triangle(ray.origin, ray.direction, tris[i], tris[i + 1], tris[i + 2]) != null: return true
	return false


# ---------------- pointing, dragging ----------------
func click(screen: Vector2) -> void:
	if body == "": return
	var what := _under(screen)
	if what.is_empty() and not _on_board(screen):
		ctx.ui.leave_drawing()
		return
	picked = what
	if not what.is_empty(): _take(what, screen)
	_show()
	_refresh()


func _take(what: Dictionary, screen: Vector2) -> void:
	var why := ""
	if what.kind == "side" and outline[what.i].kind == "kept": why = "That line was drawn in FreeCAD: change it there"
	elif what.kind == "side" and outline[what.i].kind == "curve": why = "A curve is shaped by its points: drag one of those"
	elif _spot(what).get("fixed", false): why = "A line drawn in FreeCAD ends there: change it there"
	if why != "":
		ctx.ui.show_status(why)
		return
	press_started(screen)
	_drag = {"held": what, "from": _on_plane(screen), "outline": outline.duplicate(true), "axis": axis}
	if _drag.from.is_empty():
		_drag = {}
		press_reset()
		ctx.ui.show_status("The drawing is edge on from here: turn the view to change it")


func double_click(screen: Vector2) -> void:
	"""A new point on a side, held at once: let go to leave it there, or drag it where it goes."""
	if body == "": return
	var what := _under(screen)
	if what.get("kind", "") != "side" or not outline[what.i].kind in ["line", "arc"]:
		click(screen)
		return
	var before := outline.duplicate(true)
	var at := Outline.nearest_on(outline[what.i], _snapped(screen, []))
	outline = Outline.split(outline, what.i, at)
	picked = {"kind": "point", "at": at}
	press_started(screen)
	_drag = {"held": picked, "from": _on_plane(screen), "outline": before, "axis": axis, "split": outline.duplicate(true)}
	_show()
	_refresh()


func mouse_moved(screen: Vector2) -> void:
	if body == "": return
	press_moved(screen)
	if _drag.is_empty():
		_over = _under(screen)
		ctx.view.hide_marker()
	elif _press.get("moved", false): _follow(screen)
	_show()


func _follow(screen: Vector2) -> void:
	var from: Array = _drag.get("split", _drag.outline)
	var held: Dictionary = _drag.held
	outline = from
	var spot := _spot(held)
	var moving := []
	if held.kind == "side": moving = [outline[held.i].get("a", []), outline[held.i].get("b", [])]
	elif spot.size() > 0: moving = [spot.at]
	var still := Outline.joints(outline).map(func(j): return j.at).filter(
		func(p): return not moving.any(func(q): return q.size() == 2 and Outline.near(p, q)))
	var p := _snapped(screen, still)
	if p.is_empty(): return
	match String(held.kind):
		"point", "pole", "centre":
			outline = Outline.moved(from, spot.uses.map(func(use): return [use[0], use[1], p]))
			picked = {"kind": held.kind, "at": p}
		"middle":
			outline = Outline.bulge(from, spot.uses[0][0], p)
			picked = {"kind": "middle", "at": Outline.arc_middle(outline[spot.uses[0][0]])}
		"axis": axis = p[1]
		"side":
			var g: Dictionary = from[held.i]
			if g.kind == "arc": outline = Outline.bulge(from, held.i, p)
			elif g.kind == "circle":
				outline = from.duplicate(true)
				outline[held.i].radius = Vector2(p[0] - g.centre[0], p[1] - g.centre[1]).length()
			else: outline = Outline.slide_side(from, held.i, _side_step(g, p), axis)


func _side_step(g: Dictionary, p: Array) -> float:
	"""How far a side goes: from where it was, to the pointer's snapped place, however far along it it was taken."""
	return Outline.offset_of(g, p)


func release(screen: Vector2) -> void:
	if _drag.is_empty(): return
	if _press.get("moved", false): _follow(screen)
	var went: bool = press_released().get("moved", false)
	var was := _drag
	_drag = {}
	ctx.view.hide_marker()
	if went or was.has("split"): _finish(was.outline, was.axis)
	_show()
	_refresh()


# ---------------- a finished change ----------------
func _finish(before: Array, axis_before) -> void:
	"""Let go, or typed: the change is made at once, or goes back with the reason."""
	if outline == before and axis == axis_before: return
	var gaps := Outline.open_ends(outline)
	if not gaps.is_empty() and axis != null and gaps.all(func(j): return Outline.on_axis(j.at, axis)):
		outline = outline + Outline.closers(outline, axis)         # the centre line counts as an edge, as in Revolve
		gaps = []
	if not gaps.is_empty():
		_open_steps.append(before)
		return
	var why := Outline.problem(outline, axis)
	if why != "":
		outline = before
		axis = axis_before
		if not _still_there(picked): picked = {}
		ctx.ui.show_rejection(why)
		return
	var solid := Outline.solid(outline, drawing, axis)
	var op := {"type": "edit_drawing", "body": body, "object": drawing.object, "plane": drawing.plane.duplicate(true),
		"geometry": Outline.sent(outline)}
	if axis != null: op["axis"] = axis
	ctx.ui.clear_rejection()
	var base: Array = _open_steps[0] if not _open_steps.is_empty() else before
	var after := Outline.renumbered(base, outline, int(drawing.count))
	_committing = true
	var added := ctx.document.append(op, _prediction(solid))
	_committing = false
	if added.is_empty():
		outline = before
		axis = axis_before
		return
	_open_steps = []
	outline = after.outline
	drawing["count"] = after.count
	_at = added.id
	_made[_at] = _state()


func _prediction(solid: Dictionary) -> Dictionary:
	if solid.is_empty(): return {}
	var frame := _frame()
	var tris: PackedVector3Array = frame * solid.tris
	var cut: bool = drawing.cut
	var piece := {"body_id": body if drawing.base else "", "tris": tris, "edges": frame * solid.edges, "replace": bool(drawing.base),
		"style": "cut" if cut else "draft", "line_color": Palette.CUT_OUTLINE if cut else Palette.DRAFT_EDGE}
	if drawing.whole: piece["volume_mm3"] = solid.volume
	var pieces := [piece]
	for copy in _copies():
		var cf := _frame_of(copy)
		var one := {"body_id": copy.body if drawing.base else "", "tris": cf * solid.tris, "edges": cf * solid.edges,
			"replace": bool(drawing.base), "style": piece.style, "line_color": piece.line_color}
		if drawing.whole: one["volume_mm3"] = solid.volume
		pieces.append(one)
	return {"pieces": pieces, "wave": {"origin": world(Outline.spots(outline)[0].at), "tris": tris if drawing.base else ctx.model.triangles(body),
		"is_new": false, "bodies": [body], "attach": "drafts" if drawing.base else "confirmed"}}


func delete_picked() -> void:
	"""Delete: the picked corner goes, one straight side in its place; a picked side goes, and the outline is open."""
	if picked.is_empty() or not _drag.is_empty():
		ctx.ui.show_status("Click a corner or a side first, then Delete takes it out")
		return
	var before := outline
	if picked.kind == "axis":
		ctx.ui.show_status("The centre line can be moved, not taken out")
		return
	if picked.kind == "side":
		if outline.size() == 1 or outline[picked.i].kind in ["circle", "kept"]:
			ctx.ui.show_status("That is all the outline there is: undo or delete the step instead" if outline.size() == 1 else "That line can't be taken out here")
			return
		outline = Outline.without_side(outline, picked.i)
	else:
		var made := Outline.without_point(outline, _spot(picked))
		if made.why != "":
			ctx.ui.show_status(made.why)
			return
		outline = made.outline
	picked = {}
	_over = {}
	_finish(before, axis)
	_show()
	_refresh()


func take_back() -> bool:
	"""Cmd+Z with the outline open: the last change only the window has. False: undo the model's last action."""
	if body == "": return false
	if not _drag.is_empty():
		reset()
		return true
	if _open_steps.is_empty(): return false
	outline = _open_steps.pop_back()
	picked = {}
	_show()
	_refresh()
	return true


func enter_pressed() -> void:
	if _open_steps.is_empty(): return
	var close := Outline.closers(outline, axis)
	if close.is_empty():
		ctx.ui.show_status(_open_words())
		return
	var before := outline
	outline = outline + close
	_finish(before, axis)
	_show()
	_refresh()


func _open_words() -> String:
	return RevolveTool.ENCLOSE if axis != null else "Close the outline to change the solid: drag one end onto the other"


# ---------------- sizes ----------------
func _sized() -> bool:
	return picked.get("kind", "") == "axis" or picked.get("kind", "") == "side" and Outline.size_of(outline[picked.i]) > 0.0


func busy() -> bool: return body != "" and _drag.is_empty() and _sized()
func in_gesture() -> bool: return not _drag.is_empty()
func holding() -> bool: return not _drag.is_empty()


func takes() -> Array:
	return [{"kind": "length"}] if _sized() else []


func vcb_label() -> String:
	if picked.get("kind", "") == "axis": return "Move by"
	if picked.get("kind", "") == "side" and outline[picked.i].kind != "line": return "Radius"
	return "Length"


func vcb_value() -> String:
	if picked.get("kind", "") != "side" or not _sized(): return ""
	return ctx.ui.format_length(Outline.size_of(outline[picked.i]))


func typed(txt: String) -> void:
	if not _sized(): return
	var size := txt.to_float()
	var before := outline
	var axis_before = axis
	if picked.kind == "axis":              # away from the outline: a ring gets wider, a solid leg becomes a pipe
		var middle := 0.0
		for g in outline:
			for q in Outline.path(g): middle += q.y - axis
		axis -= size * (1.0 if middle > 0.0 else -1.0)
	else:
		if not size_ok(size, "A side needs a length" if outline[picked.i].kind == "line" else "It needs a radius"): return
		var made := Outline.with_length(outline, picked.i, size, axis)
		if made.why != "":
			ctx.ui.show_rejection(made.why.replace("{0}", ctx.ui.format_length(made.get("mm", 0.0))))
			return
		outline = made.outline
	_finish(before, axis_before)
	_show()
	_refresh()


func key(e: InputEventKey) -> bool:
	if e.keycode == KEY_UP and body != "":
		escape()
		return true
	return false


# ---------------- words ----------------
func hint() -> String:
	if not _open_steps.is_empty(): return _open_words()
	return "Edit outline: drag a point, a side or %s · click a side and type its length · double-click a side adds a point · Delete takes one out · Esc goes back to the board" % (
		"the centre line" if axis != null else "an arc's middle")


func tip() -> String:
	if body == "": return ""
	if not _drag.is_empty(): return _drag_words()
	if not _open_steps.is_empty() and _over.is_empty():
		return _open_words() + ("\nReturn closes it as dashed" if not Outline.closers(outline, axis).is_empty() else "")
	match String(_over.get("kind", "")):
		"point", "pole", "centre": return "Drag this point"
		"middle": return "Drag the arc's middle"
		"axis": return "Drag the centre line"
		"side":
			var g: Dictionary = outline[_over.i]
			if g.kind == "kept": return "Drawn in FreeCAD"
			if g.kind == "curve": return "Drag one of the curve's points"
			return "%s%s\nDrag, or click and type" % ["" if g.kind == "line" else "Radius ", ctx.ui.format_length(Outline.size_of(g))]
	return ""


func _drag_words() -> String:
	var held: Dictionary = _drag.held
	if held.kind == "axis": return ctx.ui.format_length(absf(axis - _drag.axis))
	if held.kind == "side":
		var g: Dictionary = outline[held.i]
		if g.kind == "line": return ctx.ui.format_length(absf(Outline.offset_of(_drag.outline[held.i], g.a)))
		return "Radius " + ctx.ui.format_length(Outline.size_of(g))
	if held.kind == "middle": return "Radius " + ctx.ui.format_length(Outline.size_of(outline[_spot(picked).uses[0][0]])) if _spot(picked).size() > 0 else ""
	var sides := []
	for use in _spot(picked).get("uses", []):
		var size := Outline.size_of(outline[use[0]]) if outline[use[0]].kind == "line" else 0.0
		if size > 0.0: sides.append(ctx.ui.format_length(size))
	return " · ".join(sides)


func _refresh() -> void:
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


# ---------------- what you see ----------------
func _show() -> void:
	if body == "": return
	var linked := PackedVector3Array()
	var plain := PackedVector3Array()
	var lit := PackedVector3Array()
	var close := PackedVector3Array()
	var copies := _copies()
	for i in outline.size():
		if Outline.along_axis(outline[i], axis): continue          # the dotted centre line is drawn there
		var on: bool = [picked, _over].any(func(w): return w.get("kind", "") == "side" and w.i == i)
		var path := Outline.path(outline[i])
		for k in range(1, path.size()):
			var a := [path[k - 1].x, path[k - 1].y]
			var b := [path[k].x, path[k].y]
			(lit if on else plain).append_array([world(a), world(b)])
			for copy in copies: linked.append_array([_world_in(copy, a), _world_in(copy, b)])
	for spot in Outline.spots(outline):
		if spot.fixed: continue
		var on: bool = [picked, _over].any(func(w): return w.has("at") and w.kind == spot.kind and Outline.near(w.at, spot.at))
		(lit if on else plain).append_array(_mark(spot.at, 5.0 if on else 3.5, spot.kind == "middle"))
	if axis != null:
		var line := _axis_line()
		var on: bool = picked.get("kind", "") == "axis" or _over.get("kind", "") == "axis"
		var a := _on_screen(line[0])
		var b := _on_screen(line[1])
		var long := a.distance_to(b) if a.is_finite() and b.is_finite() else 600.0
		(lit if on else plain).append_array(RevolveTool._dashes(world(line[0]), world(line[1]), clampi(int(long / RevolveTool.DASH_PX), 5, 199) | 1))
		for copy in copies:
			var wa := _world_in(copy, line[0])
			var wb := _world_in(copy, line[1])
			var ca: Dictionary = ctx.pick.project(wa)
			var cb: Dictionary = ctx.pick.project(wb)
			var clong: float = ca.screen.distance_to(cb.screen) if not ca.behind and not cb.behind else 600.0
			linked.append_array(RevolveTool._dashes(wa, wb, clampi(int(clong / RevolveTool.DASH_PX), 5, 199) | 1))
	if not _open_steps.is_empty():
		for g in Outline.closers(outline, axis):
			close.append_array(RevolveTool._dashes(world(g.a), world(g.b)))
			for copy in copies: linked.append_array(RevolveTool._dashes(_world_in(copy, g.a), _world_in(copy, g.b)))
		for joint in Outline.open_ends(outline): close.append_array(_mark(joint.at, 7.0, true))
	ctx.view.see_through_layers([[linked, Palette.LINKED], [plain, Palette.DRAWING_LINE], [lit, Palette.SELECTED_LINE], [close, Palette.TILT_HINGE]])
	if _drag.is_empty() or not _press.get("moved", false) or not Outline.open_ends(outline).is_empty():
		ctx.view.clear_preview()
		return
	var solid := {} if Outline.problem(outline, axis) != "" else Outline.solid(outline, drawing, axis, LIVE_STEPS)
	if solid.is_empty():
		ctx.view.clear_preview()
		return
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	for f in [drawing] + copies:
		var tf := _frame_of(f)
		tris.append_array(tf * solid.tris)
		edges.append_array(tf * solid.edges)
	ctx.view.preview(tris, "cut" if drawing.cut else "draft", edges, Palette.CUT_OUTLINE if drawing.cut else Palette.DRAFT_EDGE)


func _mark(p: Array, px: float, round_ := false) -> PackedVector3Array:
	"""A small square (an arc's middle, an open end: a ring) round a point, the same size on screen at any zoom."""
	var at := _on_screen(p)
	if not at.is_finite(): return PackedVector3Array()
	var beside: Dictionary = ctx.pick.ray(at + Vector2(px, 0))
	var here := world(p)
	var middle: Dictionary = ctx.pick.ray(at)
	var r: float = (beside.direction - middle.direction).length() * here.distance_to(middle.origin)
	var out := PackedVector3Array()
	var steps := 12 if round_ else 4
	for k in steps:
		for j in [k, k + 1]:
			var turn: float = TAU * (j + (0.0 if round_ else 0.5)) / steps
			out.append(here + (_vec(drawing.x) * cos(turn) + _vec(drawing.y) * sin(turn)) * r)
	return out
