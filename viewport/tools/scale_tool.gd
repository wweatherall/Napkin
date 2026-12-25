extends "res://tools/tool.gd"
## Scale (S, T606, H846), as SketchUp's: handles on the selection's box. A corner scales evenly, thickness too; a side
## stretches along that one axis; the opposite corner or side stays put. Press and drag, or click and click (I43);
## type 2x, 50% or the finished size (along the side, or the longest side from a corner), during the gesture or
## right after it (`retype_op`). With nothing selected, a click on a board picks it (the unit a click stands for).
## One board's box is its own (its stock frame), so a board at an angle stretches along its own length; several share
## the red, green and blue box unless they all turn the same way. The middle of an edge of the box scales the two axes
## square to it, by one factor (H857): a cylinder gets thicker, a sphere becomes an egg.
## The draft shows the new sizes at once (G01): each vertex keeps its distance from the end of its board nearest it, so
## holes and cuts keep their size, as FreeCAD's answer will (worker/scale.py). A board that isn't a plain rectangle goes
## whole (`_scaled_shape`, H858), and the tip says when the stretch will be FreeCAD's own Scale (`_step_note`).
## With the preference "Scale holes and roundings as well" (`scale_features`) everything scales evenly instead.
##
## Uses the tool context and pure geometry helpers. Entry points: TOOL, box_of, scaled_points, commit_scale. The op
## is `scale` (worker/scale.py).

const TOOL := {"id": "scale", "label": "Scale", "key": KEY_S, "order": 54, "show_links": true}   # tool_registry.gd

const HANDLE_PX := 10.0               # a handle picks within this many pixels of the pointer
const MARK_PX := 5.0                  # a handle's half-size on screen
const MIN_FACTOR := 0.01
const AXIS_NAMES := ["red", "green", "blue"]
const IN_KEEP_MM := 0.05              # a mesh's point this near a later cut or pull belongs to it
const STICKS_OUT_MM := 0.6            # nearer than this, a mesh's end is the shape's own (a mesh lies up to 0.5 inside, H855)
const STEP_NOTE := "keeps its shape; afterwards you type how many times as big, not its sizes"

var state := {}                       # the gesture: unit, box, handle, anchor, factor
var _box := {}                        # the box shown while idle, for the unit under the pointer or the selection
var _hover := Vector3i.ZERO           # the handle under the pointer while idle (zero: none)


func reset() -> void:
	state = {}
	_box = {}
	_hover = Vector3i.ZERO
	forget_last()
	press_reset()
	ctx.view.clear_see_through()
	ctx.view.clear_preview()
	ctx.view.hide_marker()


func busy() -> bool:
	return not state.is_empty() or not last_action.is_empty()


func in_gesture() -> bool:
	return not state.is_empty()


func holding() -> bool:
	return not state.is_empty()


func takes() -> Array:
	return [{"kind": "factor"}, {"kind": "length"}]


func accepts(ch: String) -> bool:
	return super.accepts(ch) or ch == "%" or ch.to_lower() == "x"


func hint() -> String:
	if not state.is_empty():
		return "Scale: move and click, or type 2x, 50% or the size + Enter. Esc cancels"
	return "Scale: drag a corner to scale evenly, an edge across two sides, or a side to stretch; the opposite one stays put. Type 2x, 50% or the size"


func vcb_label() -> String:
	return "Scale"


func vcb_value() -> String:
	if state.is_empty(): return ""
	return "%s×" % str(snappedf(float(state.get("factor", 1.0)), 0.01))


func tip() -> String:
	if not state.is_empty():
		return "%s×  %s%s" % [str(snappedf(float(state.factor), 0.01)), _sizes(state.box, _factors(state.handle, state.factor)),
			_step_note(state.box, state.handle) + _follow_note(state.box.unit)]
	if _hover == Vector3i.ZERO or _box.is_empty(): return ""
	return _handle_word(_box, _hover) + _step_note(_box, _hover) + _follow_note(_box.unit)


func _handle_word(box: Dictionary, h: Vector3i) -> String:
	if _is_corner(h): return "corner: scale evenly"
	if _is_edge(h):
		var two := _nonzero(h)
		return "edge: scale across %s and %s" % [_axis_word(box, two[0]), _axis_word(box, two[1])]
	return "side: stretch along %s" % _axis_word(box, _side_axis(h))


func _step_note(box: Dictionary, h: Vector3i) -> String:
	"""Said beforehand: this stretch is FreeCAD's Scale (worker/scale_base.py), so the shape's own sizes go out of reach."""
	for b in box.unit.get("boards", []):
		var facts := ctx.model.scale_facts(b)
		if facts.is_empty(): continue
		var letters := ""
		for i in 3:
			var j := _box_axis(facts, box.axes, i)
			if _is_corner(h) or j >= 0 and h[j] != 0: letters += "xyz"[i]
		if facts.steps.has(letters): return "\n" + STEP_NOTE
	return ""


func _follow_note(unit: Dictionary) -> String:
	"""The tip says when linked copies scale too (rule 8: a copy is its family's shape, as Push/Pull's)."""
	for b in unit.get("boards", []):
		if not ctx.selection.linked_copies(b).is_empty(): return "\nits linked copies scale too"
	return ""


# ---------------------------------------------------------------- what scales, and its box

func _unit_at(body: String) -> Dictionary:
	"""What scales: the selection, else what a click on `body` stands for. targets go in the op; boards are drawn."""
	var ids := ctx.selection.ids()
	if ids.is_empty():
		if body == "" or not ctx.model.has_body(body): return {}
		var u := ctx.selection.unit_of(body)
		# a row's or a family's copy is its shape: the others follow it where they are (they're drawn too)
		if u.get("kind", "board") == "assembly":
			return {"targets": [u.get("id", body)], "boards": u.get("bodies", [body]), "shown": u.get("bodies", [body])}
		return {"targets": [body], "boards": [body], "shown": u.get("bodies", [body])}
	var boards := []
	for id in ids:
		if ctx.model.has_body(id): boards.append(id)
		else:
			for b in ctx.selection.members_of(id):
				if ctx.model.has_body(b) and not boards.has(b): boards.append(b)
	var shown := boards.duplicate()
	for b in boards:
		for c in ctx.selection.linked_copies(b):
			if not shown.has(c) and ctx.model.has_body(c): shown.append(c)
	return {"targets": ids.duplicate(), "boards": boards, "shown": shown} if not boards.is_empty() else {}


func _axes_of(boards: Array) -> Array:
	"""One board's own axes (its stock frame), the same for several that turn alike, else red, green, blue."""
	var world := [Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1)]
	var first: Array = []
	for b in boards:
		var frame := ctx.model.stock_frame(b)
		var axes: Array = []
		for a in frame.get("axes", []): axes.append(_v3(a).normalized())
		if axes.size() != 3: return world
		if first.is_empty(): first = axes
		elif not axes.all(func(v): return first.any(func(w): return absf(absf(v.dot(w)) - 1.0) < 1e-6)): return world
	if first.is_empty(): return world
	# keep it right-handed and pointing the way of red, green and blue where it can
	var out := []
	for v in first: out.append(v if v.dot(Vector3.ONE) >= -1e-9 else -v)
	if out[0].cross(out[1]).dot(out[2]) < 0: out[2] = -out[2]
	return out


func box_of(unit: Dictionary) -> Dictionary:
	"""{unit, axes, lo, hi, each: {board: [lo, hi]}}: the box along `axes` round what scales, and each board's own."""
	var axes := _axes_of(unit.boards)
	var lo := [INF, INF, INF]
	var hi := [-INF, -INF, -INF]
	var each := {}
	for b in unit.shown:
		var blo := [INF, INF, INF]
		var bhi := [-INF, -INF, -INF]
		for p in ctx.model.triangles(b):
			for i in 3:
				var x: float = p.dot(axes[i])
				blo[i] = minf(blo[i], x)
				bhi[i] = maxf(bhi[i], x)
		if blo[0] == INF: continue
		var facts := _facts(b, ctx.model.triangles(b))
		if not facts.is_empty():        # a mesh lies a little inside a curve; its ends are where the shape's are
			for i in 3:
				var j := _box_axis(facts, axes, i)
				if j < 0: continue
				var same: bool = _v3(facts.axes[i]).dot(axes[j]) > 0.0
				blo[j] = facts.whole[0][i] if same else -facts.whole[1][i]
				bhi[j] = facts.whole[1][i] if same else -facts.whole[0][i]
		each[b] = [blo, bhi]
		if not unit.boards.has(b): continue
		for i in 3:
			lo[i] = minf(lo[i], blo[i])
			hi[i] = maxf(hi[i], bhi[i])
	if lo[0] == INF: return {}
	return {"unit": unit, "axes": axes, "lo": lo, "hi": hi, "each": each}


static func _is_corner(h: Vector3i) -> bool:
	return h.x != 0 and h.y != 0 and h.z != 0


static func _is_edge(h: Vector3i) -> bool:
	return _nonzero(h).size() == 2


static func _nonzero(h: Vector3i) -> Array:
	"""The axes a handle sits off the middle of: one for a side, two for an edge, three for a corner."""
	var out := []
	for i in 3:
		if h[i] != 0: out.append(i)
	return out


static func _side_axis(h: Vector3i) -> int:
	for i in 3:
		if h[i] != 0: return i
	return 0


func _axis_word(box: Dictionary, i: int) -> String:
	var a: Vector3 = box.axes[i]
	for k in 3:
		if absf(absf(a[k]) - 1.0) < 1e-6: return AXIS_NAMES[k]
	return ["its length", "its width", "its thickness"][i]


static func point_of(box: Dictionary, h: Vector3i) -> Vector3:
	"""A handle's place: per axis, the low end (-1), the middle (0) or the high end (1) of the box."""
	var p := Vector3.ZERO
	for i in 3:
		var x: float = box.lo[i] if h[i] < 0 else box.hi[i] if h[i] > 0 else (box.lo[i] + box.hi[i]) * 0.5
		p += box.axes[i] * x
	return p


static func handles() -> Array:
	"""The eight corners, the twelve edges' middles and the six sides' middles."""
	var out := []
	for x in [-1, 1]:
		for y in [-1, 1]:
			for z in [-1, 1]: out.append(Vector3i(x, y, z))
	for i in 3:
		for j in range(i + 1, 3):
			for s in [-1, 1]:
				for t in [-1, 1]:
					var h := Vector3i.ZERO
					h[i] = s
					h[j] = t
					out.append(h)
	for i in 3:
		for s in [-1, 1]:
			var h := Vector3i.ZERO
			h[i] = s
			out.append(h)
	return out


static func _factors(h: Vector3i, f: float) -> Array:
	"""The factor on each axis the handle is off the middle of: all three at a corner, two at an edge, one at a side."""
	var out := [1.0, 1.0, 1.0]
	for i in 3:
		if h[i] != 0: out[i] = f
	return out


func _sizes(box: Dictionary, factors: Array) -> String:
	"""The box's new sizes, thickness included."""
	var parts := []
	for i in 3: parts.append(ctx.ui.format_length((box.hi[i] - box.lo[i]) * factors[i]))
	return " × ".join(parts)


# ---------------------------------------------------------------- the draft

static func scaled_points(points: PackedVector3Array, axes: Array, anchor: Vector3, factors: Array, own: Array,
		features: bool, facts := {}) -> PackedVector3Array:
	"""Points of one board scaled about `anchor`: its ends (its own box, `own` = [lo, hi]) go as the box asks; every
	other point keeps its distance from the end nearest it (one in the middle stays in the middle), so a hole or a cut
	keeps its size; with `features` every point goes as the box asks (P21: worker/scale.py's Stretch). With `facts`
	(any board but a plain rectangular one) the shape goes whole instead: `_scaled_shape`."""
	if not facts.is_empty():
		var each := []
		for i in 3:
			var j := _box_axis(facts, axes, i)
			each.append(factors[0] if factors[0] == factors[1] and factors[1] == factors[2] else factors[j] if j >= 0 else 0.0)
		if not each.has(0.0): return _scaled_shape(points, anchor, each, facts, features)     # (at an angle: refused)
	var out := PackedVector3Array()
	out.resize(points.size())
	for k in points.size():
		var p := points[k]
		for i in 3:
			var f: float = factors[i]
			if absf(f - 1.0) < 1e-12: continue
			var a: Vector3 = axes[i]
			var x := p.dot(a)
			var c := anchor.dot(a)
			var to := c + f * (x - c)
			if not features:
				var lo: float = own[0][i]
				var hi: float = own[1][i]
				var d0 := x - lo
				var d1 := hi - x
				if absf(d0 - d1) <= GEOMETRY_TOLERANCE_MM:
					to = (c + f * (lo - c) + c + f * (hi - c)) * 0.5 + (x - (lo + hi) * 0.5)
				elif d0 < d1: to = c + f * (lo - c) + d0
				else: to = c + f * (hi - c) - d1
			p += a * (to - x)
		out[k] = p
	return out


static func _v3(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[1]), float(a[2]))


static func _box_axis(facts: Dictionary, axes: Array, i: int) -> int:
	"""Which of the box's axes a board's own axis `i` lies along, or -1."""
	for j in 3:
		if absf(absf(_v3(facts.axes[i]).dot(axes[j])) - 1.0) < 1e-6: return j
	return -1


static func _scaled_shape(points: PackedVector3Array, anchor: Vector3, factors: Array, facts: Dictionary,
		features: bool) -> PackedVector3Array:
	"""A ball, a column, a loft: every point of it goes x -> k x + c along the board's own axes, and what its later steps
	drew (`keeps`) keeps its size, as worker/scale.py's Stretch has it (its `later` and `kept`)."""
	var axes := []
	var k := []
	var c := []
	var lo: Array = facts.box[0]
	var hi: Array = facts.box[1]
	for i in 3:
		axes.append(_v3(facts.axes[i]))
		var a: float = anchor.dot(axes[i])
		var f: float = factors[i]
		if features or hi[i] - lo[i] <= GEOMETRY_TOLERANCE_MM:
			k.append(f)
			c.append(a * (1.0 - f))
			continue
		# what sticks out past the shape keeps its size, so the shape takes up the rest
		var whole: Array = facts.get("whole", facts.box)
		var lo2: float = a + f * (whole[0][i] - a) + lo[i] - whole[0][i]
		var hi2: float = a + f * (whole[1][i] - a) - (whole[1][i] - hi[i])
		k.append((hi2 - lo2) / (hi[i] - lo[i]))
		c.append(lo2 - k[i] * lo[i])
	var even: bool = factors[0] == factors[1] and factors[1] == factors[2]
	var kept := func(i: int, x: float) -> float:
		if features or factors[i] == 1.0: return k[i] * x + c[i]
		var d0: float = x - lo[i]
		var d1: float = hi[i] - x
		if absf(d0 - d1) <= GEOMETRY_TOLERANCE_MM:
			return (k[i] * (lo[i] + hi[i])) * 0.5 + c[i] + x - (lo[i] + hi[i]) * 0.5
		return k[i] * lo[i] + c[i] + d0 if d0 < d1 else k[i] * hi[i] + c[i] - d1
	var maps := []                      # per later drawing, per axis: [factor, offset]
	for keep in facts.keeps:
		var map := []
		for i in 3:
			var spans: bool = keep.lo[i] <= lo[i] + GEOMETRY_TOLERANCE_MM and keep.hi[i] >= hi[i] - GEOMETRY_TOLERANCE_MM
			var mid: float = keep.at if i == int(keep.n) else (keep.lo[i] + keep.hi[i]) * 0.5
			if factors[i] == 1.0: map.append([1.0, 0.0])
			elif keep.has("touch"): map.append([1.0, k[i] * keep.touch[i] + c[i] - keep.touch[i]])
			elif features and even or not features and spans or features and i == int(keep.n): map.append([k[i], c[i]])
			else: map.append([1.0, kept.call(i, mid) - mid])
		maps.append(map)
	var out := PackedVector3Array()
	out.resize(points.size())
	for n in points.size():
		var p := points[n]
		var x := [p.dot(axes[0]), p.dot(axes[1]), p.dot(axes[2])]
		var map := [[k[0], c[0]], [k[1], c[1]], [k[2], c[2]]]
		for q in maps.size():
			var keep: Dictionary = facts.keeps[q]
			var inside := true
			for i in 3: inside = inside and x[i] >= keep.lo[i] - IN_KEEP_MM and x[i] <= keep.hi[i] + IN_KEEP_MM
			if inside:
				map = maps[q]
				break
		for i in 3: p += axes[i] * (map[i][0] * x[i] + map[i][1] - x[i])
		out[n] = p
	return out


func _facts(b: String, tris: PackedVector3Array) -> Dictionary:
	"""What the worker says of a board that isn't a plain rectangle, and how far it all reaches along its own axes."""
	var facts := ctx.model.scale_facts(b)
	if facts.is_empty(): return {}
	var whole := [[INF, INF, INF], [-INF, -INF, -INF]]
	for i in 3:
		var a := _v3(facts.axes[i])
		for p in tris:
			whole[0][i] = minf(whole[0][i], p.dot(a))
			whole[1][i] = maxf(whole[1][i], p.dot(a))
		# the mesh lies a little inside a curve: where nothing sticks out, the shape's exact box
		for s in 2:
			if absf(whole[s][i] - facts.box[s][i]) < STICKS_OUT_MM: whole[s][i] = facts.box[s][i]
	facts["whole"] = whole
	return facts


func _board_edges(id: String, tris: PackedVector3Array) -> PackedVector3Array:
	var segs := ctx.model.edges(id)
	return segs if not segs.is_empty() or tris.is_empty() else Geo.feature_edges(tris)


func _prediction(box: Dictionary, anchor: Vector3, factors: Array, sources: Dictionary) -> Dictionary:
	"""Every board shown, scaled: one piece each in place of its mesh, and the wave from the anchor."""
	var pieces := []
	var all := PackedVector3Array()
	for b in sources:
		var own: Array = box.each.get(b, [box.lo, box.hi])
		var ref := _copy_anchor(box, b, anchor)
		var under: String = sources[b].facts.get("sits_on", "")
		if under != "" and not box.unit.boards.has(under): ref = _v3(sources[b].facts.foot)     # it grows from its seat
		var tris := scaled_points(sources[b].tris, box.axes, ref, factors, own, scale_features, sources[b].facts)
		var edges := scaled_points(sources[b].edges, box.axes, ref, factors, own, scale_features, sources[b].facts)
		all.append_array(tris)
		pieces.append({"tris": tris, "style": "draft", "line_color": Palette.DRAFT_EDGE, "body_id": b, "replace": true,
			"edges": edges})
	return {"pieces": pieces, "wave": {"origin": anchor, "tris": all, "is_new": false, "bodies": sources.keys(),
		"attach": "drafts"}}


func _copy_anchor(box: Dictionary, b: String, anchor: Vector3) -> Vector3:
	"""A linked copy that isn't scaled itself keeps its own corner where the scaled one keeps the anchor."""
	if box.unit.boards.has(b) or box.unit.boards.is_empty(): return anchor
	var picked: String = box.unit.boards[0]
	var was: Array = box.each.get(picked, [box.lo, box.hi])
	var own: Array = box.each.get(b, was)
	var out := Vector3.ZERO
	for i in 3:
		var x: float = anchor.dot(box.axes[i])
		var t: float = 0.0 if absf(was[1][i] - was[0][i]) < 1e-9 else (x - was[0][i]) / (was[1][i] - was[0][i])
		out += box.axes[i] * (own[0][i] + t * (own[1][i] - own[0][i]))
	return out


func _sources(box: Dictionary) -> Dictionary:
	var out := {}
	for b in box.unit.shown:
		if not box.each.has(b): continue
		var tris := ctx.model.triangles(b)
		out[b] = {"tris": tris, "edges": _board_edges(b, tris), "facts": _facts(b, tris)}
	return out


# ---------------------------------------------------------------- the handles

func _px_mm(at: Vector3) -> float:
	"""How many mm one pixel is, at `at`."""
	var cam_right: Vector3 = Geo.plane_basis(ctx.pick.ray(ctx.pick.project(at).screen).direction)[0]
	var a := ctx.pick.project(at)
	var b := ctx.pick.project(at + cam_right * 100.0)
	if a.behind or b.behind: return 1.0
	var px: float = a.screen.distance_to(b.screen)
	return 100.0 / px if px > 1e-3 else 1.0


func _draw(box: Dictionary, hover: Vector3i, factors := [1.0, 1.0, 1.0], anchor := Vector3.ZERO) -> void:
	"""The box's edges and a square at each handle, through whatever is in front; the hovered or dragged one larger."""
	var shown := box
	if factors != [1.0, 1.0, 1.0]:
		shown = box.duplicate()
		shown.lo = []
		shown.hi = []
		for i in 3:
			var c: float = anchor.dot(box.axes[i])
			var a: float = c + factors[i] * (box.lo[i] - c)
			var z: float = c + factors[i] * (box.hi[i] - c)
			shown.lo.append(minf(a, z))
			shown.hi.append(maxf(a, z))
	var lines := PackedVector3Array()
	for h: Vector3i in handles():
		if not _is_corner(h): continue
		for i in 3:
			if h[i] < 0:
				var other := h
				other[i] = 1
				lines.append_array([point_of(shown, h), point_of(shown, other)])
	var u: Vector3 = shown.axes[0]
	var v: Vector3 = shown.axes[1]
	for h: Vector3i in handles():
		var p := point_of(shown, h)
		var r := _px_mm(p) * MARK_PX * (1.8 if h == hover else 1.0)
		var view_dir: Vector3 = ctx.pick.ray(ctx.pick.project(p).screen).direction
		var basis := Geo.plane_basis(view_dir)
		u = basis[0]
		v = basis[1]
		var corners := [p + (u + v) * r, p + (u - v) * r, p + (-u - v) * r, p + (-u + v) * r]
		if _is_edge(h): corners = [p + u * r, p + v * r, p - u * r, p - v * r]     # an edge's handle is a diamond
		for k in 4: lines.append_array([corners[k], corners[(k + 1) % 4]])
	ctx.view.see_through(lines, Palette.SELECTED_LINE)


static func _rank(h: Vector3i) -> int:
	"""Where two handles meet on screen, the one that wins: a corner, then an edge, then a side."""
	return _nonzero(h).size()


func _handle_at(box: Dictionary, screen: Vector2) -> Vector3i:
	var best := Vector3i.ZERO
	var best_d := HANDLE_PX
	for h: Vector3i in handles():
		var s := ctx.pick.project(point_of(box, h))
		if s.behind: continue
		var d: float = s.screen.distance_to(screen)
		if d < best_d or (absf(d - best_d) < 1e-6 and _rank(h) > _rank(best)):
			best_d = d
			best = h
	return best


# ---------------------------------------------------------------- the gesture

func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if not state.is_empty():
		_drag(screen)
		return
	var hit := ctx.pick.hit(screen)
	var unit := _unit_at(hit.get("body", "") if hit.get("hit", false) else "")
	if unit.is_empty() and not _box.is_empty() and ctx.selection.ids().is_empty():
		unit = _box.unit if _handle_at(_box, screen) != Vector3i.ZERO else {}
	_box = box_of(unit) if not unit.is_empty() else {}
	if _box.is_empty():
		_hover = Vector3i.ZERO
		ctx.view.clear_see_through()
		ctx.view.hide_marker()
		return
	_hover = _handle_at(_box, screen)
	_draw(_box, _hover)
	if _hover != Vector3i.ZERO: ctx.view.marker({"hit": true, "point": point_of(_box, _hover), "snap": "endpoint"})
	else: ctx.view.hide_marker()


func click(screen: Vector2) -> void:
	if not state.is_empty():
		_drag(screen)
		_finish()
		return
	mouse_moved(screen)
	if _box.is_empty(): return
	if _hover == Vector3i.ZERO:
		if ctx.selection.ids().is_empty():          # pick it, as SketchUp does: its handles show
			ctx.selection.set_ids(_box.unit.targets)
			mouse_moved(screen)
		return
	forget_last()
	ctx.ui.clear_rejection()
	var anchor_h := -_hover
	state = {"box": _box, "handle": _hover, "anchor": point_of(_box, anchor_h), "grab": point_of(_box, _hover),
		"factor": 1.0, "sources": _sources(_box)}
	press_started(screen)
	ctx.ui.refresh_hint()


func release(screen: Vector2) -> void:
	if state.is_empty() or not press_released().get("drag", false): return
	_drag(screen)
	_finish()


func _drag(screen: Vector2) -> void:
	"""The factor from where the pointer is along the line from the anchor through the grabbed handle."""
	var a: Vector3 = state.anchor
	var d: Vector3 = state.grab - a
	if d.length() < 1e-9: return
	var t := _along(screen, a, d)
	var snapped := ctx.pick.point(screen, "")
	if not snapped.is_empty() and not snapped.get("body", "") in state.box.unit.shown:
		t = (snapped.point - a).dot(d) / d.length_squared()      # to a corner or an edge of something else
	state["factor"] = maxf(t, MIN_FACTOR)
	_show()


func _along(screen: Vector2, a: Vector3, d: Vector3) -> float:
	"""The point of the line a + t d nearest the pointer's ray: its t."""
	var ray := ctx.pick.ray(screen)
	var r: Vector3 = ray.direction
	var w: Vector3 = a - ray.origin
	var aa := d.dot(d)
	var b := d.dot(r)
	var c := r.dot(r)
	var den := aa * c - b * b
	if absf(den) < 1e-12: return float(state.get("factor", 1.0))
	return (b * r.dot(w) - c * d.dot(w)) / den


func _show() -> void:
	var factors := _factors(state.handle, state.factor)
	var pred := _prediction(state.box, state.anchor, factors, state.sources)
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	for piece in pred.pieces:
		tris.append_array(piece.tris)
		edges.append_array(piece.edges)
	ctx.view.preview(tris, "draft", edges)
	_draw(state.box, state.handle, factors, state.anchor)
	ctx.view.marker({"hit": true, "point": state.anchor + (state.grab - state.anchor) * state.factor, "snap": ""})
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func _finish() -> void:
	if absf(float(state.factor) - 1.0) < 1e-9:
		return                                  # no change yet: the gesture goes on (click-click)
	commit_scale(float(state.factor))


func typed(txt: String) -> void:
	if state.is_empty():
		amend_last(txt)
		return
	var f := factor_of(txt, state.box, state.handle)
	if f <= 0.0:
		ctx.ui.show_status("Type 2x, 50% or the finished size: Scale needs a size above zero")
		return
	commit_scale(f)


static func factor_of(txt: String, box: Dictionary, handle: Vector3i) -> float:
	"""2x, x2, 50%, or a finished size in mm (along the side, or from a corner or an edge the longest of its sides): the
	factor, else 0."""
	var t := txt.strip_edges().to_lower().replace(" ", "")
	if t.ends_with("%") and t.left(-1).is_valid_float(): return float(t.left(-1)) / 100.0
	if t.ends_with("x") and t.left(-1).is_valid_float(): return float(t.left(-1))
	if t.begins_with("x") and t.substr(1).is_valid_float(): return float(t.substr(1))
	if t.begins_with("*") and t.substr(1).is_valid_float(): return float(t.substr(1))
	if not t.is_valid_float(): return 0.0
	var i := _side_axis(handle)
	if _is_corner(handle):
		for k in 3:
			if box.hi[k] - box.lo[k] > box.hi[i] - box.lo[i]: i = k
	elif _is_edge(handle):
		var other: int = _nonzero(handle)[1]
		if box.hi[other] - box.lo[other] > box.hi[i] - box.lo[i]: i = other
	var size: float = box.hi[i] - box.lo[i]
	return float(t) / size if size > 1e-9 else 0.0


# ---------------------------------------------------------------- the op

func commit_scale(factor: float) -> void:
	var box: Dictionary = state.box
	var factors := _factors(state.handle, factor)
	var axes := []
	for a in box.axes: axes.append(Geo.arr3(a))
	var op := {"type": "scale", "targets": box.unit.targets.duplicate(), "anchor": Geo.arr3(state.anchor),
		"factors": factors, "axes": axes, "features": scale_features}
	var prediction := _prediction(box, state.anchor, factors, state.sources)
	ctx.ui.clear_rejection()
	var before := state.duplicate()
	op = ctx.document.append(op, prediction)
	if op.is_empty(): return
	remember_last(op["id"], before)
	state = {}
	_box = {}
	ctx.view.clear_see_through()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	"""2x, 50% or a size typed right after a scale: the same scale at that size, in its history step."""
	var was: Dictionary = last_action.get("before", {})
	if was.is_empty(): return {}
	var f := factor_of(txt, was.box, was.handle)
	if f <= 0.0 or absf(f - 1.0) < 1e-9: return {}
	var factors := _factors(was.handle, f)
	op["factors"] = factors
	return _prediction(was.box, was.anchor, factors, was.sources)
