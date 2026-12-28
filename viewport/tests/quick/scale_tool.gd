extends RefCounted
## H846 (T606): Scale in the window. A side's handle stretches a board with a pocket; the pocket keeps its size
## (P21: the draft's volume and box against FreeCAD's). 2x typed right after redoes it in its history step. A corner
## at 50% with "Scale holes and roundings as well" on scales everything evenly. Shot: scale_stretched.

const Main := preload("res://main.gd")
const ScaleTool := preload("res://tools/scale_tool.gd")
const Tool := preload("res://tools/tool.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


static func _volume(tris: PackedVector3Array) -> float:
	var v := 0.0
	for i in range(0, tris.size(), 3): v += tris[i].dot(tris[i + 1].cross(tris[i + 2])) / 6.0
	return absf(v)


static func _bounds(tris: PackedVector3Array) -> Array:
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for p in tris:
		lo = lo.min(p)
		hi = hi.max(p)
	return [snappedf(lo.x, 0.01), snappedf(lo.y, 0.01), snappedf(lo.z, 0.01), snappedf(hi.x, 0.01), snappedf(hi.y, 0.01),
		snappedf(hi.z, 0.01)]


func _scales() -> Array:
	return m.doc.ops.filter(func(o): return o.get("type") == "scale")


func _handles_and_factors() -> void:
	"""H857: the handles and what each one scales, without a window: 8 corners, 12 edges, 6 sides."""
	var hs := ScaleTool.handles()
	var edges := hs.filter(func(h): return ScaleTool._is_edge(h))
	harness._ok("26 handles: 8 corners, 12 edges, 6 sides", hs.size() == 26 and edges.size() == 12, [hs.size(), edges.size()])
	harness._ok("an edge scales the two axes square to it, by one factor", ScaleTool._factors(Vector3i(1, 1, 0), 2.0) == [2.0, 2.0, 1.0]
		and ScaleTool._factors(Vector3i(0, -1, 1), 0.5) == [1.0, 0.5, 0.5], [ScaleTool._factors(Vector3i(1, 1, 0), 2.0)])
	harness._ok("a side stretches one axis, a corner all three", ScaleTool._factors(Vector3i(0, 0, -1), 3.0) == [1.0, 1.0, 3.0]
		and ScaleTool._factors(Vector3i(-1, 1, 1), 2.0) == [2.0, 2.0, 2.0])
	var box := {"lo": [0.0, 0.0, 0.0], "hi": [400.0, 100.0, 18.0]}
	harness._ok("a typed size across an edge is for its longer side", absf(ScaleTool.factor_of("300", box, Vector3i(1, 1, 0)) - 0.75) < 1e-9
		and absf(ScaleTool.factor_of("50", box, Vector3i(0, 1, 1)) - 0.5) < 1e-9,
		[ScaleTool.factor_of("300", box, Vector3i(1, 1, 0)), ScaleTool.factor_of("50", box, Vector3i(0, 1, 1))])


func run() -> void:
	_handles_and_factors()
	var ops := harness._plank(1, Vector3.ZERO, Vector3(400, 100, 18)) + [
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [40, 30, 18]}}, "size": [40, 40]},
		{"id": "p2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -10}]
	await harness._fresh("scale_tool", ops)
	await harness._view(Vector3(300, 50, 0), -30, -35, 1.4)
	var was_features := Tool.scale_features
	Tool.scale_features = false
	harness._ok("scale toolbar button exists", m.ui.tool_buttons.has("scale"))
	m.set_tool("scale")
	m.sel.set_selection(["b1"])
	await harness._frames(2)

	# 1. The right end's handle: drag shows the factor, 1.5x typed makes it 600 long, the pocket its own size
	await harness._click(Vector3(400, 50, 9))
	var tool = m.tools["scale"]
	harness._ok("a side's handle starts the stretch, the left end stays", tool.in_gesture()
		and tool.state.get("handle", Vector3i.ZERO) == Vector3i(1, 0, 0), tool.state.get("handle"))
	await harness._mouse_to(Vector3(600, 50, 9))
	harness._ok("dragging the end out to 600 shows 1.5×", absf(float(tool.state.get("factor", 0.0)) - 1.5) < 0.05,
		tool.state.get("factor"))
	var before := PackedVector3Array(m.pres.body_tris.get("b1", PackedVector3Array()))
	var box: Dictionary = tool.state.get("box", {})
	var draft := ScaleTool.scaled_points(before, box.axes, Vector3.ZERO, [1.5, 1.0, 1.0], [box.lo, box.hi], false)
	await harness._type("1.5x\n")
	await harness._wait_confirm()
	await harness._frames(4)
	var made := _scales()
	harness._ok("1.5x typed makes one scale op about the left end's middle", made.size() == 1 and made[0].factors == [1.5, 1.0, 1.0]
		and Vector3(made[0].anchor[0], made[0].anchor[1], made[0].anchor[2]).distance_to(Vector3(0, 50, 9)) < 1e-6, made)
	harness._ok("the board is 600 long", harness._bbox("b1") == [0.0, 0.0, 0.0, 600.0, 100.0, 18.0], harness._bbox("b1"))
	var got: float = float(harness._bodies().get("b1", {}).get("volume_mm3", 0.0))
	var want := 600.0 * 100.0 * 18.0 - 40.0 * 40.0 * 10.0
	harness._ok("its pocket keeps its size (FreeCAD's volume)", absf(got - want) < 1.0, [got, want])
	harness._ok("P21: the draft's volume and box are FreeCAD's", absf(_volume(draft) - got) < 1.0
		and _bounds(draft) == harness._bbox("b1"), [_volume(draft), got, _bounds(draft), harness._bbox("b1")])
	var pocket_at := 1e9
	var tris: PackedVector3Array = m.pres.body_tris.get("b1", PackedVector3Array())
	for p in tris:
		if absf(p.z - 8.0) < 1e-3: pocket_at = minf(pocket_at, p.x)
	harness._ok("the pocket stays 40 from the left end", absf(pocket_at - 40.0) < 0.01, pocket_at)
	await harness._shot("scale_stretched")

	# 2. 2x typed right after: the same scale at twice, in its history step
	var id: String = made[0].id
	await harness._type("2x\n")
	await harness._wait_confirm()
	await harness._frames(4)
	made = _scales()
	harness._ok("2x typed after redoes the same scale", made.size() == 1 and made[0].id == id
		and made[0].factors == [2.0, 1.0, 1.0], made)
	harness._ok("the board is 800 long", harness._bbox("b1") == [0.0, 0.0, 0.0, 800.0, 100.0, 18.0], harness._bbox("b1"))

	# 3. A corner at 50% with the preference on: everything halves, thickness and pocket too, the far corner stays
	Tool.scale_features = true
	m.sel.set_selection(["b1"])
	await harness._frames(2)
	await harness._click(Vector3(800, 100, 18))
	harness._ok("a corner's handle scales evenly", tool.in_gesture()
		and tool.state.get("handle", Vector3i.ZERO) == Vector3i(1, 1, 1), tool.state.get("handle"))
	harness._ok("before committing a corner, the tip names thickness and the typed axis",
		tool.tip().contains("Thickness") and tool.tip().contains("red"), tool.tip())
	await harness._mouse_to(Vector3(900, 125, 22))
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape halfway leaves the first stretch intact", not tool.in_gesture() and _scales().size() == 1
		and harness._bbox("b1")[3] == 800, _scales())
	m.sel.set_selection(["b1"])
	await harness._click(Vector3(800, 100, 18))
	await harness._type("50%\n")
	await harness._wait_confirm()
	await harness._frames(4)
	made = _scales()
	harness._ok("50% at a corner sends 0.5 each way, holes and roundings too", made.size() == 2
		and made[1].factors == [0.5, 0.5, 0.5] and made[1].get("features", false), made)
	harness._ok("the board is 400 × 50 × 9 from its first corner", harness._bbox("b1") == [0.0, 0.0, 0.0, 400.0, 50.0, 9.0],
		harness._bbox("b1"))
	got = float(harness._bodies().get("b1", {}).get("volume_mm3", 0.0))
	want = (800.0 * 100.0 * 18.0 - 40.0 * 40.0 * 10.0) / 8.0
	harness._ok("its pocket halves with it", absf(got - want) < 1.0, [got, want])

	Tool.scale_features = false
	await _group_edge()
	Tool.scale_features = was_features
	m.set_tool("select")


func _group_edge() -> void:
	"""H852: two boards in different directions share a box. One has a hole right in the middle."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + [
		{"id": "h1", "type": "hole", "face": {"body": "b1", "normal": [0, 0, 1], "point": [100, 50, 18]},
			"center": [100, 50, 18], "diameter": 20, "depth_type": "through", "cut_type": "plain"},
		{"id": "t1", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0], "axis": [0, 0, 1], "angle": 30}]
	ops += harness._plank(2, Vector3(300, 0, 0), Vector3(100, 100, 18))
	ops.append({"id": "g1", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "A1"})
	await harness._fresh("scale_edge", ops)
	await harness._view(Vector3(200, 100, 0), -30, -35, 1.2)
	m.set_tool("scale")
	m.sel.set_selection(["A1"])
	await harness._frames(2)
	var tool = m.tools["scale"]
	var box: Dictionary = tool.box_of(tool._unit_at("b1"))
	var h := Vector3i(1, 1, 0)
	await harness._click(ScaleTool.point_of(box, h))
	harness._ok("an edge takes two axes, leaving thickness alone", tool.state.get("handle") == h
		and not tool.tip().contains("Thickness"), tool.tip())
	var predicted: Dictionary = tool._prediction(box, ScaleTool.point_of(box, -h), [2.0, 2.0, 1.0], tool._sources(box))
	await harness._type("2x\n")
	await harness._wait_confirm()
	var made := _scales()
	harness._ok("one stretch of the whole group from the opposite edge",
		made.size() == 1 and made[0].targets == ["A1"] and made[0].factors == [2.0, 2.0, 1.0], made)
	for piece in predicted.pieces:
		var got: PackedVector3Array = m.pres.body_tris[piece.body_id]
		harness._ok("group edge: draft agrees with the finished %s including its cuts" % piece.body_id,
			_bounds(piece.tris) == _bounds(got) and absf(_volume(piece.tris) - _volume(got)) < 2.0,
			[_bounds(piece.tris), _bounds(got), _volume(piece.tris), _volume(got)])
