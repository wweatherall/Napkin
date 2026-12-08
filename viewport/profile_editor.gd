extends PanelContainer
## The graph-paper profile editor (T293 section 3, I98, H362): a docked panel at the right where you draw the open curve of an
## edge profile (Profile cut / Profile add) from the reference face to the side face, in the unit square.
##
## The square is 20 mm (1 mm / 5 mm grid) or 1 in (1/16 / 1/4 grid) following the model's units; the profile itself is
## normalized, `{"line": [[x, y], [x, y]]}`, `{"arc": {c, r, a0, a1}}` or `{"spline": {"poles": [...]}}` from (1, 0), the top
## right corner on the reference face, to (0, 1), the bottom left corner on the side face; the edge is the top left corner (0, 0).
## Line (L), 2-Point Arc (A) and Curve (C, a B-spline by control points) feel like the 3D tools: click, click; Return or
## double-click ends a chain, Esc cancels it. Points snap to the grid, the square's edges and corners, the ends already drawn, the
## tangent of the last piece and the 45 degree line. Mirror 45 (M) draws the other half live. Save writes the user library
## (profile_library.gd), Use now also picks it for the tool. Entry points: open, handle_key, segments, save, use_now.

const Library := preload("res://profile_library.gd")
const Palette := preload("res://palette.gd")

const SNAP_PX := 9.0
const JOIN := 0.002                      # ends this close (in the unit square) are the same point
const MARGIN := Vector2(40, 44)
const TOOLS := [["line", "Line", "L"], ["arc", "2-Point Arc", "A"], ["curve", "Curve", "C"]]

var variant := "cut"                     # "cut" or "add"
var tool := "line"
var mirror := true
var strokes: Array = []                  # [{kind: line|arc|curve, pts: [Vector2]}]: what you drew, in the unit square
var pending: Array = []                  # the piece in progress: its points so far
var cursor := Vector2(-1, -1)            # the snapped pointer, in the unit square; (-1, -1) = none
var snap_kind := ""
var original := ""                       # the library profile being edited ("" = a new one)
var unit := "mm"
var colors: Callable                     # (light, dark) -> the theme's colour
var on_done: Callable                    # (name, used) after Save / Use now

var canvas: Control
var name_edit: LineEdit
var badge: Label
var note: Label
var _tool_buttons := {}
var _mirror_button: Button
var _title: Label
var _faces := {}
var _last_down := -1.0


func _init(color_fn: Callable) -> void:
	colors = color_fn
	name = "ProfileEditor"
	mouse_filter = Control.MOUSE_FILTER_STOP
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 6)
	add_child(col)
	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 15)
	col.add_child(_title)
	name_edit = LineEdit.new()
	name_edit.name = "ProfileName"
	name_edit.placeholder_text = "Name"
	name_edit.max_length = 40
	col.add_child(name_edit)
	var tools := HBoxContainer.new()
	tools.add_theme_constant_override("separation", 4)
	for t in TOOLS:
		var b := _button("%s (%s)" % [t[1], t[2]], func(): set_tool(t[0]), true)
		b.name = "Tool " + t[0]
		_tool_buttons[t[0]] = b
		tools.add_child(b)
	_mirror_button = _button("Mirror 45° (M)", func(): set_mirror(not mirror), true)
	_mirror_button.name = "Mirror"
	tools.add_child(_mirror_button)
	col.add_child(tools)
	canvas = _Canvas.new(self)
	canvas.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(canvas)
	badge = Label.new()
	badge.name = "Badge"
	col.add_child(badge)
	note = Label.new()
	note.name = "Note"
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	col.add_child(note)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 4)
	for spec in [["Undo", undo_stroke], ["Clear", clear], ["Save", save], ["Use now", use_now], ["Close", close]]:
		var b := _button(spec[0], spec[1], false)
		b.name = spec[0]
		row.add_child(b)
	col.add_child(row)
	hide()


func _button(text: String, fn: Callable, toggle: bool) -> Button:
	var b := Button.new()
	b.text = text
	b.toggle_mode = toggle
	b.focus_mode = Control.FOCUS_NONE
	if toggle: b.toggled.connect(func(_on): fn.call())
	else: b.pressed.connect(fn)
	return b


# ---------------------------------------------------------------- opening, closing

func open(for_variant: String, entry: Dictionary, done: Callable, display_unit := "mm") -> void:
	"""Start a new profile ({}) or edit a library one ({name, segments}); `done(name, used)` follows Save and Use now."""
	variant = for_variant
	unit = display_unit
	on_done = done
	strokes = []
	pending = []
	mirror = entry.is_empty()
	original = ""
	if not entry.is_empty():
		strokes = _strokes_of(entry.segments)
		original = str(entry.name) if entry.get("custom", true) else ""
		name_edit.text = original if original != "" else _free_name(str(entry.name) + " copy")
	else:
		name_edit.text = _free_name("My profile")
	_title.text = "%s profile — graph paper" % ("Cut" if variant == "cut" else "Added moulding")
	set_tool("line")
	_say("Click the top right corner (1, 0), draw to the bottom left corner (0, 1)." if strokes.is_empty() else "Editing %s." % name_edit.text, false)
	_sync()
	show()


func close() -> void:
	pending = []
	hide()


func _free_name(base: String) -> String:
	var n := base
	var i := 2
	while not Library.find(n).is_empty():
		n = "%s %d" % [base, i]
		i += 1
	return n


# ---------------------------------------------------------------- the model

func set_tool(id: String) -> void:
	tool = id
	pending = []
	_sync()


func set_mirror(on: bool) -> void:
	mirror = on
	_sync()


func clear() -> void:
	strokes = []
	pending = []
	_say("Cleared.", false)
	_sync()


func undo_stroke() -> void:
	if not pending.is_empty(): pending = []
	elif not strokes.is_empty(): strokes.pop_back()
	_sync()


static func _mirrored(p: Vector2) -> Vector2:
	return Vector2(p.y, p.x)


static func _r(v: float) -> float:
	return v         # no rounding: an arc's ends must meet to FreeCAD's tolerance (a 1e-8 gap makes the pipe unsound, probes/H362-drawn-ogee)


static func _arc_of(a: Vector2, m: Vector2, b: Vector2) -> Dictionary:
	"""The circle's arc from a through m to b as the worker's segment (degrees, counter-clockwise, a1 > a0); a line when the three are in a row."""
	var ax: float = a.x; var ay: float = a.y; var mx: float = m.x; var my: float = m.y; var bx: float = b.x; var by: float = b.y
	var d := 2.0 * (ax * (my - by) + mx * (by - ay) + bx * (ay - my))
	if absf(d) < 1e-9: return {"line": [[ax, ay], [bx, by]]}
	# plain floats throughout: Vector2 keeps single precision, and the ends of two arcs must meet to FreeCAD's tolerance
	var sa := ax * ax + ay * ay
	var sm := mx * mx + my * my
	var sb := bx * bx + by * by
	var cx := (sa * (my - by) + sm * (by - ay) + sb * (ay - my)) / d
	var cy := (sa * (bx - mx) + sm * (ax - bx) + sb * (mx - ax)) / d
	var a0 := rad_to_deg(atan2(ay - cy, ax - cx))
	var a1 := rad_to_deg(atan2(by - cy, bx - cx))
	var am := rad_to_deg(atan2(my - cy, mx - cx))
	var r := sqrt((ax - cx) * (ax - cx) + (ay - cy) * (ay - cy))
	var sweep := fposmod(a1 - a0, 360.0)
	if fposmod(am - a0, 360.0) < sweep:
		return {"arc": {"c": [cx, cy], "r": r, "a0": a0, "a1": a0 + sweep}}
	return {"arc": {"c": [cx, cy], "r": r, "a0": a1, "a1": a1 + 360.0 - sweep}}


static func _segment_of(s: Dictionary) -> Dictionary:
	var pts: Array = s.pts
	match s.kind:
		"line": return {"line": [[_r(pts[0].x), _r(pts[0].y)], [_r(pts[1].x), _r(pts[1].y)]]}
		"arc": return _arc_of(pts[0], pts[1], pts[2])
	return {"spline": {"poles": pts.map(func(p): return [_r(p.x), _r(p.y)])}}


func _flipped(s: Dictionary) -> Dictionary:
	return {"kind": s.kind, "pts": s.pts.map(_mirrored)}


static func _on_diagonal(s: Dictionary) -> bool:
	return s.pts.all(func(p): return absf(p.x - p.y) < 1e-6)


func segments() -> Array:
	"""What the editor would save: your pieces, then (Mirror 45 on) their reflections across the 45 degree line."""
	var out: Array = []
	for s in strokes:
		out.append(_segment_of(s))
		if mirror and not _on_diagonal(s): out.append(_segment_of(_flipped(s)))
	return out


static func _strokes_of(segs: Array) -> Array:
	var out: Array = []
	for s in segs:
		if s.has("line"):
			out.append({"kind": "line", "pts": [Vector2(s.line[0][0], s.line[0][1]), Vector2(s.line[1][0], s.line[1][1])]})
		elif s.has("arc"):
			var a: Dictionary = s.arc
			var c := Vector2(a.c[0], a.c[1])
			var at := func(deg: float) -> Vector2: return c + Vector2(cos(deg_to_rad(deg)), sin(deg_to_rad(deg))) * float(a.r)
			out.append({"kind": "arc", "pts": [at.call(float(a.a0)), at.call((float(a.a0) + float(a.a1)) / 2.0), at.call(float(a.a1))]})
		elif s.has("spline"):
			out.append({"kind": "curve", "pts": s.spline.poles.map(func(q): return Vector2(q[0], q[1]))})
	return out


static func _ends(seg: Dictionary) -> Array:
	if seg.has("line"): return [Vector2(seg.line[0][0], seg.line[0][1]), Vector2(seg.line[1][0], seg.line[1][1])]
	if seg.has("arc"):
		var a: Dictionary = seg.arc
		var c := Vector2(a.c[0], a.c[1])
		return [c + Vector2(cos(deg_to_rad(float(a.a0))), sin(deg_to_rad(float(a.a0)))) * float(a.r),
			c + Vector2(cos(deg_to_rad(float(a.a1))), sin(deg_to_rad(float(a.a1)))) * float(a.r)]
	var poles: Array = seg.spline.poles
	return [Vector2(poles[0][0], poles[0][1]), Vector2(poles[-1][0], poles[-1][1])]


static func problem(segs: Array) -> String:
	"""Why these segments can't be a profile (G10), or "" when they run, joined end to end, from (1, 0) to (0, 1) inside the square."""
	if segs.is_empty(): return "Draw the curve first: from the top right corner (1, 0) to the bottom left corner (0, 1)"
	var left := segs.duplicate()
	var at := Vector2(1, 0)
	var first := true
	while not left.is_empty():
		var found := -1
		var other := Vector2.ZERO
		for i in left.size():
			var e := _ends(left[i])
			if e[0].distance_to(at) < JOIN: found = i; other = e[1]; break
			if e[1].distance_to(at) < JOIN: found = i; other = e[0]; break
		if found < 0:
			if first: return "The curve has to start at the top right corner (1, 0), where the reference face meets the square's edge"
			return "The curve has a gap near (%.2f, %.2f): join the pieces end to end (with Mirror 45° on, end the half you draw on the 45° line)" % [at.x, at.y]
		left.remove_at(found)
		at = other
		first = false
	if at.distance_to(Vector2(0, 1)) > JOIN:
		return "The curve has to end at the bottom left corner (0, 1) on the side face; it stops at (%.2f, %.2f)" % [at.x, at.y]
	for p in Library.points(segs):
		if p.x < -JOIN or p.x > 1.0 + JOIN or p.y < -JOIN or p.y > 1.0 + JOIN:
			return "The curve leaves the square near (%.2f, %.2f): keep the profile inside it" % [p.x, p.y]
	return ""


func problem_now() -> String:
	return problem(segments())


func badge_text() -> String:
	if problem_now() != "": return "Draw from the top right corner to the bottom left"
	return "Symmetric ✓ (fits either face)" if Library.symmetric(segments()) else "Asymmetric — rides the reference face"


# ---------------------------------------------------------------- saving

func save() -> String:
	"""Write the profile to the user library under the name box's name. Returns the saved name, or "" with the reason in the note."""
	var why := problem_now()
	var nm := name_edit.text.strip_edges()
	if why == "": why = _name_problem(nm)
	if why != "":
		_say(why, true)
		return ""
	var list := Library.user_profiles()
	var segs := segments()
	var at := -1
	for i in list.size():
		if str(list[i].name).to_lower() == (original if original != "" else nm).to_lower(): at = i
	if at >= 0: list[at] = {"name": nm, "segments": segs}
	else: list.append({"name": nm, "segments": segs})
	if not Library.save_user(list):
		_say("Couldn't write the profile library (%s)" % Library.path(), true)
		return ""
	original = nm
	_say("Saved “%s” in your profiles." % nm, false)
	if on_done.is_valid(): on_done.call(nm, false)
	return nm


func _name_problem(nm: String) -> String:
	if nm == "": return "Give the profile a name first"
	if Library.presets.has(nm.to_lower()): return "“%s” is one of the presets: choose another name" % nm
	var same := Library.find(nm)
	if not same.is_empty() and nm.to_lower() != original.to_lower(): return "You already have a profile called “%s”: choose another name" % nm
	return ""


func use_now() -> void:
	var nm := save()
	if nm == "": return
	if on_done.is_valid(): on_done.call(nm, true)
	close()


func _say(text: String, bad: bool) -> void:
	note.text = text
	note.add_theme_color_override("font_color", colors.call(Color(0.8, 0.1, 0.1), Color(1.0, 0.45, 0.4)) if bad else colors.call(Color(0.3, 0.3, 0.33), Color(0.75, 0.75, 0.78)))


func _sync() -> void:
	for id in _tool_buttons: _tool_buttons[id].set_pressed_no_signal(id == tool)
	_mirror_button.set_pressed_no_signal(mirror)
	badge.text = badge_text()
	if canvas != null: canvas.queue_redraw()


# ---------------------------------------------------------------- the grid and the snaps

func grid_steps() -> Vector2:
	"""The minor and major grid pitch in the unit square: 1 mm and 5 mm of 20 mm, or 1/16 and 1/4 of 1 in."""
	return Vector2(0.0625, 0.25) if unit == "in" else Vector2(0.05, 0.25)


func end_tangent() -> Vector2:
	"""The direction the piece just drawn was heading as it ended at the point the next one starts from; ZERO when there isn't one."""
	if not pending.is_empty() or strokes.is_empty(): return Vector2.ZERO
	var s: Dictionary = strokes[-1]
	var p: Array = s.pts
	match s.kind:
		"line": return (p[1] - p[0]).normalized()
		"curve": return (p[-1] - p[-2]).normalized()
	var seg := _segment_of(s)
	if seg.has("line"): return (p[2] - p[0]).normalized()
	var c := Vector2(seg.arc.c[0], seg.arc.c[1])
	var turn: float = (p[1] - p[0]).cross(p[2] - p[1])
	var radial: Vector2 = p[2] - c
	return (Vector2(-radial.y, radial.x) * (1.0 if turn > 0.0 else -1.0)).normalized()


func snap(u: Vector2, radius: float) -> Dictionary:
	"""The snapped point and what it snapped to: {p, kind}. Ends already drawn, then the grid, the tangent of the last piece,
	the 45 degree line, the square's edges (clamped inside it)."""
	var p := Vector2(clampf(u.x, 0.0, 1.0), clampf(u.y, 0.0, 1.0))
	for s in strokes:
		for q in [s.pts[0], s.pts[-1]]:
			if q.distance_to(p) < radius: return {"p": q, "kind": "endpoint"}
			if mirror and _mirrored(q).distance_to(p) < radius: return {"p": _mirrored(q), "kind": "endpoint"}
	var step := grid_steps().x
	var g := Vector2(snappedf(p.x, step), snappedf(p.y, step))
	if g.distance_to(p) < radius: return {"p": Vector2(clampf(g.x, 0.0, 1.0), clampf(g.y, 0.0, 1.0)), "kind": "corner" if _is_corner(g) else "grid"}
	var t := end_tangent()
	if t != Vector2.ZERO and strokes.size() > 0:
		var from: Vector2 = strokes[-1].pts[-1]
		var along := (p - from).dot(t)
		var q := from + t * along
		if along > 0.0 and q.distance_to(p) < radius: return {"p": _inside(q), "kind": "tangent"}
	var d := (p.x + p.y) / 2.0
	if Vector2(d, d).distance_to(p) < radius: return {"p": Vector2(d, d), "kind": "45° line"}
	if p.x < radius: return {"p": Vector2(0, p.y), "kind": "edge"}
	if p.y < radius: return {"p": Vector2(p.x, 0), "kind": "edge"}
	if p.x > 1.0 - radius: return {"p": Vector2(1, p.y), "kind": "edge"}
	if p.y > 1.0 - radius: return {"p": Vector2(p.x, 1), "kind": "edge"}
	return {"p": p, "kind": ""}


static func _is_corner(g: Vector2) -> bool:
	return (g.x < 1e-6 or absf(g.x - 1.0) < 1e-6) and (g.y < 1e-6 or absf(g.y - 1.0) < 1e-6)


static func _inside(p: Vector2) -> Vector2:
	return Vector2(clampf(p.x, 0.0, 1.0), clampf(p.y, 0.0, 1.0))


# ---------------------------------------------------------------- drawing gestures

func hover(u: Vector2) -> void:
	"""The pointer at `u` (unit square coordinates): the snap shows, the piece in progress follows."""
	var r: float = SNAP_PX / maxf(canvas.side(), 1.0)
	var s := snap(u, r)
	cursor = s.p
	snap_kind = s.kind
	canvas.queue_redraw()


func press(u: Vector2) -> void:
	"""A click at `u`: Line and Arc add their points and finish a piece at 2 and 3; Curve collects poles until Return."""
	hover(u)
	var p := cursor
	if not pending.is_empty() and tool != "curve" and p.distance_to(pending[-1]) < 1e-6: return      # the same point twice
	pending.append(p)
	match tool:
		"line":
			if pending.size() == 2:
				strokes.append({"kind": "line", "pts": pending.duplicate()})
				pending = [p]                          # the chain goes on from here
		"arc":
			if pending.size() == 3:
				strokes.append({"kind": "arc", "pts": [pending[0], pending[2], pending[1]]})    # start, then the point it bulges through, then the end
				pending = []
	_say("", false)
	_sync()


func finish() -> void:
	"""Return or a double-click: ends the chain; a Curve needs four poles."""
	if tool == "curve" and not pending.is_empty():
		if pending.size() < 4:
			_say("A curve needs at least 4 control points: click %d more, or Esc to drop it" % (4 - pending.size()), true)
			return
		strokes.append({"kind": "curve", "pts": pending.duplicate()})
	pending = []
	_sync()


func cancel() -> void:
	pending = []
	_sync()


func handle_key(e: InputEvent) -> bool:
	"""Keys while the editor is open (before the 3D tools see them); true when it took the key. A text box with focus keeps its own keys."""
	if not visible or not (e is InputEventKey) or not e.pressed or e.echo: return false
	if get_viewport() != null and get_viewport().gui_get_focus_owner() is LineEdit: return false
	if e.meta_pressed or e.ctrl_pressed:
		if e.keycode == KEY_Z: undo_stroke(); return true
		return false
	match e.keycode:
		KEY_L: set_tool("line")
		KEY_A: set_tool("arc")
		KEY_C: set_tool("curve")
		KEY_M: set_mirror(not mirror)
		KEY_ENTER, KEY_KP_ENTER: finish()
		KEY_ESCAPE:
			if pending.is_empty(): close()
			else: cancel()
		_: return false
	return true


# ---------------------------------------------------------------- the paper

class _Canvas extends Control:
	var ed

	func _init(editor) -> void:
		ed = editor
		name = "Paper"
		custom_minimum_size = Vector2(340, 340)
		mouse_filter = Control.MOUSE_FILTER_STOP

	func side() -> float:
		return minf(size.x - ed.MARGIN.x - 16.0, size.y - ed.MARGIN.y - 16.0)

	func origin() -> Vector2:
		return Vector2(ed.MARGIN.x, ed.MARGIN.y)

	func to_px(u: Vector2) -> Vector2:
		return origin() + u * side()

	func to_unit(px: Vector2) -> Vector2:
		return (px - origin()) / maxf(side(), 1.0)

	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseMotion:
			ed.hover(to_unit(e.position))
		elif e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
			if e.double_click: ed.finish()
			else: ed.press(to_unit(e.position))
			accept_event()
		elif e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_RIGHT and e.pressed:
			ed.cancel()
			accept_event()

	func _draw() -> void:
		if ed == null or side() < 20.0: return
		var s := side()
		var c: Callable = ed.colors
		var paper: Color = c.call(Color(0.95, 0.9, 0.78), Color(0.36, 0.30, 0.22))
		var ink: Color = c.call(Color(0.2, 0.2, 0.22), Color(0.88, 0.88, 0.9))
		var faint: Color = c.call(Color(0.6, 0.52, 0.4, 0.45), Color(0.8, 0.72, 0.6, 0.30))
		var major: Color = c.call(Color(0.5, 0.42, 0.3, 0.8), Color(0.85, 0.78, 0.66, 0.55))
		var accent: Color = c.call(Color(0.5, 0.3, 0.85), Color(0.72, 0.58, 1.0)) if ed.variant == "cut" else c.call(Color(0.85, 0.5, 0.0), Color(1.0, 0.7, 0.2))
		var font := ThemeDB.fallback_font
		draw_rect(Rect2(origin(), Vector2(s, s)), paper)
		var steps: Vector2 = ed.grid_steps()
		for kind in 2:
			var step: float = steps[kind]
			var n := int(roundf(1.0 / step))
			for i in range(0, n + 1):
				var v := i * step
				var col: Color = major if kind == 1 else faint
				draw_line(to_px(Vector2(v, 0)), to_px(Vector2(v, 1)), col, 1.0 if kind == 0 else 1.4)
				draw_line(to_px(Vector2(0, v)), to_px(Vector2(1, v)), col, 1.0 if kind == 0 else 1.4)
		# the shaded material: what the router takes (or the moulding adds), between the curve and the corner
		var segs: Array = ed.segments()
		var curve: PackedVector2Array = Library.points(segs)
		if curve.size() >= 3:
			var closed := PackedVector2Array([Vector2(0, 0)])
			closed.append_array(curve)
			if not Geometry2D.triangulate_polygon(closed).is_empty():
				var px := PackedVector2Array()
				for p in closed: px.append(to_px(p))
				draw_colored_polygon(px, Color(accent.r, accent.g, accent.b, 0.30))
		# the 45 degree line and the square
		if ed.mirror: draw_dashed_line(to_px(Vector2(0, 0)), to_px(Vector2(1, 1)), ink.lerp(paper, 0.5), 1.2, 5.0)
		draw_rect(Rect2(origin(), Vector2(s, s)), ink, false, 1.6)
		draw_line(to_px(Vector2(0, 0)), to_px(Vector2(1, 0)), accent, 3.0)
		draw_line(to_px(Vector2(0, 0)), to_px(Vector2(0, 1)), ink, 3.0)
		draw_circle(to_px(Vector2(0, 0)), 5.0, ink)
		var wall := "Wall face" if ed.variant == "add" else "Side face"
		draw_string(font, origin() + Vector2(0, -8), "Reference face" + (" (router base)" if ed.variant == "cut" else ""), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, ink)
		draw_string(font, origin() + Vector2(-34, s * 0.5), wall.split(" ")[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, ink)
		draw_string(font, origin() + Vector2(-34, s * 0.5 + 13), "face", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, ink)
		draw_string(font, origin() + Vector2(-36, -8), "Edge", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, ink)
		draw_string(font, origin() + Vector2(0, s + 16), "1 in square, 1/16 and 1/4 grid" if ed.unit == "in" else "20 mm square, 1 mm and 5 mm grid", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, ink.lerp(paper, 0.4))
		# the pieces
		for seg in segs:
			var pts: PackedVector2Array = Library.points([seg])
			var px2 := PackedVector2Array()
			for p in pts: px2.append(to_px(p))
			if px2.size() >= 2: draw_polyline(px2, accent, 2.4, true)
		for st in ed.strokes:
			if st.kind == "curve":
				for p in st.pts: draw_rect(Rect2(to_px(p) - Vector2(3, 3), Vector2(6, 6)), ink, false, 1.2)
		for st in ed.strokes:
			for q in [st.pts[0], st.pts[-1]]: draw_circle(to_px(q), 3.0, ink)
		# the piece in progress, and the snap
		var cur: Vector2 = ed.cursor
		if not ed.pending.is_empty() and cur.x >= 0.0:
			var pts: Array = ed.pending.duplicate()
			pts.append(cur)
			var preview: Array = []
			match ed.tool:
				"line": preview = [{"kind": "line", "pts": [pts[-2], pts[-1]]}]
				"arc":
					if pts.size() == 3: preview = [{"kind": "arc", "pts": [pts[0], pts[2], pts[1]]}]
					else: preview = [{"kind": "line", "pts": [pts[0], pts[1]]}]
				"curve":
					for i in pts.size() - 1: draw_dashed_line(to_px(pts[i]), to_px(pts[i + 1]), ink.lerp(paper, 0.4), 1.0, 4.0)
					if pts.size() >= 4: preview = [{"kind": "curve", "pts": pts}]
			for st in preview:
				var variants: Array = [st]
				if ed.mirror and not ed._on_diagonal(st): variants.append(ed._flipped(st))
				for v in variants:
					var px3 := PackedVector2Array()
					for p in Library.points([ed._segment_of(v)]): px3.append(to_px(p))
					if px3.size() >= 2: draw_polyline(px3, accent.lerp(paper, 0.35), 1.8, true)
			for p in ed.pending: draw_circle(to_px(p), 3.5, accent)
		if cur.x >= 0.0:
			draw_arc(to_px(cur), 6.0, 0.0, TAU, 20, ink, 1.4)
			if ed.snap_kind != "": draw_string(font, to_px(cur) + Vector2(9, -7), ed.snap_kind, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, ink)
