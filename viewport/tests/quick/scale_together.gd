extends RefCounted
## H856 (T610): Scale on several boards at once: a tenon in its mortise, a row with a board beside it, a mirrored pair, a
## post cut by a rail, and two linked boards of which one is left out. The draft's ends and volume against FreeCAD's (P21),
## stretched, across two axes and evenly.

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


static func _bounds(tris: PackedVector3Array) -> AABB:
	var box := AABB(tris[0], Vector3.ZERO)
	for p in tris: box = box.expand(p)
	return box


func _models() -> Dictionary:
	"""name -> [ops, what is selected]"""
	var pull := func(id: String, body: String, n: Array, at: Array, size: Array, by: float) -> Array:
		return [{"id": "r" + id, "type": "rect", "plane": {"on": {"body": body, "normal": n, "point": at}}, "size": size},
			{"id": id, "type": "push_pull", "target": {"rect": "r" + id}, "distance": by}]
	return {
		"tenon": [harness._plank(1, Vector3.ZERO, Vector3(60, 40, 400)) + harness._plank(2, Vector3(60, 0, 100), Vector3(200, 40, 80))
			+ pull.call("mo", "b1", [1, 0, 0], [60, 12, 110], [16, 60], -30.0)
			+ pull.call("te", "b2", [-1, 0, 0], [60, 28, 110], [16, 60], 30.0), ["b1", "b2"]],
		"row": [harness._plank(1, Vector3.ZERO, Vector3(100, 50, 20)) + harness._plank(2, Vector3(200, 0, 0), Vector3(50, 210, 20)) + [
			{"id": "rw", "type": "move", "targets": ["b1"], "vector": [0, 80, 0], "copy": true, "count": 2, "new_ids": ["b3", "b4"]}],
			["b1", "b2", "b3", "b4"]],
		"mirrored": [harness._plank(1, Vector3(10, 0, 0), Vector3(100, 50, 20)) + [
			{"id": "m1", "type": "mirror", "targets": ["b1"], "new_ids": ["b2"], "plane": {"point": [0, 90, 0], "normal": [0, 1, 0]}}],
			["b1", "b2"]],
		"trimmed": [harness._plank(1, Vector3.ZERO, Vector3(60, 60, 300)) + harness._plank(2, Vector3(-50, 15, 100), Vector3(200, 30, 80)) + [
			{"id": "tr", "type": "solid", "kind": "trim", "targets": ["b2", "b1"], "cutters": 1, "follow": true}], ["b1", "b2"]],
		"copy left out": [harness._plank(1, Vector3(30, 10, 0), Vector3(100, 50, 20)) + harness._plank(2, Vector3(0, 300, 0), Vector3(80, 60, 20)) + [
			{"id": "cp", "type": "move", "targets": ["b1"], "vector": [40, 100, 60], "copy": true, "count": 1, "new_ids": ["b3"]}],
			["b1", "b2"]]}


func run() -> void:
	var was_features := Tool.scale_features
	Tool.scale_features = false
	var models := _models()
	for name in models: await _one(name, models[name][0], models[name][1])
	Tool.scale_features = was_features
	m.set_tool("select")


func _one(name: String, ops: Array, picked: Array) -> void:
	await harness._fresh("scale_together", ops)
	await harness._wait_confirm()
	await harness._view(Vector3(100, 100, 80), -30, -35, 1.2)
	for h in [Vector3i(1, 0, 0), Vector3i(1, 1, 0), Vector3i(1, 1, 1)]:
		m.set_tool("scale")
		m.sel.set_selection(picked)
		await harness._frames(2)
		var tool = m.tools["scale"]
		var box: Dictionary = tool.box_of(tool._unit_at(picked[0]))
		var note: String = tool._step_note(box, h) + tool._follow_note(box.unit)
		harness._ok("%s %s: the tip says linked copies follow only when one is left out" % [name, h],
			note.contains("linked copies") == (name == "copy left out") and not note.contains(ScaleTool.STEP_NOTE), note)
		var pieces: Array = tool._prediction(box, ScaleTool.point_of(box, -h), ScaleTool._factors(h, 1.5), tool._sources(box)).pieces
		await harness._click(ScaleTool.point_of(box, h))
		await harness._type("1.5x\n")
		await harness._wait_confirm()
		await harness._frames(4)
		var last: Array = m.doc.ops.filter(func(o): return o.get("type") == "scale")
		harness._ok("%s %s: one scale of them all" % [name, h], last.size() == 1 and last[0].targets.size() == picked.size(), last)
		var off := []
		for piece in pieces:
			var now: PackedVector3Array = m.pres.body_tris.get(piece.body_id, PackedVector3Array([Vector3.ZERO]))
			var want := _bounds(piece.tris)
			var got := _bounds(now)
			if want.position.distance_to(got.position) > 0.01 or want.end.distance_to(got.end) > 0.01 \
					or absf(_volume(piece.tris) / maxf(_volume(now), 1.0) - 1.0) > 0.001:
				off.append([piece.body_id, want, got, _volume(piece.tris), _volume(now)])
		harness._ok("%s %s: every board where the draft had it, as big" % [name, h], off.is_empty() and pieces.size() >= picked.size(), off)
		m.undo()                        # (the menu drops a repeat within 150 ms)
		await harness._wait_confirm()
		await harness._frames(12)
