extends RefCounted
## H858 (T611): Scale on boards that aren't plain rectangles. An egg, an oval column with a hole and a cut in its side, a
## stretched hexagon, a square loft, two boards joined, and a round loft and an L-shaped sweep made with FreeCAD's Scale: the draft's ends, volume and corners
## against FreeCAD's (P21), for a side, an edge and a corner. The tip says beforehand which stretch is FreeCAD's Scale.

const Main := preload("res://main.gd")
const ScaleTool := preload("res://tools/scale_tool.gd")
const Tool := preload("res://tools/tool.gd")
const Harness := preload("res://tests/harness.gd")
const UP := [0, 0, 1]
var harness: Harness
var m: Main:
	get: return harness.m


static func _volume(tris: PackedVector3Array) -> float:
	var v := 0.0
	for i in range(0, tris.size(), 3): v += tris[i].dot(tris[i + 1].cross(tris[i + 2])) / 6.0
	return absf(v)


static func _apart(a: PackedVector3Array, b: PackedVector3Array) -> float:
	"""How far the farthest of `a` is from the nearest of `b`."""
	var worst := 0.0
	for p in a:
		var near := INF
		for q in b: near = minf(near, p.distance_to(q))
		worst = maxf(worst, near)
	return worst


static func _bounds(tris: PackedVector3Array) -> AABB:
	var box := AABB(tris[0], Vector3.ZERO)
	for p in tris: box = box.expand(p)
	return box


func _shapes() -> Dictionary:
	"""name -> [ops, the handles whose stretch is FreeCAD's Scale]"""
	var ground := {"origin": [0, 0, 0], "normal": UP}
	var column := [{"id": "r1", "type": "circle", "plane": ground, "radius": 40},
		{"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 120, "body": "b1"}]
	var every := [Vector3i(1, 0, 0), Vector3i(1, 1, 0), Vector3i(1, 1, 1)]
	return {
		"joined": [harness._plank(1, Vector3.ZERO, Vector3(120, 80, 40)) + harness._plank(2, Vector3(80, 20, 20), Vector3(120, 40, 60)) + [
			{"id": "un", "type": "solid", "kind": "union", "targets": ["b1", "b2"]}], every],
		"ball": [[{"id": "p1", "type": "revolve", "kind": "sphere", "center": [0, 0, 50], "diameter": 100.0, "normal": UP, "body": "b1"}], []],
		"column": [column + [
			{"id": "h1", "type": "hole", "face": {"body": "b1", "normal": UP, "point": [10, 0, 120]}, "center": [10, 0, 120],
				"diameter": 8.0, "depth_type": "through", "cut_type": "plain"},
			{"id": "r2", "type": "circle", "plane": {"on": {"body": "b1", "normal": [1, 0, 0], "point": [40, 0, 30]}}, "radius": 8},
			{"id": "p2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -12}], []],
		"hexagon": [[{"id": "r1", "type": "polygon", "plane": ground, "radius": 50, "sides": 6},
			{"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 40, "body": "b1"}], []],
		"square loft": [[{"id": "r1", "type": "rect", "plane": {"origin": [-50, -50, 0], "normal": UP}, "size": [100, 100]},
			{"id": "r2", "type": "rect", "plane": {"origin": [-20, -20, 120], "normal": UP}, "size": [40, 40]},
			{"id": "p1", "type": "loft", "sections": [{"rect": "r1"}, {"rect": "r2"}], "body": "b1"}], []],
		"loft": [[{"id": "r1", "type": "rect", "plane": {"origin": [-50, -50, 0], "normal": UP}, "size": [100, 100]},
			{"id": "r2", "type": "circle", "plane": {"origin": [0, 0, 120], "normal": UP}, "radius": 20},
			{"id": "p1", "type": "loft", "sections": [{"rect": "r1"}, {"rect": "r2"}], "body": "b1"}],
			[Vector3i(1, 0, 0), Vector3i(1, 1, 0)]],
		"sweep": [[{"id": "r1", "type": "rect", "plane": {"origin": [-10, -5, 0], "normal": UP}, "size": [20, 10]},
			{"id": "l1", "type": "line", "plane": {"origin": [0, 0, 0], "normal": [0, 1, 0]}, "end": [0, 0, 80]},
			{"id": "l2", "type": "line", "plane": {"origin": [0, 0, 80], "normal": [0, 1, 0]}, "end": [100, 0, 80]},
			{"id": "p1", "type": "sweep", "profile": {"rect": "r1"}, "path": ["l1", "l2"], "body": "b1"}],
			[Vector3i(1, 0, 0), Vector3i(1, 1, 0)]]}


func run() -> void:
	var was_features := Tool.scale_features
	Tool.scale_features = false
	var shapes := _shapes()
	for name in shapes: await _one(name, shapes[name][0], shapes[name][1])
	await _seated()
	Tool.scale_features = was_features
	m.set_tool("select")


func _seated() -> void:
	"""A ball that sits on another, scaled alone from a corner, grows from its seat, in the draft too (H861)."""
	await harness._fresh("scale_anything", [
		{"id": "p1", "type": "revolve", "kind": "sphere", "center": [0, 0, 50], "diameter": 100.0, "normal": UP, "body": "b1"},
		{"id": "p2", "type": "revolve", "kind": "sphere", "center": [0, 0, 130], "diameter": 60.0, "normal": UP, "body": "b2",
			"support": "b1", "ties": {"move_snap_ties": true, "move_unties": true}}])
	await harness._wait_confirm()
	m.set_tool("scale")
	m.sel.set_selection(["b2"])
	await harness._frames(2)
	var tool = m.tools["scale"]
	var box: Dictionary = tool.box_of(tool._unit_at("b2"))
	var h := Vector3i(1, 1, 1)
	var pieces: Array = tool._prediction(box, ScaleTool.point_of(box, -h), ScaleTool._factors(h, 1.5), tool._sources(box)).pieces
	await harness._click(ScaleTool.point_of(box, h))
	await harness._type("1.5x\n")
	await harness._wait_confirm()
	await harness._frames(4)
	var want := _bounds(pieces[0].tris)
	var got := _bounds(m.pres.body_tris.get("b2", PackedVector3Array([Vector3.ZERO])))
	harness._ok("a ball on a ball grows from its seat, in the draft and in FreeCAD", want.position.distance_to(got.position) < 0.8
		and want.end.distance_to(got.end) < 0.8 and absf(got.position.z - 100.0) < 0.8 and absf(got.size.x - 90.0) < 1.0, [want, got])


func _one(name: String, ops: Array, by_step: Array) -> void:
	await harness._fresh("scale_anything", ops)
	await harness._wait_confirm()
	await harness._view(Vector3(0, 0, 50), -30, -35, 0.8)
	harness._ok("%s: made" % name, m.pres.body_tris.has("b1") and not m.pres.scale_facts.get("b1", {}).is_empty(), m.pres.scale_facts)
	if not m.pres.body_tris.has("b1"): return
	for h in [Vector3i(1, 0, 0), Vector3i(1, 1, 0), Vector3i(1, 1, 1)]:
		m.set_tool("scale")
		m.sel.set_selection(["b1"])
		await harness._frames(2)
		var tool = m.tools["scale"]
		var box: Dictionary = tool.box_of(tool._unit_at("b1"))
		var said: bool = tool._step_note(box, h) != ""
		harness._ok("%s %s: the tip says beforehand what happens to its sizes" % [name, h], said == by_step.has(h), said)
		await harness._click(ScaleTool.point_of(box, h))
		harness._ok("%s %s: the handle takes the click" % [name, h], tool.in_gesture() and tool.state.get("handle", Vector3i.ZERO) == h, tool.state.get("handle"))
		var anchor: Vector3 = ScaleTool.point_of(box, -h)
		var pieces: Array = tool._prediction(box, anchor, ScaleTool._factors(h, 1.5), tool._sources(box)).pieces
		var draft: PackedVector3Array = pieces[0].tris
		var corners: PackedVector3Array = ScaleTool.scaled_points(m.pres.body_verts.get("b1", PackedVector3Array()), box.axes, anchor,
			ScaleTool._factors(h, 1.5), box.each["b1"], false, tool._facts("b1", m.pres.body_tris["b1"]))
		await harness._type("1.5x\n")
		await harness._wait_confirm()
		await harness._frames(4)
		var made: Array = m.doc.ops.filter(func(o): return o.get("type") == "scale")
		harness._ok("%s %s: one scale" % [name, h], made.size() == 1, m.doc.ops)
		var now: PackedVector3Array = m.pres.body_tris.get("b1", PackedVector3Array())
		var want := _bounds(draft)
		var got := _bounds(now)
		harness._ok("%s %s: the draft ends where FreeCAD's board does" % [name, h], want.position.distance_to(got.position) < 0.8
			and want.end.distance_to(got.end) < 0.8, [want, got])
		harness._ok("%s %s: and is as big" % [name, h], absf(_volume(draft) / _volume(now) - 1.0) < 0.01, [_volume(draft), _volume(now)])
		if name != "ball":              # (a ball has no corners, only where FreeCAD's seam starts)
			var off := _apart(corners, m.pres.body_verts.get("b1", PackedVector3Array()))
			# the cut in the column's side keeps its size while the side curves another way, so its mouth meets it a little off
			harness._ok("%s %s: every corner where FreeCAD put it" % [name, h], off < (0.5 if name == "column" else 0.05), off)
		m.undo()                        # (the menu drops a repeat within 150 ms)
		await harness._wait_confirm()
		await harness._frames(4)
