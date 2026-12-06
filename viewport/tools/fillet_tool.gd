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
## Context-only (A40). Entry points: Tool event methods, rows (tests), remove_row, hover_row.

const TOOL := {"id": "fillet", "label": "Fillet", "tip": "Fillet (F)", "key": KEY_F, "order": 42}   # the toolbar, the Tools menu and the key (tool_registry.gd)

const AMBER := Color(0.95, 0.6, 0.05)
const BLUE := Color(0.1, 0.45, 1.0)
const ARC_STEPS := 4          # facets in a draft rounding: each one draws a line until FreeCAD's mesh replaces it
const CURVE_DEG := 30.0         # feature pieces meeting at under this angle (and over 0.5°) are one curved edge

var rows: Array = []            # {label, kind: "edge"|"face"|"board", key, edges: [{body, a, b}]}
var state: Dictionary:          # what the measurements box compares while a length waits for FreeCAD
	get: return {"rows": rows.map(func(r): return r.key)}
var _hover := -1


func hint() -> String:
	return "Fillet: click edges or faces to list them (double-click: the whole board), type a radius and Return. Esc clears the list"


func vcb_label() -> String:
	return "Radius"


func busy() -> bool:
	return not rows.is_empty()


func reset() -> void:
	var had := not rows.is_empty()
	rows = []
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

func typed(txt: String) -> void:
	var r := float(txt)
	if rows.is_empty():
		ctx.ui.show_rejection("Fillet: pick edges, faces or boards to round first")
		return
	if not (r > 0.0):
		ctx.ui.show_rejection("Fillet: the radius must be more than zero")
		return
	var edges := _unique_edges()
	var fits := []
	var left_out := {}          # [board, room] -> edges left out
	for e in edges:
		var room := _too_big(e, r, edges)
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
		ctx.ui.show_rejection("Fillet: nothing rounded. %s" % "; ".join(notes))
		return
	var targets := fits.map(func(e): return {"body": e.body, "a": Geo.arr3(e.a), "b": Geo.arr3(e.b)})
	var op := ctx.document.append({"type": "fillet", "targets": targets, "radius": r})
	if op.is_empty(): return
	_present(op, fits, r)
	reset()
	if not notes.is_empty():
		ctx.ui.show_status("Fillet: left out what won't fit. %s" % "; ".join(notes))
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


func _convex(info: Dictionary) -> bool:
	return info.faces[0].into.dot(info.faces[1].normal) < 0.0


static func _inside(tris: PackedVector3Array, p: Vector3) -> bool:
	"""Inside the closed mesh: a skew ray from p crosses it an odd number of times."""
	var ray := Vector3(0.5772, 0.6131, 0.5397).normalized()
	var hits := 0
	for i in range(0, tris.size(), 3):
		if Geometry3D.ray_intersects_triangle(p, ray, tris[i], tris[i + 1], tris[i + 2]) != null: hits += 1
	return hits % 2 == 1


func _too_big(e: Dictionary, r: float, all: Array) -> float:
	"""The room the radius doesn't fit in on this edge (mm), or -1 when it fits (or only FreeCAD can tell): the
	narrower face beside it, halved when the edge across that face is being rounded too."""
	var info := _edge_info(e)
	if info.is_empty(): return -1.0
	var s := _setback(info, r)
	for f in info.faces:
		var room: float = f.width
		for other in all:
			if other == e or other.body != e.body: continue
			var oa: Vector3 = other.a
			var od := (Vector3(other.b) - oa).normalized()
			if absf(od.dot(info.along)) < 0.999: continue
			if absf((oa - Vector3(e.a)).dot(f.normal)) < 0.01 and absf((oa - Vector3(e.a)).dot(f.into) - f.width) < 0.01:
				room = f.width * 0.5
		if s >= room - 1e-6: return room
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

func _present(op: Dictionary, edges: Array, r: float) -> void:
	var by_body := {}
	for e in edges:
		if not by_body.has(e.body): by_body[e.body] = []
		by_body[e.body].append(e)
	var pieces := []
	var all := PackedVector3Array()
	var origin := Vector3.ZERO
	for body in by_body:
		var tris := ctx.model.triangles(body)
		for e in by_body[body]:
			var info := _edge_info(e)
			if info.is_empty() or not _convex(info): continue
			tris = rounded(tris, e.a, info, _setback(info, r), r)
		pieces.append({"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": body, "replace": true})
		all.append_array(tris)
	var first: Dictionary = edges[0]
	origin = (Vector3(first.a) + Vector3(first.b)) * 0.5
	ctx.view.present_draft(op, pieces, {"origin": origin, "tris": all, "is_new": false, "bodies": by_body.keys(), "attach": "drafts"})


static func rounded(tris: PackedVector3Array, a: Vector3, info: Dictionary, s: float, r: float) -> PackedVector3Array:
	"""The board's triangles with one straight convex edge rounded: the corner strip within `s` of the edge cut
	away from every triangle, then the rounded strip and its two end caps added. Exact for a square edge."""
	var along: Vector3 = info.along
	var length: float = info.length
	var f0: Dictionary = info.faces[0]
	var f1: Dictionary = info.faces[1]
	var eps := 1e-4
	# the corner strip: inside all four (n · p <= c)
	var planes := [[f0.into, f0.into.dot(a) + s], [f1.into, f1.into.dot(a) + s],
		[-along, -along.dot(a) + eps], [along, along.dot(a) + length + eps]]
	var out := PackedVector3Array()
	for i in range(0, tris.size(), 3):
		var tri := [tris[i], tris[i + 1], tris[i + 2]]
		var inside := tri
		for k in planes.size():
			var outside := _clip(inside, -planes[k][0], -planes[k][1])
			_fan(outside, out)
			inside = _clip(inside, planes[k][0], planes[k][1])
			if inside.size() < 3: break
	var centre_offset: Vector3 = f0.into * s - f0.normal * r
	for t in [0.0, length]:
		var e: Vector3 = a + along * t
		var centre: Vector3 = e + centre_offset
		var prev := Vector3.ZERO
		for k in ARC_STEPS + 1:
			var d: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k) / ARC_STEPS)
			var p: Vector3 = centre + d * r
			if k > 0: out.append_array([centre, prev, p])          # the end cap
			prev = p
	for k in ARC_STEPS:                                             # the rounded strip
		var d0: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k) / ARC_STEPS)
		var d1: Vector3 = Vector3(f0.normal).slerp(f1.normal, float(k + 1) / ARC_STEPS)
		var p0 := a + centre_offset + d0 * r
		var p1 := a + centre_offset + d1 * r
		out.append_array([p0, p1, p1 + along * length, p0, p1 + along * length, p0 + along * length])
	return out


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
