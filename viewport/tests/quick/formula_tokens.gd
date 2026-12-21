extends "res://tests/quick/tape_links.gd"
## A formula keeps its coloured ends when the tape takes the keyboard away from the cell.

func run() -> void:
	await _check_formula()
	# Properties survives model switches and can cover the next section's profile editor.
	m.set_tool("rect")
	m.properties_panel.hide()
	m.sel.set_selection([])
	await harness._frames(1)
	harness._ok("formula test leaves Properties closed and keyboard focus free",
		not m.properties_panel.visible and m.get_viewport().gui_get_focus_owner() == null)


func _check_formula() -> void:
	await harness._fresh("formula_tokens", _boards() + harness._plank(4, Vector3(80, 120, 0), Vector3(60, 60, 18)))
	await harness._view(Vector3(260, 70, 0), -30, -50, 0.75)
	var panel = m.properties_panel
	var cell := await _select_cell("b3", 0, 1)
	harness._ok("formula size cell is available", cell != null)
	if cell == null: return
	var target: Dictionary = panel.tape_target
	var row: Dictionary = panel._native_row(target.object, target.property)
	var edit := {"body": target.body, "object": target.object, "property": target.property,
		"expected": {"value": row.value, "expression": row.expression}, "mode": "token", "value": ""}
	m.doc.add_op("property_edit", edit.merged({"token": "TapeGap", "tape": {
		"a": {"body": "b1", "point": [200, 0, 18]}, "b": {"body": "b2", "point": [300, 0, 18]}}}))
	m.doc.add_op("property_edit", edit.merged({"token": "TapeRail", "tape": {
		"a": {"body": "b4", "point": [80, 120, 18]}, "b": {"body": "b4", "point": [140, 120, 18]}}}))
	edit.mode = "expression"
	edit.value = "TapeGap.Distance - TapeRail.Distance / 2"
	m.doc.add_op("property_edit", edit)
	await harness._wait_confirm()
	await harness._wait_properties()
	# A different VarSet traversal must not exchange the colours.
	var links: Array = panel._tape_links(target.object, target.property)
	panel.data.summary.tape_links.reverse()
	harness._ok("reference order survives reversed snapshot", links.size() == 2
		and links == panel._tape_links(target.object, target.property), links)
	panel.data.summary.tape_links.reverse()
	cell = await _start("b3", 0, 1)
	if cell == null:
		harness._ok("formula cell is available for Tape", false)
		return
	var lights = m.pres._token_lights
	var formula = panel.summary.find_child("formula_size_x", true, false)
	harness._ok("armed formula shows both pairs after losing focus", panel.tape_armed and not cell.has_focus() and not panel.tape_cursor.is_empty()
		and formula != null and lights != null and lights.get_child_count() == 4, lights)
	if lights != null and lights.get_child_count() == 4 and formula != null:
		for i in 2:
			var chip = formula.get_node("tokens/token_%d" % i)
			var style = chip.get_theme_stylebox("panel")
			harness._ok("rounded reference %d matches both markers" % i, style.corner_radius_top_left > 0
				and style.border_color == lights.get_child(i * 2).get_meta("colour")
				and style.border_color == lights.get_child(i * 2 + 1).get_meta("colour"), style)
	await harness._frames(3)
	await harness._shot("formula_armed")
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc clears the formula target, cursor and markers", not panel.tape_armed
		and panel.tape_target.is_empty() and panel.tape_cursor.is_empty() and m.pres._token_lights == null)
