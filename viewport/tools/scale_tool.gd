extends "res://tools/tool.gd"
## Scale (S, T606, H846), as SketchUp's: handles on the selection's box. A corner scales evenly, thickness too; a side
## stretches along that one axis; the opposite corner or side stays put. Press and drag, or click and click (I43);
## type 2x, 50% or the finished size (along the side, or the longest side from a corner), during the gesture or
## right after it (`retype_op`). With nothing selected, a click on a board picks it (the unit a click stands for).
## One board's box is its own (its stock frame), so a board at an angle stretches along its own length; several share
## the red, green and blue box unless they all turn the same way. The middle of an edge of the box scales the two axes
## square to it, by one factor (H857): a cylinder gets thicker, a sphere becomes an egg.
## The draft moves a cut or hole together by its drawing's middle (worker/scale.py). Rectangular stock keeps
## its edge details. Other shapes grow whole. The tip says when FreeCAD's own Scale will take over (H858).
## Several boards at once keep fitting (H856): a tenon or a cut with another of them in it grows with them (`_mark_joints`),
## and a copy left out grows where it stands.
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
const STEP_NOTE := "After this stretch, edit the scale factor only"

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
			_size_note(state.box, state.handle) + _step_note(state.box, state.handle) + _follow_note(state.box.unit)]
	if _hover == Vector3i.ZERO or _box.is_empty(): return ""
	return _handle_word(_box, _hover) + _size_note(_box, _hover) + _step_note(_box, _hover) + _follow_note(_box.unit)


func _handle_word(box: Dictionary, h: Vector3i) -> String:
	if _is_corner(h): return "corner: scale evenly"
	if _is_edge(h):
		var two := _nonzero(h)
		return "edge: scale across %s and %s" % [_axis_word(box, two[0]), _axis_word(box, two[1])]
	return "side: stretch along %s" % _axis_word(box, _side_axis(h))


static func _size_axis(box: Dictionary, h: Vector3i) -> int:
	var longest := _side_axis(h)
	for i in _nonzero(h):
		if box.hi[i] - box.lo[i] > box.hi[longest] - box.lo[longest]: longest = i
	return longest


func _size_note(box: Dictionary, h: Vector3i) -> String:
	var note := ""
	if _is_corner(h) or _is_edge(h):
		var i := _size_axis(box, h)
		note = "\nType a size for %s (%s)" % [_axis_word(box, i), ctx.ui.format_length(box.hi[i] - box.lo[i])]
	if h.z != 0 and box.unit.boards.size() == 1:
		note += "\nThickness changes too" if _is_corner(h) or _is_edge(h) else "\nThickness changes"
	return note


func _step_note(box: Dictionary, h: Vector3i) -> String:
	"""Said beforehand: this stretch is FreeCAD's Scale (worker/scale_base.py), so the shape's own sizes go out of reach."""
	for b in box.unit.get("boards", []):
		var facts := ctx.model.scale_facts(b)
		if facts.is_empty(): continue
		var local := _local_factors(facts, box.axes, _factors(h, 2.0))
		if local.is_empty(): return "\nThis would skew a board. Try a corner."
		var letters := ""
		for i in 3:
			if local[i] != 1.0: letters += "xyz"[i]
		if box.unit.boards.size() > 1 and facts.get("cut_by", []).any(func(o): return box.unit.boards.has(o)): continue
		if facts.steps.has(letters): return "\n" + STEP_NOTE
	return ""


func _follow_note(unit: Dictionary) -> String:
	"""The tip says when linked copies scale too (rule 8: a copy is its family's shape, as Push/Pull's)."""
	for b in unit.get("boards", []):
		if ctx.selection.linked_copies(b).any(func(c): return not unit.boards.has(c)): return "\nits linked copies scale too"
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
	"""Scale in the board's own frame. For plain stock the selection box supplies that frame.
	A stretch that would skew a board gets a warning and the worker refuses it."""
	if not facts.is_empty():
		var each := _local_factors(facts, axes, factors)
		if not each.is_empty(): return _scaled_shape(points, anchor, each, facts, features)
	var plain := {"box": own, "axes": axes.map(Geo.arr3), "keeps": [], "rectangular": true}
	return _scaled_shape(points, anchor, factors, plain, features)


static func _v3(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[1]), float(a[2]))


static func _box_axis(facts: Dictionary, axes: Array, i: int) -> int:
	"""Which of the box's axes a board's own axis `i` lies along, or -1."""
	for j in 3:
		if absf(absf(_v3(facts.axes[i]).dot(axes[j])) - 1.0) < 1e-6: return j
	return -1


static func _local_factors(facts: Dictionary, axes: Array, factors: Array) -> Array:
	"""As in op_scale, an axis between two equally stretched directions takes their shared factor."""
	var local := []
	for a in facts.axes:
		var axis := _v3(a)
		var factor := 0.0
		for j in 3:
			if absf(axis.dot(axes[j])) <= 1e-6: continue
			if factor != 0.0 and factor != factors[j]: return []
			factor = factors[j]
		local.append(factor)
	return local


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
		if keep.get("meets", false):    # a joint goes with the boards; a round one keeps its size, its middle going with them
			var across := [0, 1, 2].filter(func(i): return i != int(keep.n))
			var stretched: bool = keep.get("round", false) and across.any(func(i): return absf(k[i] - k[across[0]]) > 1e-9)
			for i in 3:
				var middle: float = (keep.lo[i] + keep.hi[i]) * 0.5
				map.append([1.0, k[i] * middle + c[i] - middle] if stretched and i != int(keep.n) else [k[i], c[i]])
			maps.append(map)
			continue
		for i in 3:
			var spans: bool = keep.lo[i] <= lo[i] + GEOMETRY_TOLERANCE_MM and keep.hi[i] >= hi[i] - GEOMETRY_TOLERANCE_MM
			var mid: float = keep.at if i == int(keep.n) else (keep.lo[i] + keep.hi[i]) * 0.5
			if factors[i] == 1.0: map.append([1.0, 0.0])
			elif keep.has("touch"): map.append([1.0, k[i] * keep.touch[i] + c[i] - keep.touch[i]])
			elif features and even or spans and (not features or i == int(keep.n)): map.append([k[i], c[i]])
			else: map.append([1.0, kept.call(i, mid) - mid])
		maps.append(map)
	var out := PackedVector3Array()
	out.resize(points.size())
	for n in points.size():
		var p := points[n]
		var x := [p.dot(axes[0]), p.dot(axes[1]), p.dot(axes[2])]
		var map := []
		for q in maps.size():
			var keep: Dictionary = facts.keeps[q]
			var inside := true
			for i in 3: inside = inside and x[i] >= keep.lo[i] - IN_KEEP_MM and x[i] <= keep.hi[i] + IN_KEEP_MM
			if inside:
				map = maps[q]
				break
		for i in 3:
			var to: float = k[i] * x[i] + c[i]
			if not map.is_empty(): to = map[i][0] * x[i] + map[i][1]
			elif facts.get("rectangular", false): to = kept.call(i, x[i])
			p += axes[i] * (to - x[i])
		out[n] = p
	return out


func _facts(b: String, tris: PackedVector3Array) -> Dictionary:
	"""The worker’s dimensions and how far the finished board reaches along its own axes."""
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
	if box.unit.boards.size() > 1:
		if not ctx.selection.is_mirror_image(b):        # the shape they share grows about its own origin
			var at: Array = ctx.model.scale_facts(b).get("origin", ctx.model.stock_frame(b).get("origin", []))
			if at.size() == 3: return _v3(at)
		for c in ctx.selection.linked_copies(b):
			if box.unit.boards.has(c): picked = c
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
	if box.unit.boards.size() > 1: _mark_joints(box.unit.boards, out)
	return out


func _mark_joints(boards: Array, sources: Dictionary) -> void:
	"""`meets` on each cut or tenon with another of `boards` in it or round it (worker/scale_together.py `_joints`), on
	every copy of its board. A tenon that is a joint isn't something that sticks out: the board's whole box is without it."""
	var found := {}                     # board -> the places in `keeps` that are joints
	for b in boards:
		found[b] = []
		if not sources.has(b): continue
		var keeps: Array = sources[b].facts.get("keeps", [])
		for q in keeps.size():
			if not keeps[q].has("joint"): continue
			for o in boards:
				if o != b and sources.has(o) and _reaches_into(sources[o].tris, sources[b].facts.axes, keeps[q]):
					found[b].append(q)
					break
	for b in sources:
		var facts: Dictionary = sources[b].facts
		if facts.is_empty(): continue
		var cuts := []                 # a trim cuts where its cutter goes
		for o in facts.get("cut_by", []):
			if boards.has(o) and sources.has(o):
				var reach := _reach(sources[o].tris, facts.axes)
				cuts.append({"lo": reach[0], "hi": reach[1], "n": -1, "at": 0.0, "meets": true})
		var here: Array = found.get(b, []).duplicate()
		for c in ctx.selection.linked_copies(b): here.append_array(found.get(c, []))
		if here.is_empty():
			facts.keeps.append_array(cuts)
			continue
		facts["whole"] = facts.box.duplicate(true)
		for q in facts.keeps.size():
			var keep: Dictionary = facts.keeps[q]
			if here.has(q): keep["meets"] = true
			elif keep.get("joint", "") == "tenon":
				for i in 3:
					facts.whole[0][i] = minf(facts.whole[0][i], keep.lo[i])
					facts.whole[1][i] = maxf(facts.whole[1][i], keep.hi[i])
		facts.keeps.append_array(cuts)


static func _reach(tris: PackedVector3Array, axes: Array) -> Array:
	"""How far a board reaches along `axes`: [low, high]."""
	var out := [[INF, INF, INF], [-INF, -INF, -INF]]
	for i in 3:
		var a := _v3(axes[i])
		for p in tris:
			out[0][i] = minf(out[0][i], p.dot(a))
			out[1][i] = maxf(out[1][i], p.dot(a))
	return out


static func _reaches_into(tris: PackedVector3Array, axes: Array, keep: Dictionary) -> bool:
	"""Whether a board's box and a cut's or tenon's share more than a face."""
	var reach := _reach(tris, axes)
	for i in 3:
		if minf(reach[1][i], keep.hi[i]) - maxf(reach[0][i], keep.lo[i]) <= GEOMETRY_TOLERANCE_MM: return false
	return true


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
	for h: Vector3i in handles():
		var p := point_of(shown, h)
		var r := _px_mm(p) * MARK_PX * (1.8 if h == hover else 1.0)
		var view_dir: Vector3 = ctx.pick.ray(ctx.pick.project(p).screen).direction
		var basis := Geo.plane_basis(view_dir)
		var u: Vector3 = basis[0]
		var v: Vector3 = basis[1]
		var corners := [p + (u + v) * r, p + (u - v) * r, p + (-u - v) * r, p + (-u + v) * r]
		if _is_edge(h):
			r *= 1.3
			corners = [p + u * r, p + v * r, p - u * r, p - v * r]
		elif not _is_corner(h):
			corners = []
			for k in 12:
				var angle := TAU * k / 12
				corners.append(p + (u * cos(angle) + v * sin(angle)) * r)
		for k in corners.size(): lines.append_array([corners[k], corners[(k + 1) % corners.size()]])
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
	var f := _typed_factor(txt, state)
	if f > 0.0: commit_scale(f)


func _typed_factor(txt: String, gesture: Dictionary) -> float:
	var f := factor_of(txt, gesture.box, gesture.handle)
	if not is_finite(f) or f <= 1e-6:
		ctx.ui.show_rejection("Scale needs more than 0. Type 2x, 50% or the finished size.")
		return 0.0
	if absf(f - 1.0) <= 1e-12:
		ctx.ui.show_rejection("That's the same size")
		return 0.0
	return f


static func factor_of(txt: String, box: Dictionary, handle: Vector3i) -> float:
	"""2x, x2, 50%, or a finished size in mm (along the side, or from a corner or an edge the longest of its sides): the
	factor, else 0."""
	var t := txt.strip_edges().to_lower().replace(" ", "")
	if t.ends_with("%") and t.left(-1).is_valid_float(): return float(t.left(-1)) / 100.0
	if t.ends_with("x") and t.left(-1).is_valid_float(): return float(t.left(-1))
	if t.begins_with("x") and t.substr(1).is_valid_float(): return float(t.substr(1))
	if t.begins_with("*") and t.substr(1).is_valid_float(): return float(t.substr(1))
	if not t.is_valid_float(): return 0.0
	var i := _size_axis(box, handle)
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
	var f := _typed_factor(txt, was)
	if f == 0.0: return {}
	var factors := _factors(was.handle, f)
	op["factors"] = factors
	return _prediction(was.box, was.anchor, factors, was.sources)
