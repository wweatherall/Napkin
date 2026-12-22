extends "res://tools/tool.gd"
## Hole (T311, H414): one click drills FreeCAD's own PartDesign::Hole into a board's face, at the strip's settings.
## The strip at the top right (`ctx.ui.option_strip`) picks the screw (#6, #8, #10, #12 or Custom), the head's angle
## (82°, the US wood-screw head; 90°, the metric one), the cut (Countersink, Counterbore, Plain) and the depth
## (Through, Blind); the picks stay between uses, like Fillet's. The screws come only from the worker's `hello`
## (`holes`, worker/hole.py HOLE_PRESETS: never copied here, C06). Hovering a board face shows the hole's draft at
## once (G01): the drilled cylinder with its cone or step, in the cut violet, at the point Circle would snap to.
## A click places it: one `hole` op, one Undo. Typed `6` sets the diameter (Custom, plain), `6,15` the diameter and
## a blind depth, in the model's units for a bare number (G06); they apply to the next click. Esc leaves.
## Context-only (A40). Entry points: TOOL, set_presets, pick (the strip), spec, hole_profile, hole_solid.

const TOOL := {"id": "hole", "label": "Hole", "tip": "Hole", "key": KEY_NONE, "order": 43, "show_links": true}

const SEGMENTS := 32            # facets round the draft's hole: FreeCAD's mesh replaces it

static var presets := {}        # from hello's `holes` (worker/hole.py HOLE_PRESETS); empty until the worker answers
var size := ""                  # the strip's screw ("#8") or "Custom"; "" = the presets' default
var angle := 82.0               # the countersink's included angle
var cut := "countersink"        # countersink | counterbore | plain
var depth_mode := "through"     # through | blind
var custom_d := 0.0             # Custom's diameter (0: the presets' custom_diameter)
var blind_depth := 0.0          # Blind's depth (0: the presets' blind_depth)
var hover := {}                 # {body, n, center, depth} under the cursor
var state: Dictionary:          # what the measurements box compares while a length waits for FreeCAD
	get: return {"size": size, "cut": cut, "depth_mode": depth_mode, "custom_d": custom_d, "blind_depth": blind_depth}


func set_presets(p: Dictionary) -> void:
	presets = p
	if ctx != null and ctx.ui.tool_active("hole"): _show_strip()


func _screw(name: String) -> Dictionary:
	for s in presets.get("screws", []):
		if str(s.name) == name: return s
	return {}


func current_size() -> String:
	if size != "": return size
	return str(presets.get("default", "Custom"))


func diameter() -> float:
	var s := _screw(current_size())
	if not s.is_empty(): return float(s.clearance)
	return custom_d if custom_d > 0.0 else float(presets.get("custom_diameter", 6.0))


func depth() -> float:
	return blind_depth if blind_depth > 0.0 else float(presets.get("blind_depth", 20.0))


func spec() -> Dictionary:
	"""What the next click drills: the op's numbers, without face or centre."""
	var d := diameter()
	var s := _screw(current_size())
	var out := {"diameter": d, "depth_type": depth_mode, "cut_type": cut, "preset": current_size()}
	if depth_mode == "blind": out["depth"] = depth()
	if cut != "plain":
		# a screw's head; Custom has none, so its cut is twice the hole, about a screw's head to its shank
		out["cut_diameter"] = float(s.head) if not s.is_empty() else d * 2.0
	if cut == "countersink": out["cut_angle"] = angle
	if cut == "counterbore": out["cut_depth"] = float(presets.get("counterbore_depth", 6.0))
	return out


func _describe() -> String:
	var sp := spec()
	var what := "%s hole" % ctx.ui.format_length(sp.diameter) if current_size() == "Custom" else "%s screw hole" % current_size()
	var how: String = {"countersink": ", countersunk %d°" % int(angle), "counterbore": ", counterbored", "plain": ""}[cut]
	var deep := ", through" if depth_mode == "through" else ", %s deep" % ctx.ui.format_length(sp.depth)
	return what + how + deep


func hint() -> String:
	if ctx == null: return "Hole"
	return "Hole: click a board face to drill a %s. Pick the screw, cut and depth at the top right; type a diameter (6) or diameter,depth (6,15)" % _describe()


func vcb_label() -> String:
	return "Diameter"


func vcb_value() -> String:
	return ctx.ui.format_length(diameter()) if ctx != null else ""


func accepts_pair() -> bool:
	return true


func accepts_idle(ch: String, _typed: String) -> bool:
	"""A diameter (or diameter,depth) is typed before the click that uses it."""
	return accepts(ch)


func reset() -> void:
	hover = {}
	if ctx == null: return
	ctx.view.clear_preview()
	ctx.view.clear_see_through()
	_show_strip()


func _show_strip() -> void:
	if not ctx.ui.tool_active("hole"):
		if not ctx.ui.tool_active("fillet"): ctx.ui.option_strip("", [], Callable())
		return
	var sizes := []
	for s in presets.get("screws", []):
		sizes.append({"id": str(s.name), "text": str(s.name), "tip": "%s wood screw: %s clearance, %s head" % [
			s.name, ctx.ui.format_length(float(s.clearance)), ctx.ui.format_length(float(s.head))]})
	sizes.append({"id": "Custom", "text": "Custom %s" % ctx.ui.format_length(custom_d if custom_d > 0.0 else float(presets.get("custom_diameter", 6.0))),
		"tip": "A plain hole of the diameter you type (6)"})
	var angles := []
	for a in presets.get("angles", [82.0, 90.0]):
		angles.append({"id": str(int(a)), "text": "%d°" % int(a), "tip": "US wood screws" if int(a) == 82 else "Metric screws"})
	var rows := [
		[{"key": "size", "options": sizes, "current": current_size()},
		 {"key": "angle", "label": "Head", "options": angles, "current": str(int(angle))}],
		[{"key": "cut", "label": "Cut", "current": cut, "options": [
			{"id": "countersink", "text": "Countersink"}, {"id": "counterbore", "text": "Counterbore"}, {"id": "plain", "text": "Plain"}]}],
		[{"key": "depth", "label": "Depth", "current": depth_mode, "options": [
			{"id": "through", "text": "Through"}, {"id": "blind", "text": "Blind %s" % ctx.ui.format_length(depth()), "tip": "Type diameter,depth (6,15) for another depth"}]}],
	]
	ctx.ui.option_strip("Hole", rows, pick)


func pick(key: String, id: String) -> void:
	"""The strip's buttons (and tests)."""
	match key:
		"size": size = id
		"angle": angle = float(id)
		"cut": cut = id
		"depth": depth_mode = id
	_show_strip()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	if not hover.is_empty(): _preview()


func typed(txt: String) -> void:
	var bits := txt.split(",")
	var d := float(bits[0])
	if not is_finite(d) or d < GEOMETRY_TOLERANCE_MM: return
	custom_d = d
	size = "Custom"
	cut = "plain"            # Custom is a plain hole of the typed diameter
	if bits.size() > 1:
		var deep := float(bits[1])
		if is_finite(deep) and deep >= GEOMETRY_TOLERANCE_MM:
			blind_depth = deep
			depth_mode = "blind"
	_show_strip()
	ctx.ui.refresh_hint()
	ctx.ui.show_status("Next hole: " + _describe())
	if not hover.is_empty(): _preview()


# ---------------- hover and click ----------------

# Cache the picked mesh's planar patches. A real edge between two flat
# polygon sides must never be smoothed into a cylinder.
var _mesh := PackedVector3Array()
var _edges := PackedVector3Array()
var _patches: ToolContext.SelectionView.FaceRegions
var _features := {}


func _round_pick(body: String, point: Vector3, n: Vector3) -> Dictionary:
	var tris := ctx.model.triangles(body)
	var edges := ctx.model.edges(body)
	if _patches == null or tris != _mesh or edges != _edges:
		_mesh = tris
		_edges = edges
		_patches = ToolContext.SelectionView.FaceRegions.new(tris, edges)
		_features.clear()
		for i in range(0, edges.size(), 2):
			_features[Geo.edge_key(edges[i], edges[i + 1])] = true
	# Physics picks can lie slightly outside the display mesh. Find the
	# nearest patch under the pick, within FreeCAD's 0.1 mm mesh tolerance.
	var index := -1
	var best := 0.101
	for i in _patches.faces.size():
		var patch := _patches.faces[i]
		if n.dot(patch.normal) < 0.866: continue
		var dist := absf((point - patch.point).dot(patch.normal))
		if dist >= best: continue
		var vertices: PackedVector3Array = patch.tris
		for j in range(0, vertices.size(), 3):
			if Geometry3D.ray_intersects_triangle(point + n, -n, vertices[j], vertices[j + 1], vertices[j + 2]) != null:
				index = i
				best = dist
				break
	if index < 0: return {}
	var face := _patches.faces[index]
	for key in face.edges:
		if _features.has(key): continue
		for other in _patches.by_edge[key]:
			if other == index: continue
			var neighbor := _patches.faces[other]
			var dot: float = face.normal.dot(neighbor.normal)
			if dot < 0.85 or dot > 0.999999: continue
			# Adjacent cylinder facets share a generator. In the section
			# perpendicular to it their two chords determine the circle.
			var edge: Array = _patches.segments[key]
			var a: Vector3 = edge[0]
			var axis: Vector3 = (edge[1] - a).normalized()
			var u := _chord(face.tris, a, axis)
			var v := _chord(neighbor.tris, a, axis)
			var cross := u.cross(v)
			if cross.length_squared() < 1e-10: continue
			var center := (v.cross(cross) * u.length_squared() + cross.cross(u) * v.length_squared()) / (2.0 * cross.length_squared())
			var radial := (point - a).slide(axis) - center
			var normal := radial.normalized()
			if normal.dot(n) < 0: normal = -normal
			var correction := center.length() - radial.length()
			if absf(correction) <= 0.101 and normal.dot(n) > 0.866:
				return {"point": point + correction * radial.normalized(), "normal": normal}
	return {}


static func _chord(tris: PackedVector3Array, a: Vector3, axis: Vector3) -> Vector3:
	var longest := Vector3.ZERO
	for vertex in tris:
		var chord := (vertex - a).slide(axis)
		if chord.length_squared() > longest.length_squared(): longest = chord
	return longest


func _target(screen: Vector2) -> Dictionary:
	"""Use the radial pick on a round side and Circle's planar snaps on a flat face."""
	var hit := ctx.pick.hit(screen)
	if not hit.get("hit", false): return {}
	var body: String = hit.get("body", "")
	if hit.get("rect", "") != "": body = ctx.model.profile(hit.rect).get("on", "")
	if body == "" or not ctx.model.has_body(body): return {}
	var n := Geo.clean_normal(Vector3(hit.normal))
	if hit.get("rect", "") == "":
		var radial := _round_pick(body, hit.point, n)
		if not radial.is_empty():
			var snap := {"hit": true, "body": body, "rect": "", "snap": "on face",
				"point": radial.point, "normal": radial.normal}
			snap = ctx.pick.curved_grid(snap, body)        # H627: the grid measured on the wood, once the worker's frame is here
			return {"body": body, "n": snap.normal, "center": snap.point, "snap": snap}
	var p := ctx.pick.snap(hit, screen)
	var c: Vector3 = p.get("point", hit.point)
	c -= n * (c - Vector3(hit.point)).dot(n)        # a snap off this face's plane comes onto it
	return {"body": body, "n": n, "center": c, "snap": p}


func mouse_moved(screen: Vector2) -> void:
	var t := _target(screen)
	if t.is_empty():
		hover = {}
		ctx.view.clear_preview()
		ctx.view.clear_see_through()
		ctx.view.marker({"hit": false})
		return
	ctx.view.marker(t.snap)
	t.erase("snap")
	t["depth"] = through_depth(ctx.model.triangles(t.body), t.center, t.n)
	hover = t
	_preview()


func _preview() -> void:
	var sp := spec()
	var length: float = hover.depth if sp.depth_type == "through" else sp.depth
	if length <= 0.0:
		ctx.view.clear_preview()
		ctx.view.clear_see_through()
		return
	var prof := hole_profile(sp, length)
	var opening := PackedVector3Array()            # the hole's mouth on the face, in the cut violet that wins against it
	var basis := Geo.plane_basis(hover.n)
	for k in SEGMENTS:
		var a0 := TAU * k / SEGMENTS
		var a1 := TAU * (k + 1) / SEGMENTS
		opening.append_array([hover.center, hover.center + (basis[0] * cos(a0) + basis[1] * sin(a0)) * prof[0].x,
			hover.center + (basis[0] * cos(a1) + basis[1] * sin(a1)) * prof[0].x])
	ctx.view.preview(opening, "cut_highlight")
	ctx.view.see_through(hole_outline(hover.center, hover.n, prof), Color(Palette.CUT, 1.0))   # the cut violet, as Fillet's profile cut


func click(screen: Vector2) -> void:
	var t := _target(screen)
	if t.is_empty(): return
	if ctx.selection.edit_blocked(t.body): return
	t["depth"] = through_depth(ctx.model.triangles(t.body), t.center, t.n)
	commit(t)


func edits_from_outside() -> bool:
	return true


func commit(t: Dictionary) -> Dictionary:
	"""One `hole` op at t {body, n, center, depth}, drawn at once, then FreeCAD catches up (G01)."""
	var sp := spec()
	var op := sp.duplicate()
	op["type"] = "hole"
	op["face"] = Geo.face_ref(t.body, t.n, t.center)
	op["center"] = Geo.arr3(t.center)
	if op.preset == "Custom": op.preset = ""
	if ctx.selection.outside_push_scope(t.body): op["outside"] = true    # this copy alone (I103)
	var length: float = t.depth if sp.depth_type == "through" else sp.depth
	var pieces := []
	if length > 0.0:
		var tris := hole_solid(t.center, t.n, hole_profile(sp, length))
		var piece := {"tris": tris, "style": "cut", "line_color": Palette.DRAFT_EDGE, "body_id": "", "replace": false,
			"volume_mm3": hole_volume(sp, length)}
		pieces.append(piece)
		for sibling in [] if op.get("outside", false) else ctx.view.linked_push_geometry(t.body, tris):
			var copy := piece.duplicate()
			copy.tris = sibling
			pieces.append(copy)
	var wave := {"origin": t.center, "tris": ctx.model.triangles(t.body), "is_new": false,
		"bodies": [t.body], "attach": "confirmed"}
	if not pieces.is_empty():
		wave = {"origin": t.center, "tris": pieces[0].tris, "is_new": true, "bodies": [], "attach": "shaft"}
	op = ctx.document.append(op, {"pieces": pieces, "wave": wave})
	hover = {}
	ctx.view.clear_preview()
	ctx.view.clear_see_through()
	return op


# ---------------- the draft's geometry ----------------

static func through_depth(tris: PackedVector3Array, c: Vector3, n: Vector3) -> float:
	"""How far a through hole runs: to the last place the line in from c along -n leaves the board (FreeCAD's
	ThroughAll goes through everything in the way). 0 when it meets nothing."""
	var far := 0.0
	var start := c + n * 0.01
	for i in range(0, tris.size() - 2, 3):
		var at = Geometry3D.ray_intersects_triangle(start, -n, tris[i], tris[i + 1], tris[i + 2])
		if at != null: far = maxf(far, (Vector3(at) - c).dot(-n))
	return far


static func hole_profile(sp: Dictionary, length: float) -> PackedVector2Array:
	"""The hole's half-section as (radius, depth below the face) points from the face down, FreeCAD's way
	(probes/H414-hole-cuts): a countersink's cone runs from the cut diameter at the face to the hole at cut_angle."""
	var r: float = sp.diameter / 2.0
	var out := PackedVector2Array()
	match sp.get("cut_type", "plain"):
		"countersink":
			var big: float = sp.cut_diameter / 2.0
			var k := (big - r) / tan(deg_to_rad(sp.cut_angle) / 2.0)
			out.append_array([Vector2(big, 0.0), Vector2(r, minf(k, length))])
		"counterbore":
			var big: float = sp.cut_diameter / 2.0
			var cd := minf(float(sp.cut_depth), length)
			out.append_array([Vector2(big, 0.0), Vector2(big, cd), Vector2(r, cd)])
		_:
			out.append(Vector2(r, 0.0))
	out.append(Vector2(r, length))
	return out


static func hole_volume(sp: Dictionary, length: float) -> float:
	# P21 prediction: hole — what the hole takes out of the board, compared with FreeCAD's in tests/quick/hole_tool.gd
	var prof := hole_profile(sp, length)
	var v := 0.0
	for i in prof.size() - 1:
		var a := prof[i]
		var b := prof[i + 1]
		v += PI * (b.y - a.y) / 3.0 * (a.x * a.x + a.x * b.x + b.x * b.x)     # a frustum (a step adds nothing)
	return v


static func hole_solid(c: Vector3, n: Vector3, prof: PackedVector2Array) -> PackedVector3Array:
	"""The drilled solid: the profile turned round the axis c - n t, closed at the face and the bottom."""
	var basis := Geo.plane_basis(n)
	var u: Vector3 = basis[0]
	var v: Vector3 = basis[1]
	var dirs := []
	for k in SEGMENTS:
		var a := TAU * k / SEGMENTS
		dirs.append(u * cos(a) + v * sin(a))
	var out := PackedVector3Array()
	var bottom := c - n * prof[prof.size() - 1].y
	for k in SEGMENTS:
		var d0: Vector3 = dirs[k]
		var d1: Vector3 = dirs[(k + 1) % SEGMENTS]
		var r0 := prof[0].x
		_tri(out, c, c + d0 * r0, c + d1 * r0, n)
		var rl := prof[prof.size() - 1].x
		_tri(out, bottom, bottom + d0 * rl, bottom + d1 * rl, -n)
		for i in prof.size() - 1:
			var p := prof[i]
			var q := prof[i + 1]
			var a0 := c - n * p.y + d0 * p.x
			var a1 := c - n * p.y + d1 * p.x
			var b0 := c - n * q.y + d0 * q.x
			var b1 := c - n * q.y + d1 * q.x
			var out_dir := (d0 + d1).normalized()                              # a wall faces out from the axis
			if absf(q.y - p.y) < 1e-9: out_dir = -n                            # a counterbore's floor faces down
			_tri(out, a0, b0, b1, out_dir)
			_tri(out, a0, b1, a1, out_dir)
	return out


static func hole_outline(c: Vector3, n: Vector3, prof: PackedVector2Array) -> PackedVector3Array:
	"""The hole's rings (the face, each change of width, the bottom) and four sides, as segment pairs: drawn through
	the board while it is still whole."""
	var basis := Geo.plane_basis(n)
	var u: Vector3 = basis[0]
	var v: Vector3 = basis[1]
	var out := PackedVector3Array()
	for p in prof:
		for k in SEGMENTS:
			var a0 := TAU * k / SEGMENTS
			var a1 := TAU * (k + 1) / SEGMENTS
			out.append_array([c - n * p.y + (u * cos(a0) + v * sin(a0)) * p.x, c - n * p.y + (u * cos(a1) + v * sin(a1)) * p.x])
	for d in [u, v, -u, -v]:
		for i in prof.size() - 1:
			out.append_array([c - n * prof[i].y + d * prof[i].x, c - n * prof[i + 1].y + d * prof[i + 1].x])
	return out


static func _tri(out: PackedVector3Array, a: Vector3, b: Vector3, c: Vector3, facing: Vector3) -> void:
	if (b - a).cross(c - a).length_squared() < 1e-12: return
	if (b - a).cross(c - a).dot(facing) >= 0.0: out.append_array([a, b, c])
	else: out.append_array([a, c, b])
