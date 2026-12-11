extends RefCounted
## H376 (I103): One kind of group — group cuts from outside/inside and selected-boards cuts across groups.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 1. Three stacked boards in one group: from outside, a 40 mm cut reaches all three;
	#    inside the group, a 40 mm cut reaches only the drawn board.
	var stacked := (
		harness._plank(1, Vector3(0, 0, 0), Vector3(100, 80, 18))
		+ harness._plank(2, Vector3(0, 0, 18), Vector3(100, 80, 18))
		+ harness._plank(3, Vector3(0, 0, 36), Vector3(100, 80, 18))
		+ [{"id": "g1", "type": "make_assembly", "targets": ["b1", "b2", "b3"], "new_id": "a1"}]
	)
	await harness._fresh("groups", stacked)
	await harness._view(Vector3(50, 40, 54), -25, -55, 1.1)
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	var b3 := harness.id("b3")
	var full_vol := 100.0 * 80.0 * 18.0
	await harness._rect(Vector3(15, 25, 54), Vector3(35, 45, 54), "20,20")
	await harness._push(Vector3(25, 35, 54), Vector3(25, 35, 34), "-40")
	await harness._wait_wave()
	var after_group := harness._bodies()
	var cut_op: Dictionary = m.doc.ops.back()
	var reach_sorted: Array = cut_op.get("reach", []).duplicate()
	reach_sorted.sort()
	var expected_reach := [b1, b2, b3]
	expected_reach.sort()
	harness._ok("group cut sends reach for all three boards and cuts all three",
		reach_sorted == expected_reach
		and is_equal_approx(after_group[b3]["volume_mm3"], full_vol - 400.0 * 18.0)
		and is_equal_approx(after_group[b2]["volume_mm3"], full_vol - 400.0 * 18.0)
		and is_equal_approx(after_group[b1]["volume_mm3"], full_vol - 400.0 * 4.0),
		[cut_op, after_group])

	# Enter the group: a second 40 mm cut reaches only the top board (b3).
	m.sel.enter_context_of(b3)
	await harness._rect(Vector3(60, 25, 54), Vector3(80, 45, 54), "20,20")
	await harness._push(Vector3(70, 35, 54), Vector3(70, 35, 34), "-40")
	await harness._wait_wave()
	var after_inside := harness._bodies()
	harness._ok("inside the group, a 40 mm cut sends reach=[top] and cuts only the top board",
		m.doc.ops.back().get("reach", []) == [b3]
		and is_equal_approx(after_inside[b3]["volume_mm3"], after_group[b3]["volume_mm3"] - 400.0 * 18.0)
		and is_equal_approx(after_inside[b2]["volume_mm3"], after_group[b2]["volume_mm3"])
		and is_equal_approx(after_inside[b1]["volume_mm3"], after_group[b1]["volume_mm3"]),
		[m.doc.ops.back(), after_inside])

	# 2. Selected-boards cut across different groups: b3 (g1) and b2 (g2) are selected; b1 (g3) is below.
	var across := (
		harness._plank(1, Vector3(0, 0, 0), Vector3(100, 80, 18))
		+ harness._plank(2, Vector3(0, 0, 18), Vector3(100, 80, 18))
		+ harness._plank(3, Vector3(0, 0, 36), Vector3(100, 80, 18))
		+ [
			{"id": "ga1", "type": "make_assembly", "targets": ["b3"], "new_id": "a1"},
			{"id": "ga2", "type": "make_assembly", "targets": ["b2"], "new_id": "a2"},
			{"id": "ga3", "type": "make_assembly", "targets": ["b1"], "new_id": "a3"},
		]
	)
	await harness._fresh("groups_selected", across)
	await harness._view(Vector3(50, 40, 54), -25, -55, 1.1)
	b1 = harness.id("b1")
	b2 = harness.id("b2")
	b3 = harness.id("b3")
	m.sel.set_selection([b3, b2])
	await harness._rect(Vector3(35, 25, 54), Vector3(55, 45, 54), "20,20")
	await harness._push(Vector3(45, 35, 54), Vector3(45, 35, 34), "-40")
	await harness._wait_wave()
	var after_sel := harness._bodies()
	var sel_reach: Array = m.doc.ops.back().get("reach", []).duplicate()
	sel_reach.sort()
	var want_sel := [b2, b3]
	want_sel.sort()
	harness._ok("selected-boards cut across groups sends reach for the two selected boards and leaves the third untouched",
		sel_reach == want_sel
		and is_equal_approx(after_sel[b3]["volume_mm3"], full_vol - 400.0 * 18.0)
		and is_equal_approx(after_sel[b2]["volume_mm3"], full_vol - 400.0 * 18.0)
		and is_equal_approx(after_sel[b1]["volume_mm3"], full_vol),
		[m.doc.ops.back(), after_sel])

	# 3. Group button, Cmd+G, Ungroup, Make unique greyed, dashed blue outline, breadcrumb (H378).
	var three := (
		harness._plank(1, Vector3(0, 0, 0), Vector3(100, 50, 18))
		+ harness._plank(2, Vector3(0, 80, 0), Vector3(100, 50, 18))
		+ harness._plank(3, Vector3(200, 0, 0), Vector3(100, 50, 18))
	)
	await harness._fresh("groups_ui", three)
	await harness._view(Vector3(100, 50, 18), -25, -50, 1.4)
	b1 = harness.id("b1")
	b2 = harness.id("b2")
	b3 = harness.id("b3")
	m.sel.set_selection([b1, b2])
	harness._ok("Group button enables for two ungrouped boards", not m.ui.group_button.disabled, m.ui.group_button.tooltip_text)
	m.ui.group_button.pressed.emit()
	await harness._wait_wave()
	harness._ok("Group button groups the two selected boards",
		m.sel.body_assembly.get(b1, "") != "" and m.sel.body_assembly.get(b1, "") == m.sel.body_assembly.get(b2, "")
		and m.doc.ops.back().get("name", "") == "Group 1", [m.sel.body_assembly, m.doc.ops.back()])

	m.sel.set_selection([b1, b2])
	await harness._frames(2)
	var group_items: Array = m.menus.group_menu_items()
	harness._ok("selected group shows dashed blue outline", m.pres.selection_view._group_outline.mesh != null,
		m.pres.selection_view._group_outline.mesh)
	harness._ok("Group menu disables Group with reason and enables Ungroup on a selected group",
		m.ui.group_button.disabled and group_items[0].disabled and not group_items[0].tooltip.is_empty()
		and not group_items[1].disabled, group_items)
	await harness._shot("groups_selected")

	m.sel.enter_context_of(b1)
	await harness._frames(2)
	var trail_rows: Control = m.level_trail.get_child(0)
	var group_row: Button = trail_rows.get_child(-1)
	harness._ok("breadcrumb names the entered group 'Group 1' with a group icon",
		group_row.get_child(0).text == "Group 1" and group_row.get_child_count() >= 2
		and group_row.get_child(1) is TextureRect, [group_row.get_child(0).text, group_row.get_child_count()])
	await harness._key(KEY_ESCAPE)

	m.sel.set_selection([b1, b2])
	m.ui.pick_group(1)
	await harness._wait_wave()
	harness._ok("Ungroup from the Group menu ungroups them and clears the dashed outline",
		m.sel.body_assembly.get(b1, "") == "" and m.sel.body_assembly.get(b2, "") == ""
		and m.pres.selection_view._group_outline.mesh == null, m.sel.body_assembly)

	m.sel.set_selection([b1, b2])
	await harness._key_cmd(KEY_G)
	await harness._wait_wave()
	harness._ok("Cmd+G groups the two selected boards",
		m.sel.body_assembly.get(b1, "") != "" and m.sel.body_assembly.get(b1, "") == m.sel.body_assembly.get(b2, ""),
		m.sel.body_assembly)

	m.sel.set_selection([b3])
	var unique_item: Dictionary = m.menus.group_menu_items()[2]
	harness._ok("Make unique is greyed with its reason on a board with no copies",
		unique_item.disabled and "no copies" in unique_item.tooltip, unique_item)
