extends "res://tools/tool.gd"
## Fillet (F, T108, I94): FreeCAD's own fillet, exact and editable. Started with edges, faces or boards selected, it
## takes them all into its list at once; with nothing selected, clicks add an edge, or the face under the cursor
## (double-click: the whole board), one labelled row each in the list at the top of the view ("Edge of Board 3",
## "Top face of Board 3", "Board 3 (12 edges)"). A second click on a listed pick takes it out again, as its row's
## remove button does. Hovering a row draws its edges amber, through whatever is in front (`view.see_through`).
## Type a radius and Return: one `fillet` op listing every edge (a face or board is expanded to its edges here).
## An edge the radius won't fit (wider than the face beside it, or half that when the edge opposite is listed too)
## is left out and the status line says which and why (I71's way); none fits: nothing is made, saying why. FreeCAD is
## the judge: what it refuses comes back as a rejection. The draft shows at once (G01): straight convex edges
## rounded in the board's mesh; FreeCAD's answer replaces it with the wave.
## Chamfer (H356, I98) is the tool's second variant (the toolbar arrow, or F again): the same picks, and a typed
## `6` (equal distance), `6,10` (two distances) or `6,30°` (a distance and an angle; `6,30d` and `6,30deg` work too).
## The first distance is measured on the edge's reference face (the upper one: the larger outward z, then y, then
## x, as the worker works it out); Tab flips it to the other face, said in the hint. One `chamfer` op; the draft
## (straight convex edges at a right angle) is a flat bevel cut like the fillet's rounded strip.
## Context-only (A40). Entry points: Tool event methods, rows (tests), remove_row, hover_row.

const TOOL := {"id": "fillet", "label": "Fillet", "tip": "Fillet (F)", "key": KEY_F, "order": 42}   # the toolbar, the Tools menu and the key (tool_registry.gd)

const VARIANTS := [
	{"id": "fillet", "label": "Fillet", "keys": "F", "icon": "fillet"},
	{"id": "chamfer", "label": "Chamfer", "keys": "F, F", "icon": "chamfer"},
]   # T290, H356: the toolbar arrow and the Tools submenu

const AMBER := Color(0.95, 0.6, 0.05)
const BLUE := Color(0.1, 0.45, 1.0)
const ARC_STEPS := 4          # facets in a draft rounding: each one draws a line until FreeCAD's mesh replaces it
const CURVE_DEG := 30.0         # feature pieces meeting at under this angle (and over 0.5°) are one curved edge

var chamfer := false            # the Chamfer variant (kept between tools, like Push/Pull's)
var flip := false               # Tab: the first distance on the edge's other face (this pick list only)
var rows: Array = []            # {label, kind: "edge"|"face"|"board", key, edges: [{body, a, b}]}
var state: Dictionary:          # what the measurements box compares while a length waits for FreeCAD
	get: return {"rows": rows.map(func(r): return r.key), "chamfer": chamfer, "flip": flip}
var _hover := -1


func hint() -> String:
	if chamfer:
		return "Chamfer: click edges or faces to list them (double-click: the whole board), type a distance (6), two (6,10) or a distance and angle (6,30°) and Return. First distance on the %s face; Tab for the %s. Esc clears the list" % [
			"lower" if flip else "upper", "upper" if flip else "lower"]
	return "Fillet: click edges or faces to list them (double-click: the whole board), type a radius and Return. Esc clears the list"


func vcb_label() -> String:
	return "Distance" if chamfer else "Radius"


func variant() -> String:
	return "chamfer" if chamfer else "fillet"


func set_variant(id: String) -> void:
	chamfer = id == "chamfer"
	flip = false
	if ctx == null: return
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func toolbar_hint() -> String:
	return "F = %s" % ("Fillet" if chamfer else "Chamfer")


func accepts_pair() -> bool:
	return chamfer


func accepts(ch: String) -> bool:
	"""Chamfer's angle takes a degree sign after the number (6,30°)."""
	return super.accepts(ch) or (chamfer and ch == "°" and ctx.ui.typed_text().contains(","))


func key(e: InputEventKey) -> bool:
	"""F again switches Fillet and Chamfer; Tab (Chamfer) puts the first distance on the other face."""
	if e.ctrl_pressed or e.meta_pressed or e.alt_pressed or not ctx.ui.typed_text().is_empty(): return false
	if e.keycode == KEY_F:
		set_variant("fillet" if chamfer else "chamfer")
		return true
	if e.keycode == KEY_TAB and chamfer:
		flip = not flip
		ctx.ui.refresh_hint()
		return true
	return false


func busy() -> bool:
	return not rows.is_empty()


func reset() -> void:
	var had := not rows.is_empty()
	rows = []
	flip = false
	_hover = -1
	if ctx == null: return
	ctx.view.clear_see_through()
	ctx.view.clear_dashed()
	ctx.view.clear_preview()
	if ctx.ui.tool_active("fillet") and not had: _take_selection()
	_show_rows()


func shortcut_started(_screen: Vector2, _over_view: bool) -> void:
	if rows.is_empty(): _take_selection()
	_show_rows()


# ---------------- the list ----------------

func _take_selection() -> void:
	"""Started with a selection (I94): every edge, face and board in it becomes a row, and the selection clears."""
	var taken := false
	for e in ctx.selection.edges():
		_add(_edge_row(e)); taken = true
	for f in ctx.selection.faces():
		_add(_face_row(f)); taken = true
	for id in ctx.selection.ids():
		if ctx.model.has_body(id) and not ctx.selection.is_hidden(id):
			_add(_board_row(id)); taken = true
	if taken: ctx.selection.set_ids([])


func _edge_row(e: Dictionary) -> Dictionary:
	var a: Vector3 = e.a
	var b: Vector3 = e.b
	return {"label": "Edge of %s" % ctx.model.board_name(e.body), "kind": "edge",
		"key": e.body + ":" + str(Geo.edge_key(a, b)), "edges": [{"body": e.body, "a": a, "b": b}]}


func _face_row(f: Dictionary) -> Dictionary:
	var segs := ctx.model.face_edges(f)
	return {"label": "%s of %s" % [_face_name(f.normal), ctx.model.board_name(f.body)], "kind": "face",
		"key": "%s:%s" % [f.body, _face_key(f)], "edges": _refs(f.body, segs)}


func _board_row(id: String) -> Dictionary:
	var segs := ctx.model.edges(id)
	var n := _chains(segs).size()
	return {"label": "%s (%d edge%s)" % [ctx.model.board_name(id), n, "" if n == 1 else "s"], "kind": "board",
		"key": id, "edges": _refs(id, segs)}


func _face_key(f: Dictionary) -> String:
	var tris := ctx.model.face_triangles(f)
	return str(Geo.arr3(Vector3(f.normal).snapped(Vector3.ONE * 0.001))) + str(tris.size()) + (str(Geo.arr3(tris[0].snapped(Vector3.ONE * 0.01))) if tris.size() > 0 else "")


static func _face_name(n: Vector3) -> String:
	if n.z > 0.99: return "Top face"
	if n.z < -0.99: return "Bottom face"
	if n.y < -0.99: return "Front face"
	if n.y > 0.99: return "Back face"
	if n.x < -0.99: return "Left face"
	if n.x > 0.99: return "Right face"
	return "Face"


static func _refs(body: String, segs: PackedVector3Array) -> Array:
	var out := []
	for i in range(0, segs.size(), 2):
		out.append({"body": body, "a": segs[i], "b": segs[i + 1]})
	return out


func _add(row: Dictionary) -> int:
	"""Add a row; a pick already listed is taken out instead (clicking it again). The new row's index, or -1."""
	for i in rows.size():
		if rows[i].key == row.key:
			rows.remove_at(i)
			return -1
	if row.edges.is_empty(): return -1
	rows.append(row)
	return rows.size() - 1


func remove_row(i: int) -> void:
	"""The row's remove button."""
	if i < 0 or i >= rows.size(): return
	rows.remove_at(i)
	_hover = -1
	ctx.view.clear_see_through()
	_show_rows()


func hover_row(i: int) -> void:
	"""The pointer is over row i (-1: over none): its edges amber, seen through whatever is in front."""
	_hover = i
	ctx.view.see_through(_segments(rows[i].edges) if i >= 0 and i < rows.size() else PackedVector3Array(), AMBER)


func _show_rows() -> void:
	ctx.ui.pick_list(rows.map(func(r): return r.label), hover_row, remove_row)
	var all := PackedVector3Array()
	for r in rows: all.append_array(_segments(r.edges))
	if all.is_empty(): ctx.view.clear_dashed()
	else: ctx.view.dashed(all, BLUE)
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_hint()


static func _segments(edges: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	for e in edges: out.append_array([e.a, e.b])
	return out


# ---------------- picking ----------------

func _pick(screen: Vector2) -> Dictionary:
	"""What a click here adds: {"edge": ref} or {"face": ref} (and the board), or {}."""
	var hit := ctx.pick.hit_board(screen)
	var body: String = hit.get("body", "")
	if body == "" or not ctx.selection.in_context(body) or ctx.selection.is_hidden(body) or not ctx.model.has_body(body):
		return {}
	var edge := ctx.pick.board_edge(screen, body)
	if not edge.is_empty(): return {"edge": edge, "body": body}
	var face := ctx.model.face_at(body, hit.normal, hit.point)
	return {"face": face, "body": body} if not face.is_empty() else {}


func mouse_moved(screen: Vector2) -> void:
	var p := _pick(screen)
	if p.has("edge"):
		ctx.view.preview(PackedVector3Array(), "hover", PackedVector3Array([p.edge.a, p.edge.b]), BLUE)
	elif p.has("face"):
		ctx.view.preview(ctx.model.face_triangles(p.face), "hover")
	else:
		ctx.view.clear_preview()


var _last_added := -1


func click(screen: Vector2) -> void:
	var p := _pick(screen)
	_last_added = -1
	if p.has("edge"): _last_added = _add(_edge_row(p.edge))
	elif p.has("face"): _last_added = _add(_face_row(p.face))
	else: return
	ctx.ui.clear_rejection()
	_show_rows()


func double_click(screen: Vector2) -> void:
	"""The whole board: the row the first click added gives way to the board's."""
	var p := _pick(screen)
	if p.is_empty(): return
	if _last_added >= 0 and _last_added < rows.size(): rows.remove_at(_last_added)
	_last_added = -1
	var board := _board_row(p.body)
	for i in rows.size():
		if rows[i].key == board.key:
			_show_rows()
			return
	_add(board)
	_show_rows()


# ---------------- the fillet ----------------

func _parse(txt: String) -> Dictionary:
	"""What was typed, lengths already in mm: {size} for Fillet's radius or Chamfer's equal distance; Chamfer's
	"a,b" is {size, size2} and "a,30d" {size, angle} (measure_box.gd sends the angle as degrees and a `d`)."""
	var parts := txt.split(",")
	var out := {"size": float(parts[0])}
	if chamfer and parts.size() == 2:
		if parts[1].ends_with("d"): out["angle"] = float(parts[1].trim_suffix("d"))
		else: out["size2"] = float(parts[1])
	return out


func typed(txt: String) -> void:
	var name := "Chamfer" if chamfer else "Fillet"
	var spec := _parse(txt)
	var r: float = spec.size
	if rows.is_empty():
		ctx.ui.show_rejection("%s: pick edges, faces or boards to %s first" % [name, "chamfer" if chamfer else "round"])
		return
	if not (r > 0.0) or (spec.has("size2") and not (spec.size2 > 0.0)):
		ctx.ui.show_rejection("%s: the %s must be more than zero" % [name, "distance" if chamfer else "radius"])
		return
	if spec.has("angle") and not (spec.angle > 0.0 and spec.angle < 90.0):
		ctx.ui.show_rejection("Chamfer: the angle must be between 0 and 90 degrees")
		return
	var edges := _unique_edges()
	var fits := []
	var left_out := {}          # [board, room] -> edges left out
	for e in edges:
		var room := _too_big(e, spec, edges)
		if room < 0.0:
			fits.append(e)
			continue
		var key := [e.body, snappedf(room, 0.001)]
		left_out[key] = left_out.get(key, 0) + 1
	var notes := []
	for key in left_out:
		var n: int = left_out[key]
		notes.append("%s won't fit %d edge%s of %s: the face beside %s only %s across" % [ctx.ui.format_length(r), n,
			"" if n == 1 else "s", ctx.model.board_name(key[0]), "it is" if n == 1 else "them is", ctx.ui.format_length(key[1])])
	if fits.is_empty():
		ctx.ui.show_rejection("%s: nothing %s. %s" % [name, "chamfered" if chamfer else "rounded", "; ".join(notes)])
		return
	var targets := fits.map(func(e): return {"body": e.body, "a": Geo.arr3(e.a), "b": Geo.arr3(e.b)})
	var op: Dictionary
	if chamfer:
		var body := {"type": "chamfer", "targets": targets, "size": r}
		if spec.has("size2"): body.merge({"kind": "distances", "size2": spec.size2})
		if spec.has("angle"): body.merge({"kind": "angle", "size2": spec.angle})
		if flip: body["flip"] = true
		op = ctx.document.append(body)
	else:
		op = ctx.document.append({"type": "fillet", "targets": targets, "radius": r})
	if op.is_empty(): return
	_present(op, fits, spec)
	reset()
	if not notes.is_empty():
		ctx.ui.show_status("%s: left out what won't fit. %s" % [name, "; ".join(notes)])
	ctx.document.sync()


func _unique_edges() -> Array:
	var seen := {}
	var out := []
	for row in rows:
		for e in row.edges:
			var key: String = e.body + ":" + str(Geo.edge_key(e.a, e.b))
			if seen.has(key): continue
			seen[key] = true
			out.append(e)
	return out


func _edge_info(e: Dictionary) -> Dictionary:
	"""A straight edge between two planar faces: {along, length, faces: [{normal (outward), into (in the face,
	away from the edge), width (how far the face reaches across)}]}; {} for a piece of a curve or an odd edge."""
	var a: Vector3 = e.a
	var b: Vector3 = e.b
	var length := a.distance_to(b)
	if length < 1e-6 or _is_curve_piece(e): return {}
	var along := (b - a) / length
	var faces := []
	for f in ctx.model.adjacent_faces({"body": e.body, "a": a, "b": b}):
		var tris := ctx.model.face_triangles(f)
		if tris.is_empty(): continue
		var n: Vector3 = Vector3(f.normal).normalized()
		if absf(n.dot(along)) > 0.01: continue
		var across := n.cross(along).normalized()
		var lo := INF
		var hi := -INF
		var centre := Vector3.ZERO
		for p in tris:
			var d := (p - a).dot(across)
			lo = minf(lo, d); hi = maxf(hi, d)
			centre += p
		centre /= tris.size()
		if (centre - a).dot(across) < 0.0: across = -across
		faces.append({"normal": n, "into": across, "width": hi - lo, "tris": tris})
	if faces.size() != 2: return {}
	var body_tris := ctx.model.triangles(e.body)
	var mid := (a + b) * 0.5
	for f in faces:          # outward: just off the face, beside the edge, is outside the board
		var probe: Vector3 = mid + f.into * minf(f.width * 0.5, 1.0) + f.normal * 0.05
		if _inside(body_tris, probe): f.normal = -f.normal
	return {"along": along, "length": length, "faces": faces}


func _setback(info: Dictionary, r: float) -> float:
	"""How far along each face the rounding reaches: r × tan(half the turn between the faces)."""
	var turn := acos(clampf(info.faces[0].normal.dot(info.faces[1].normal), -1.0, 1.0))
	return r * tan(turn * 0.5)


func _setbacks(info: Dictionary, spec: Dictionary) -> Array:
	"""How far along each of the edge's two faces (in `info.faces` order) the cut reaches: a fillet's setback on both;
	a chamfer's first distance on the reference face (flipped by Tab), the other distance or the angle's on the other."""
	if not chamfer:
		var s := _setback(info, spec.size)
		return [s, s]
	var first_is_0 := _reference_is_first(info.faces[0].normal, info.faces[1].normal) != flip
	var other: float = spec.size
	if spec.has("size2"): other = spec.size2
	elif spec.has("angle"):
		var theta := deg_to_rad(spec.angle)
		var turn := acos(clampf(info.faces[0].normal.dot(info.faces[1].normal), -1.0, 1.0))
		other = spec.size * sin(theta) / sin(PI - turn + theta)         # the triangle's law of sines
	return [spec.size, other] if first_is_0 else [other, spec.size]


static func _reference_is_first(n0: Vector3, n1: Vector3) -> bool:
	"""Whether face 0 is the reference face: the larger outward normal by z, then y, then x (the worker's rule)."""
	for k in [2, 1, 0]:
		if absf(n0[k] - n1[k]) > 1e-6: return n0[k] > n1[k]
	return true


func _convex(info: Dictionary) -> bool:
	return info.faces[0].into.dot(info.faces[1].normal) < 0.0


static func _inside(tris: PackedVector3Array, p: Vector3) -> bool:
	"""Inside the closed mesh: a skew ray from p crosses it an odd number of times."""
	var ray := Vector3(0.5772, 0.6131, 0.5397).normalized()
	var hits := 0
	for i in range(0, tris.size(), 3):
		if Geometry3D.ray_intersects_triangle(p, ray, tris[i], tris[i + 1], tris[i + 2]) != null: hits += 1
	return hits % 2 == 1


func _too_big(e: Dictionary, spec: Dictionary, all: Array) -> float:
	"""The room the radius doesn't fit in on this edge (mm), or -1 when it fits (or only FreeCAD can tell): the
	narrower face beside it, halved when the edge across that face is being rounded too."""
	var info := _edge_info(e)
	if info.is_empty(): return -1.0
	var ss := _setbacks(info, spec)
	for fi in 2:
		var f: Dictionary = info.faces[fi]
		var room: float = f.width
		for other in all:
			if other == e or other.body != e.body: continue
			var oa: Vector3 = other.a
			var od := (Vector3(other.b) - oa).normalized()
			if absf(od.dot(info.along)) < 0.999: continue
			if absf((oa - Vector3(e.a)).dot(f.normal)) < 0.01 and absf((oa - Vector3(e.a)).dot(f.into) - f.width) < 0.01:
				room = f.width * 0.5
		if ss[fi] >= room - 1e-6: return room
	return -1.0


func _is_curve_piece(e: Dictionary) -> bool:
	var segs := ctx.model.edges(e.body)
	var a: Vector3 = e.a
	var b: Vector3 = e.b
	var d := (b - a).normalized()
	for i in range(0, segs.size(), 2):
		var p := segs[i]
		var q := segs[i + 1]
		if Geo.edge_key(p, q) == Geo.edge_key(a, b): continue
		if p.distance_to(a) < 0.01 or p.distance_to(b) < 0.01 or q.distance_to(a) < 0.01 or q.distance_to(b) < 0.01:
			var angle := rad_to_deg(acos(clampf(absf((q - p).normalized().dot(d)), -1.0, 1.0)))
			if angle > 0.5 and angle < CURVE_DEG: return true
	return false


static func _chains(segs: PackedVector3Array) -> Array:
	"""Feature pieces grouped into edges: pieces meeting end to end at a shallow angle are one curve."""
	var n := segs.size() / 2
	var parent := range(n)
	var find := func(i: int, f) -> int:
		while parent[i] != i: i = parent[i]
		return i
	for i in n:
		for j in range(i + 1, n):
			var shared := false
			for p in [segs[2 * i], segs[2 * i + 1]]:
				for q in [segs[2 * j], segs[2 * j + 1]]:
					if p.distance_to(q) < 0.01: shared = true
			if not shared: continue
			var di := (segs[2 * i + 1] - segs[2 * i]).normalized()
			var dj := (segs[2 * j + 1] - segs[2 * j]).normalized()
			var angle := rad_to_deg(acos(clampf(absf(di.dot(dj)), 0.0, 1.0)))
			if angle > 0.5 and angle < CURVE_DEG:
				parent[find.call(i, find)] = find.call(j, find)
	var roots := {}
	for i in n: roots[find.call(i, find)] = true
	return roots.keys()


# ---------------- the draft (G01) ----------------

func _present(op: Dictionary, edges: Array, spec: Dictionary) -> void:
	var by_body := {}
	for e in edges:
		if not by_body.has(e.body): by_body[e.body] = []
		by_body[e.body].append(e)
	var pieces := []
	var all := PackedVector3Array()
	var origin := Vector3.ZERO
	var r: float = spec.size
	for body in by_body:
		var tris := ctx.model.triangles(body)
		var items := []
		for e in by_body[body]:
			var info := _edge_info(e)
			if info.is_empty() or not _convex(info): continue
			var ss := _setbacks(info, spec)
			# a chamfer's draft is for square edges; FreeCAD's answer handles the rest
			if chamfer and absf(info.faces[0].normal.dot(info.faces[1].normal)) > 0.01: continue
			items.append({"a": Vector3(e.a), "info": info, "s": ss[0], "s1": ss[1]})
		tris = chamfered(tris, items) if chamfer else rounded(tris, items, r)
		pieces.append({"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": body, "replace": true})
		all.append_array(tris)
	var first: Dictionary = edges[0]
	origin = (Vector3(first.a) + Vector3(first.b)) * 0.5
	ctx.view.present_draft(op, pieces, {"origin": origin, "tris": all, "is_new": false, "bodies": by_body.keys(), "attach": "drafts"})


static func chamfered(tris: PackedVector3Array, items: Array) -> PackedVector3Array:
	"""The board's triangles with straight square convex edges bevelled (H356). items: {a, info, s, s1} where s is how far
	the bevel reaches along face 0 and s1 along face 1. Each edge's corner strip is cut out first, as for `rounded`;
	then each flat bevel is added, its ends a mitre where another bevel meets it and otherwise a small closing triangle."""
	var out := tris
	for it in items: out = _cut(out, it)
	var ends := _ends(items, -1.0)
	for i in items.size(): out.append_array(_bevel(items[i], ends[i]))
	return out


static func _bevel(it: Dictionary, ends: Array) -> PackedVector3Array:
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var a0: Vector3 = Vector3(f0.into) * it.s
	var a1: Vector3 = Vector3(f1.into) * it.s1
	var out := PackedVector3Array()
	var span: Vector3 = info.along * info.length
	var p0: Vector3 = a + a0
	var p1: Vector3 = a + a1
	var outward: Vector3 = Vector3(f0.normal) + Vector3(f1.normal)
	for half in [[p0, p1, p1 + span], [p0, p1 + span, p0 + span]]:
		var poly: Array = half
		for e in 2:
			if ends[e].kind == "mitre": poly = _clip(poly, -ends[e].m, -Vector3(ends[e].m).dot(ends[e].v))
		var fan := PackedVector3Array()
		_fan(poly, fan)
		for i in range(0, fan.size(), 3): _facing(out, fan[i], fan[i + 1], fan[i + 2], outward)
	for e in 2:                 # a lone end: the end face's corner square, less the bevel, is the triangle left
		if ends[e].kind != "cap": continue
		var c: Vector3 = a + (info.along * info.length if e == 1 else Vector3.ZERO)
		_facing(out, c + a0, c + a1, c + a0 + a1, info.along * (1.0 if e == 1 else -1.0))
	return out


static func _facing(out: PackedVector3Array, p: Vector3, q: Vector3, w: Vector3, dir: Vector3) -> void:
	"""One triangle, wound so its front faces `dir`."""
	if (q - p).cross(w - p).dot(dir) < 0.0: out.append_array([p, w, q])
	else: out.append_array([p, q, w])


static func rounded(tris: PackedVector3Array, items: Array, r: float) -> PackedVector3Array:
	"""The board's triangles with straight convex edges rounded (H328). items: {a, info (from _edge_info), s}. Every
	edge's corner strip is cut out of the board's own triangles first, so no strip is ever clipped by a neighbour's cut;
	then each edge's rounded strip is added, its ends finished by what meets there: alone, a flat cap; two rounded
	edges, a mitre where the strips meet; three at right angles, the strips stop short and a sphere patch closes the corner."""
	var out := tris
	for it in items: out = _cut(out, it)
	var ends := _ends(items, r)
	var patched := {}
	for i in items.size():
		out.append_array(_strip(items[i], r, ends[i]))
		for e in ends[i]:
			if e.kind != "sphere": continue
			var key := str(e.c.snapped(Vector3.ONE * 0.01))
			if patched.has(key): continue
			patched[key] = true
			out.append_array(_patch(e.c, e.n, r))
	return out


static func _end_point(it: Dictionary, k: int) -> Vector3:
	var a: Vector3 = it.a
	return a if k == 0 else a + it.info.along * it.info.length


static func _centre_offset(it: Dictionary, r: float) -> Vector3:
	"""From a point on the edge to the matching point on the rounding's axis."""
	return it.info.faces[0].into * it.s - it.info.faces[0].normal * r


static func _ends(items: Array, r: float) -> Array:
	"""How each edge's two ends finish: [{kind: "cap"}] | [{kind: "mitre", v, m}] (the strip keeps the side of the plane
	through v that m points to) | [{kind: "sphere", trim, c, n}] (stops `trim` short; a sphere patch of radius r about c,
	its three outward normals n, fills the corner)."""
	var out := []
	for it in items: out.append([{"kind": "cap"}, {"kind": "cap"}])
	for i in items.size():
		var it: Dictionary = items[i]
		for k in 2:
			var v := _end_point(it, k)
			var u: Vector3 = it.info.along * (1.0 if k == 0 else -1.0)          # from v, along the edge
			var near := []
			for j in items.size():
				if j == i: continue
				for kj in 2:
					if _end_point(items[j], kj).distance_to(v) < 0.01:
						near.append({"it": items[j], "u": items[j].info.along * (1.0 if kj == 0 else -1.0)})
			if near.size() == 1:
				var o: Dictionary = near[0]
				if u.dot(o.u) > 0.99 or not _share_face(it, o.it): continue
				out[i][k] = {"kind": "mitre", "v": v, "m": (u - o.u).normalized()}
			elif near.size() == 2:
				var sp := _corner_sphere(it, u, near, v, r)
				if not sp.is_empty(): out[i][k] = sp
	return out


static func _share_face(a: Dictionary, b: Dictionary) -> bool:
	for fa in a.info.faces:
		for fb in b.info.faces:
			if Vector3(fa.normal).dot(fb.normal) > 0.99: return true
	return false


static func _corner_sphere(it: Dictionary, u: Vector3, near: Array, v: Vector3, r: float) -> Dictionary:
	"""Three rounded edges meeting at right angles on a square corner (every dihedral 90°): {kind: "sphere", ...}; else {}."""
	var us := [u, near[0].u, near[1].u]
	var all := [it, near[0].it, near[1].it]
	for x in 3:
		if absf(all[x].s - r) > 1e-3: return {}
		for y in range(x + 1, 3):
			if absf(Vector3(us[x]).dot(us[y])) > 0.01: return {}
	var ns := []
	for e in all:
		for f in e.info.faces:
			var known := false
			for n in ns:
				if Vector3(n).dot(f.normal) > 0.99: known = true
			if not known: ns.append(Vector3(f.normal))
	if ns.size() != 3: return {}
	for x in 3:
		for y in range(x + 1, 3):
			if absf(Vector3(ns[x]).dot(ns[y])) > 0.01: return {}
	var c: Vector3 = v - r * (ns[0] + ns[1] + ns[2])
	var trim: float = (c - (v + _centre_offset(it, r))).dot(u)
	if trim < 0.0: return {}
	return {"kind": "sphere", "trim": trim, "c": c, "n": ns}


static func _cut(tris: PackedVector3Array, it: Dictionary) -> PackedVector3Array:
	"""The triangles with the edge's corner strip (within s of the edge along both faces, the edge's whole length) cut away."""
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var s: float = it.s
	var s1: float = it.get("s1", s)           # a chamfer reaches a different way along each face
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var eps := 1e-4
	var planes := [[f0.into, f0.into.dot(a) + s], [f1.into, f1.into.dot(a) + s1],
		[-info.along, -info.along.dot(a) + eps], [info.along, info.along.dot(a) + info.length + eps]]
	var out := PackedVector3Array()
	for i in range(0, tris.size(), 3):
		var inside: Array = [tris[i], tris[i + 1], tris[i + 2]]
		for k in planes.size():
			_fan(_clip(inside, -planes[k][0], -planes[k][1]), out)
			inside = _clip(inside, planes[k][0], planes[k][1])
			if inside.size() < 3: break
	return out


static func _strip(it: Dictionary, r: float, ends: Array) -> PackedVector3Array:
	"""The edge's rounded strip, its ends finished as `ends` says."""
	var a: Vector3 = it.a
	var info: Dictionary = it.info
	var along: Vector3 = info.along
	var length: float = info.length
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var off := _centre_offset(it, r)
	var t0: float = ends[0].trim if ends[0].kind == "sphere" else 0.0
	var t1: float = length - ends[1].trim if ends[1].kind == "sphere" else length
	var out := PackedVector3Array()
	var span: Vector3 = along * (t1 - t0)
	for k in ARC_STEPS:
		var d0: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k) / ARC_STEPS)
		var d1: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k + 1) / ARC_STEPS)
		var p0: Vector3 = a + off + d0 * r + along * t0
		var p1: Vector3 = a + off + d1 * r + along * t0
		var poly_a: Array = [p0, p1, p1 + span]
		var poly_b: Array = [p0, p1 + span, p0 + span]
		for half in [poly_a, poly_b]:
			var poly: Array = half
			for e in 2:
				if ends[e].kind == "mitre": poly = _clip(poly, -ends[e].m, -Vector3(ends[e].m).dot(ends[e].v))
			_fan(poly, out)
	for e in 2:                                                   # a lone end: the flat cap
		if ends[e].kind != "cap": continue
		var centre: Vector3 = a + along * (0.0 if e == 0 else length) + off
		var prev := Vector3.ZERO
		for k in ARC_STEPS + 1:
			var d: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k) / ARC_STEPS)
			var p: Vector3 = centre + d * r
			if k > 0: out.append_array([centre, prev, p])
			prev = p
	return out


static func _patch(c: Vector3, n: Array, r: float) -> PackedVector3Array:
	"""The sphere's octant about c between the three outward normals n, in rows whose edges match the strips' arcs."""
	var N := ARC_STEPS
	var rows := []
	for i in N + 1:
		var row := []
		var si: Vector3 = Vector3(n[0]).slerp(n[1], float(i) / N)
		var ti: Vector3 = Vector3(n[0]).slerp(n[2], float(i) / N)
		for j in i + 1:
			row.append(c + (si if i == 0 else si.slerp(ti, float(j) / i)) * r)
		rows.append(row)
	var out := PackedVector3Array()
	for i in N:
		for j in i + 1:
			_outward(out, c, rows[i][j], rows[i + 1][j], rows[i + 1][j + 1])
			if j < i: _outward(out, c, rows[i][j], rows[i + 1][j + 1], rows[i][j + 1])
	return out


static func _outward(out: PackedVector3Array, c: Vector3, p: Vector3, q: Vector3, w: Vector3) -> void:
	if (q - p).cross(w - p).dot((p + q + w) / 3.0 - c) < 0.0: out.append_array([p, w, q])
	else: out.append_array([p, q, w])


static func _clip(poly: Array, n: Vector3, c: float) -> Array:
	"""The part of a convex polygon where n · p <= c."""
	var out := []
	for i in poly.size():
		var p: Vector3 = poly[i]
		var q: Vector3 = poly[(i + 1) % poly.size()]
		var dp := n.dot(p) - c
		var dq := n.dot(q) - c
		if dp <= 0.0: out.append(p)
		if (dp < 0.0 and dq > 0.0) or (dp > 0.0 and dq < 0.0):
			out.append(p + (q - p) * (dp / (dp - dq)))
	return out


static func _fan(poly: Array, out: PackedVector3Array) -> void:
	if poly.size() < 3: return
	for i in range(1, poly.size() - 1):
		var area: float = (poly[i] - poly[0]).cross(poly[i + 1] - poly[0]).length_squared()
		if area > 1e-12: out.append_array([poly[0], poly[i], poly[i + 1]])
