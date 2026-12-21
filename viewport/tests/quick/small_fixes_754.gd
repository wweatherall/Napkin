extends RefCounted
## T68: a single typed profile run groups the ops for multiple picked faces.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var stock := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 20))
	stock.append_array(harness._plank(2, Vector3(300, 0, 0), Vector3(200, 120, 20)))
	await harness._fresh("profile group", stock)
	await harness._view(Vector3(250, 60, 20), 0, -75, 1.0)
	m.menus.pick_variant("fillet", "profile_cut")
	m.ui._profile_row.get_node("Profile cove").pressed.emit()
	await harness._click_at(Vector3(100, 60, 20))
	await harness._click_at(Vector3(400, 60, 20))
	var before: Array = m.doc.ops.duplicate(true)
	var rows_before: int = m.doc.model_history_tree.browse_rows({}).size()
	m.rejections.last_reject_note = ""
	await harness._type("5\n")
	await harness._wait_wave()
	var after: Array = m.doc.ops.duplicate(true)
	var run_ops := after.slice(before.size())
	harness._ok("a profile run cuts two bodies with two ops in one history row",
		run_ops.size() == 2 and run_ops.all(func(op): return op.type == "profile_cut" and not op.has("undo_group"))
		and run_ops[0].face.body != run_ops[1].face.body and m.rejections.last_reject_note == ""
		and m.doc.model_history_tree.browse_rows({}).size() == rows_before + 1, run_ops)
	m.undo()
	await harness._wait_wave()
	harness._ok("one Undo removes both profile ops", m.doc.ops == before, m.doc.ops)
	m.redo()
	await harness._wait_wave()
	harness._ok("one Redo restores both profile ops", m.doc.ops == after and m.rejections.last_reject_note == "", m.doc.ops)
	m.set_tool("select")
