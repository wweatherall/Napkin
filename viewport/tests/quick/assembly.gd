extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 5c. Assemblies you enter (T20, I32): select two boards, Cmd+G, move them as one, enter, draw inside, leave
	await harness._fresh("assembly", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + harness._plank(2, Vector3(0, 100, 0), Vector3(100, 50, 18))
		+ harness._plank(3, Vector3(300, 0, 0), Vector3(100, 50, 18)))
	await harness._view(Vector3(200, 75, 0), -25, -50, 1.4)
	await harness._key(KEY_SPACE)
	await harness._click_at(Vector3(50, 25, 18))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(50, 125, 18))
	await harness._key_state(KEY_SHIFT, false)
	harness._ok("Select: click, then Shift-click adds", m.sel.selection == [harness.id("b1"), harness.id("b2")], m.sel.selection)
	await harness._key_cmd(KEY_G)
	await harness._wait_wave()
	harness._ok("Cmd+G makes an assembly of them", m.sel.body_assembly.get(harness.id("b1"), "") != "" and m.sel.body_assembly[harness.id("b1")] == m.sel.body_assembly.get(harness.id("b2"), "")
		and m.sel.body_assembly.get(harness.id("b3"), "") == "", m.sel.body_assembly)
	harness._ok("from outside, a board stands for its assembly", m.sel.unit_of(harness.id("b1"))["bodies"].size() == 2, m.sel.unit_of(harness.id("b1")))
	m.set_tool("move")
	await harness._grab(Vector3(50, 25, 18))
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(50, 25, 60), 6)
	await harness._type("100\n")
	await harness._wait_wave()
	harness._ok("moving one of its boards moves the whole assembly", harness._bbox(harness.id("b1"))[2] == 100.0 and harness._bbox(harness.id("b2"))[2] == 100.0 and harness._bbox(harness.id("b3"))[2] == 0.0,
		[harness._bbox(harness.id("b1")), harness._bbox(harness.id("b2")), harness._bbox(harness.id("b3"))])
	m.set_tool("select")
	await harness._double_click_at(Vector3(50, 25, 118))
	harness._ok("double-click enters the assembly", m.sel.context == "assembly:" + m.sel.body_assembly[harness.id("b1")] and not m.sel.in_context(harness.id("b3")), m.sel.context)
	m.set_tool("rect")
	await harness._rect(Vector3(20, 10, 118), Vector3(60, 40, 118), "40,30")
	await harness._push(Vector3(40, 25, 118), Vector3(40, 25, 108), "-18")
	await harness._wait_wave()
	harness._ok("inside, a hole on its board works", harness._bodies()[harness.id("b1")]["volume_mm3"] == 100.0 * 50 * 18 - 40 * 30 * 18, harness._bodies()[harness.id("b1")]["volume_mm3"])
	await harness._key(KEY_ESCAPE)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc leaves", m.sel.context == "", m.sel.context)
	# Copying a whole assembly (I47): the copy is a new assembly of linked copies; rows are checked in assembly_row.gd
	m.set_tool("move")
	var before := m.doc.ops.size()
	await harness._grab(Vector3(50, 25, 118))
	await harness._key(KEY_ALT)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(150, 25, 118), 6)
	await harness._type("500\n")
	await harness._wait_wave()
	var made: Array = m.doc.ops.back().get("new_ids", [])
	var old_aid: String = m.sel.body_assembly.get(harness.id("b1"), "")
	var new_aid: String = m.sel.body_assembly.get(made[0], "") if made.size() == 2 else ""
	harness._ok("copying an assembly makes a new assembly of its boards", m.doc.ops.size() == before + 1 and new_aid != "" and new_aid != old_aid
		and m.sel.body_assembly.get(made[1], "") == new_aid and m.sel.unit_of(harness.id("b1"))["bodies"].size() == 2, [m.doc.ops.back(), m.sel.body_assembly])
	var sel := m.sel
	sel.enter_context_of(harness.id("b1"))
	sel.set_selection([harness.id("b1"), harness.id("b2")])
	harness._ok("H917: inside a linked group the reason explains why grouping would leave copies behind",
		sel.group_block_reason().contains("linked"), sel.group_block_reason())
	sel.leave_context()
	# Ungroup (T238): Shift+Cmd+G on an assembly takes its boards out where they are, and the assembly goes
	m.set_tool("select")
	var count_assemblies := func() -> int:
		var ids := {}
		for b in m.sel.body_assembly: if m.sel.body_assembly[b] != "": ids[m.sel.body_assembly[b]] = true
		return ids.size()
	var before_assemblies: int = count_assemblies.call()
	var b1_box: Array = harness._bbox(harness.id("b1"))
	await harness._click_at(Vector3(50, 25, 118))
	harness._ok("a click selects the whole assembly", m.sel.selection.size() == 2, m.sel.selection)
	await harness._key_cmd_shift(KEY_G)
	await harness._wait_wave()
	harness._ok("Shift+Cmd+G ungroups it: one assembly fewer", count_assemblies.call() == before_assemblies - 1
		and m.sel.body_assembly.get(harness.id("b1"), "") == "" and m.sel.body_assembly.get(harness.id("b2"), "") == ""
		and m.doc.ops.back()["type"] == "ungroup", [m.sel.body_assembly, m.doc.ops.back()])
	harness._ok("its boards stay where they were", harness._bbox(harness.id("b1")) == b1_box, [b1_box, harness._bbox(harness.id("b1"))])
	harness._ok("a board stands for itself again", m.sel.unit_of(harness.id("b1"))["bodies"].size() == 1, m.sel.unit_of(harness.id("b1")))

	await _nested_groups()


func _nested_groups() -> void:
	var sel := m.sel
	var doc := m.doc
	var files := m.files
	var boards := []
	for i in 3: boards += harness._plank(i + 1, Vector3(0, 100 * i, 0), Vector3(100, 50, 18))
	await harness._fresh("nested_groups", boards, true)
	await harness._view(Vector3(50, 125, 0), -25, -50, 1.4)
	await harness._tool("select")
	await harness._key_cmd(KEY_A)
	await harness._key_cmd(KEY_G)
	await harness._wait_confirm()
	var first := harness.id("b1")
	var second := harness.id("b2")
	var third := harness.id("b3")
	var outer: String = sel.body_assembly[first]
	await harness._double_click_at(Vector3(50, 25, 18))
	await harness._click_at(Vector3(50, 25, 18))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(50, 125, 18))
	await harness._key_state(KEY_SHIFT, false)
	await harness._key_cmd(KEY_G)
	await harness._wait_confirm()
	var inner: String = sel.body_assembly[first]
	var nested := func() -> bool:
		return inner != outer and sel.groups_of(first) == [outer, inner] and sel.groups_of(second) == [outer, inner] and sel.groups_of(third) == [outer]
	harness._ok("H917: Cmd+G inside selects the new child and leaves the third board outside it", nested.call()
		and sel.context_assembly() == outer and sel.selection == [first, second], [sel.selection, sel.context, sel.groups_of(first)])
	m.undo()
	await harness._wait_confirm()
	harness._ok("H917: Undo removes only the child", sel.groups_of(first) == [outer], sel.groups_of(first))
	m.redo()
	await harness._wait_confirm()
	harness._ok("H917: Redo restores the child", nested.call(), sel.groups_of(first))
	var path: String = doc.model_path
	files.switch_model(doc.out_dir.path_join("quick_shared.FCStd"), true)
	await harness._wait_model()
	files.switch_model(path)
	await harness._wait_model(path)
	await harness._wait_confirm()
	harness._ok("H917: both levels reopen", nested.call(), sel.groups_of(first))
	m.undo()
	await harness._wait_confirm()
	harness._ok("H917: Undo after reopen keeps the parent", sel.groups_of(first) == [outer], sel.groups_of(first))
	m.redo()
	await harness._wait_confirm()
	sel.set_selection([first, second, third])
	await harness._key_cmd_shift(KEY_G)
	await harness._wait_confirm()
	harness._ok("H917: Ungroup leaves the child together and all three selected", sel.groups_of(first) == [inner]
		and sel.groups_of(second) == [inner] and sel.groups_of(third).is_empty() and sel.selection.size() == 3, [sel.selection, sel.groups_of(first)])
