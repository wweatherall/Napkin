extends RefCounted
## H732 / T510: grouped undo step for Guide copies (5x, /5, retyped 3x) and general Document grouping.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _guide_ops() -> Array:
	return m.doc.ops.filter(func(op): return op.type == "guide")


func _step_rows() -> Array:
	return m.doc.model_history_tree.browse_rows({}).filter(func(row): return not row.branch and row.id != "")


func _place_guide_copies(count_txt: String) -> void:
	await harness._click_at(Vector3(100, 0, 20))
	await harness._drag_to(Vector3(100, 80, 20), 3)
	await harness._type("100\n")
	await harness._type(count_txt + "\n")


func run() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(600, 400, 20))
	await harness._fresh("guide_undo", ops, true)
	m.set_units("mm:0.1")
	await harness._view(Vector3(300, 200, 20), 0, -75, 0.9)
	await harness._key(KEY_T)
	harness._ok("T activates Guide", m.tool == "guide", m.tool)

	var base_ops := _guide_ops().size()
	var base_rows := _step_rows().size()

	# 1. Guide + 5x: one Undo removes all 5, one Redo restores all 5, history shows one row.
	await _place_guide_copies("5x")
	var five := _guide_ops()
	harness._ok("5x creates five guide ops without leaking undo_group into ops",
		five.size() == base_ops + 5 and five.all(func(op): return not op.has("undo_group")),
		five)
	harness._ok("history panel shows one row for guide + 5x",
		_step_rows().size() == base_rows + 1, _step_rows())
	m.undo()
	harness._ok("one Undo removes all five guides from 5x",
		_guide_ops().size() == base_ops, _guide_ops().size())
	m.redo()
	harness._ok("one Redo brings all five guides from 5x back",
		_guide_ops().size() == base_ops + 5, _guide_ops().size())

	# 2. Retyping 3x replaces the copies inside the same single history step.
	await harness._type("3x\n")
	harness._ok("retyping 3x replaces 5x with three guides in one history row",
		_guide_ops().size() == base_ops + 3 and _step_rows().size() == base_rows + 1,
		[_guide_ops().size(), _step_rows().size()])
	m.undo()
	harness._ok("one Undo removes all three retyped guides",
		_guide_ops().size() == base_ops, _guide_ops().size())
	m.redo()
	harness._ok("one Redo brings all three retyped guides back",
		_guide_ops().size() == base_ops + 3, _guide_ops().size())

	# 3. Guide + /5: one Undo removes all 5, one Redo restores all 5, history shows one row.
	await harness._fresh("guide_undo_div", ops, true)
	await harness._view(Vector3(300, 200, 20), 0, -75, 0.9)
	await harness._key(KEY_T)
	base_ops = _guide_ops().size()
	base_rows = _step_rows().size()
	await _place_guide_copies("/5")
	harness._ok("/5 creates five guide ops in one history row",
		_guide_ops().size() == base_ops + 5 and _step_rows().size() == base_rows + 1,
		[_guide_ops().size(), _step_rows().size()])
	m.undo()
	harness._ok("one Undo removes all five guides from /5",
		_guide_ops().size() == base_ops, _guide_ops().size())
	m.redo()
	harness._ok("one Redo brings all five guides from /5 back",
		_guide_ops().size() == base_ops + 5, _guide_ops().size())

	# 4. General Document grouping API (independent of Guide tool).
	await harness._fresh("guide_undo_gen", ops, true)
	var before_gen := m.doc.ops.size()
	var before_gen_rows := _step_rows().size()
	m.doc.begin_undo_group()
	m.doc.add_op("guide", {"point": [0, 10, 20], "direction": [1, 0, 0]}, false)
	m.doc.add_op("guide", {"point": [0, 20, 20], "direction": [1, 0, 0]}, false)
	m.doc.end_undo_group()
	harness._ok("begin_undo_group/end_undo_group collapses multiple ops into one row",
		m.doc.ops.size() == before_gen + 2 and _step_rows().size() == before_gen_rows + 1,
		[m.doc.ops.size() - before_gen, _step_rows().size() - before_gen_rows])
	m.undo()
	harness._ok("one Undo takes back the whole general undo group",
		m.doc.ops.size() == before_gen, m.doc.ops.size() - before_gen)
	m.redo()
	harness._ok("one Redo brings back the whole general undo group",
		m.doc.ops.size() == before_gen + 2, m.doc.ops.size() - before_gen)
