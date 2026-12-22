extends RefCounted
## H760 (T468): Move/Copy along a locked world axis, typed world vectors `[x,y,z]` / `x,y,z`,
## and an editable world spacing vector for rows in Properties, all tested in inches.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const INCH := 25.4
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await _axis_locked_copy_inches()
	await _typed_world_vector_inches()
	await _properties_row_spacing_inches()


func _set_inches() -> void:
	m.measure.set_units("frac_in:1/16")
	await harness._frames(2)


func _row_ys_and_xs(ids: Array) -> Array:
	var rows := []
	for bid in ids:
		var bb := harness._bbox(bid)
		rows.append([bid, Vector3(bb[0], bb[1], bb[2])])
	rows.sort_custom(func(a, b): return a[1].y < b[1].y)
	return rows


func _panel_ops() -> Array:
	# 22-1/2 x 10-1/2 x 3/4 in panel matching the H687 door trial
	return harness._plank(1, Vector3(4.75 * INCH, 8.75 * INCH, 0.5 * INCH),
		Vector3(22.5 * INCH, 10.5 * INCH, 0.75 * INCH))


func _axis_locked_copy_inches() -> void:
	await harness._fresh("exact_rows_axis_lock", _panel_ops())
	await _set_inches()
	await harness._view(Vector3(400, 700, 20), -25, -40, 2.6)
	var b1 := harness.id("b1")
	var start_bb := harness._bbox(b1)
	var start := Vector3(start_bb[0], start_bb[1], start_bb[2])
	var centre := Vector3((start_bb[0] + start_bb[3]) * 0.5, (start_bb[1] + start_bb[4]) * 0.5, start_bb[5])
	var pitch := 14.0 * INCH

	# 1a. Copy from panel centre, press Left arrow (green / Y axis), type 14" then 4x WITHOUT dragging off centre.
	await harness._grab(centre)
	await harness._key(KEY_ALT)
	await harness._key(KEY_LEFT)
	await harness._type("14\"\n")
	await harness._wait_wave()
	await harness._type("4x\n")
	await harness._wait_wave()

	var op: Dictionary = m.doc.ops.back()
	var vec: Array = op.get("vector", [0.0, 0.0, 0.0])
	var rows := _row_ys_and_xs(harness._shown_ids())
	var spacing_ok: bool = rows.size() == 5
	if spacing_ok:
		for i in 5:
			var d: Vector3 = rows[i][1] - start
			if absf(d.x) > 0.02 or absf(d.y - i * pitch) > 0.02 or absf(d.z) > 0.02:
				spacing_ok = false
	harness._ok("H760: Copy from panel centre with Left-arrow lock + 14\" + 4x makes an exact (0,14\",0) row",
		absf(float(vec[0])) < 0.01 and absf(float(vec[1]) - pitch) < 0.01 and absf(float(vec[2])) < 0.01
		and op.get("count", 0) == 4 and spacing_ok,
		[vec, op.get("count", 0), rows])


func _typed_world_vector_inches() -> void:
	var pitch := 14.0 * INCH
	await harness._fresh("exact_rows_vector", _panel_ops())
	await _set_inches()
	await harness._view(Vector3(400, 700, 20), -25, -40, 2.6)
	var b1 := harness.id("b1")
	var start_bb := harness._bbox(b1)
	var start := Vector3(start_bb[0], start_bb[1], start_bb[2])
	var centre := Vector3((start_bb[0] + start_bb[3]) * 0.5, (start_bb[1] + start_bb[4]) * 0.5, start_bb[5])

	# 2a. Bracketed SketchUp-style vector during a Copy: [0,14",0]
	await harness._grab(centre)
	await harness._key(KEY_ALT)
	await harness._drag_to(centre + Vector3(-70, 340, 0), 4)
	await harness._type("[0,14\",0]\n")
	await harness._wait_wave()
	var op: Dictionary = m.doc.ops.back()
	var copy_id: String = op.get("new_ids", [""])[0]
	var delta := Vector3(harness._bbox(copy_id)[0], harness._bbox(copy_id)[1], harness._bbox(copy_id)[2]) - start
	harness._ok("H760: typing [0,14\",0] during a Copy places the copy at exact (0,14\",0)",
		op.get("copy", false) and absf(delta.x) < 0.02 and absf(delta.y - pitch) < 0.02 and absf(delta.z) < 0.02,
		[op, delta])

	# 2b. Bare comma-separated vector after a Move/Copy amends it: 0,14,0 (in inch units)
	m.undo()
	await harness._wait_wave()
	await harness._grab(centre)
	await harness._key(KEY_ALT)
	await harness._drag_to(centre + Vector3(-70, 340, 0), 4)
	await harness._press()
	await harness._wait_wave()
	var first_id: String = m.doc.ops.back().id
	await harness._type("0,14,0\n")
	await harness._wait_wave()
	var amended: Dictionary = m.doc.ops.back()
	var a_id: String = amended.get("new_ids", [""])[0]
	var a_delta := Vector3(harness._bbox(a_id)[0], harness._bbox(a_id)[1], harness._bbox(a_id)[2]) - start
	harness._ok("H760: typing 0,14,0 after a Copy amends it to exact (0,14\",0)",
		amended.id == first_id and absf(a_delta.x) < 0.02 and absf(a_delta.y - pitch) < 0.02 and absf(a_delta.z) < 0.02,
		[amended, a_delta])


func _properties_row_spacing_inches() -> void:
	var pitch := 14.0 * INCH
	var diag := [-2.75 * INCH, 13.6875 * INCH, -0.9375 * INCH]
	var ops := _panel_ops()
	ops.append({"id": "mv_diag", "type": "move", "targets": ["b1"], "vector": diag,
		"copy": true, "count": 4, "divide": false, "new_ids": ["b2", "b3", "b4", "b5"]})
	await harness._fresh("exact_rows_properties", ops)
	await _set_inches()
	var b1 := harness.id("b1")
	var start_bb := harness._bbox(b1)
	var start := Vector3(start_bb[0], start_bb[1], start_bb[2])

	var panel = m.properties_panel
	panel.show()
	m.sel.set_selection([b1, "b2", "b3", "b4", "b5"])
	await harness._wait_properties()

	var spacing_entry := {}
	for section in panel.data.get("summary", {}).get("values", []):
		if section.key == "array":
			for entry in section.fields:
				if entry.key == "spacing":
					spacing_entry = entry
					break
	harness._ok("H760: Properties exposes an editable spacing vector for the diagonal row",
		not spacing_entry.is_empty() and spacing_entry.get("unit", "") == "vector" and spacing_entry.get("edit") != null,
		spacing_entry)
	if spacing_entry.is_empty():
		panel.hide()
		return

	panel.submit_value(spacing_entry, "(0, 14\", 0)")
	await harness._wait_confirm()
	await harness._wait_properties()
	var rows := _row_ys_and_xs(harness._shown_ids())
	var spacing_ok: bool = rows.size() == 5 and m.doc.ops.back().type == "array_spacing"
	if spacing_ok:
		for i in 5:
			var d: Vector3 = rows[i][1] - start
			if absf(d.x) > 0.02 or absf(d.y - i * pitch) > 0.02 or absf(d.z) > 0.02:
				spacing_ok = false
	harness._ok("H760: setting spacing to (0, 14\", 0) in Properties straightens all 5 panels to exact (0,14\",0)",
		spacing_ok, [m.doc.ops.back(), rows])
	panel.hide()
