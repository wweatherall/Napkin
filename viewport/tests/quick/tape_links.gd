extends RefCounted
## Tape links (William, 2026-12-17): click a length cell in Properties, pick the tape, and the first thing it measures
## goes into that cell, live: it follows the boards the two ends are on. ÷2 there halves it; a number unlinks it.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await _size_from_the_tape()
	await _position_from_the_tape()
	await _not_armed()


func _boards() -> Array:
	return harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 100, 18)) \
		+ harness._plank(3, Vector3(0, 200, 0), Vector3(60, 80, 18))


func _grid_box(axis: int, column: int) -> LineEdit:
	for row in m.properties_panel.summary.get_children():
		if row is HBoxContainer and row.get_child_count() > column and row.get_child(0) is Label \
				and row.get_child(0).text == "XYZ"[axis] and row.get_child(column) is LineEdit:
			return row.get_child(column)
	return null


func _size(alias: String, axis: int) -> float:
	var box: Array = harness._bbox(harness.id(alias))
	return box[axis + 3] - box[axis] if box.size() == 6 else -1.0


func _start(alias: String, axis: int, column: int) -> LineEdit:
	"""Select a board, click one of its grid cells, then pick the tape from the toolbar (it takes no focus)."""
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([harness.id(alias)])
	await harness._wait_properties()
	var cell := _grid_box(axis, column)
	if cell == null: return null
	cell.grab_focus()
	await harness._frames(1)
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(1)
	return cell


func _size_from_the_tape() -> void:
	await harness._fresh("tape_size", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var panel = m.properties_panel
	var guide = m.tools["guide"]
	var cell := await _start("b3", 0, 1)
	harness._ok("tape: picking the tape after clicking X size waits to fill that cell",
		cell != null and guide.tape_cell == "X size" and panel.tape_armed and "X size" in m.ui_hint.text,
		[guide.tape_cell, panel.tape_armed, m.ui_hint.text])
	if cell == null: return
	harness._ok("tape: the waiting cell is outlined", cell.get_meta("tape_armed", false))
	var before: int = m.doc.ops.size()
	await harness._click_at(Vector3(200, 0, 18))          # b1's far corner
	await harness._click_at(Vector3(300, 0, 18))          # b2's near corner
	await harness._wait_confirm()
	await harness._wait_properties()
	var sent: Dictionary = m.doc.ops.back()
	var tape: Dictionary = sent.get("tape", {})
	harness._ok("tape: the measurement goes in as one property_edit with both ends' boards, no guide",
		m.doc.ops.size() == before + 1 and sent.get("type", "") == "property_edit" and sent.get("property", "") == "Constraints.Length"
		and tape.get("a", {}).get("body", "") == harness.id("b1") and tape.get("b", {}).get("body", "") == harness.id("b2"), sent)
	harness._ok("tape: b3 is now 100 mm along X", is_equal_approx(_size("b3", 0), 100.0), _size("b3", 0))
	harness._ok("tape: it stops waiting once the cell is filled", guide.tape_cell == "" and not panel.tape_armed,
		[guide.tape_cell, panel.tape_armed])
	var chip = panel.summary.find_child("link_size_x", true, false)
	harness._ok("tape: Properties shows the size as linked to the tape", chip != null
		and "tape" in str(chip.find_child("reference", true, false).text), chip)
	# Live: b2 moves 30 further, the gap grows and b3 follows.
	m.doc.add_op("move", {"targets": [harness.id("b2")], "vector": [30.0, 0.0, 0.0]})
	await harness._wait_confirm()
	harness._ok("tape: b3 follows b2 moving away", is_equal_approx(_size("b3", 0), 130.0), _size("b3", 0))
	# ÷2 in the cell keeps the link at half.
	m.set_tool("select")
	await harness._wait_properties()
	cell = _grid_box(0, 1)
	await harness._type_in_field(cell, "/2")
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("tape: /2 in the cell makes it half the gap", is_equal_approx(_size("b3", 0), 65.0)
		and str(m.doc.ops.back().get("value", "")) == "/2", [_size("b3", 0), m.doc.ops.back()])
	var share = panel.summary.find_child("share", true, false)
	harness._ok("tape: the formula shows ÷ 2", share != null and share.text == "÷ 2", share.text if share else null)
	# The tape now measures as usual: the next measurement is a guide.
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(1)
	harness._ok("tape: picked again with no cell clicked, it doesn't wait for one", guide.tape_cell == "", guide.tape_cell)
	await harness._click_at(Vector3(0, 100, 18))
	await harness._click_at(Vector3(0, 150, 18))
	await harness._wait_confirm()
	harness._ok("tape: the next measurement places a guide as before", m.doc.ops.back().get("type", "") == "guide", m.doc.ops.back())
	# A number of its own unlinks it.
	m.set_tool("select")
	await harness._wait_properties()
	await harness._type_in_field(_grid_box(0, 1), "75")
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("tape: a plain number unlinks it", is_equal_approx(_size("b3", 0), 75.0)
		and panel.summary.find_child("link_size_x", true, false) == null, _size("b3", 0))
	m.doc.add_op("move", {"targets": [harness.id("b2")], "vector": [30.0, 0.0, 0.0]})
	await harness._wait_confirm()
	harness._ok("tape: and no longer follows", is_equal_approx(_size("b3", 0), 75.0), _size("b3", 0))


func _position_from_the_tape() -> void:
	"""A position cell takes a parallel distance: from b1's far edge (along Y) to b2, across X only."""
	await harness._fresh("tape_position", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var cell := await _start("b3", 0, 2)
	harness._ok("tape: X position waits for the tape", cell != null and m.tools["guide"].tape_cell == "X position",
		m.tools["guide"].tape_cell)
	if cell == null: return
	await harness._click_at(Vector3(199.5, 50, 18))       # on b1's far edge: a parallel from that edge
	await harness._click_at(Vector3(300, 100, 18))        # b2's corner
	await harness._wait_confirm()
	await harness._wait_properties()
	var sent: Dictionary = m.doc.ops.back()
	var along: Array = sent.get("tape", {}).get("along", [])
	harness._ok("tape: from an edge it sends the parallel distance's direction", sent.get("property", "") == "Placement.Base.x"
		and along.size() == 3 and is_equal_approx(absf(float(along[0])), 1.0), sent)
	var box: Array = harness._bbox(harness.id("b3"))
	harness._ok("tape: b3 moves to x = 100, the parallel distance", box.size() == 6 and is_equal_approx(box[0], 100.0), box)
	m.doc.add_op("move", {"targets": [harness.id("b2")], "vector": [0.0, 60.0, 0.0]})
	await harness._wait_confirm()
	box = harness._bbox(harness.id("b3"))
	harness._ok("tape: sliding b2 along the edge leaves it where it is", box.size() == 6 and is_equal_approx(box[0], 100.0), box)
	m.doc.add_op("move", {"targets": [harness.id("b2")], "vector": [20.0, 0.0, 0.0]})
	await harness._wait_confirm()
	box = harness._bbox(harness.id("b3"))
	harness._ok("tape: moving b2 away moves b3 with it", box.size() == 6 and is_equal_approx(box[0], 120.0), box)


func _not_armed() -> void:
	"""The tape fills a cell only straight after it: Esc, or a click in the view first, and it measures as usual."""
	await harness._fresh("tape_not_armed", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var guide = m.tools["guide"]
	var cell := await _start("b3", 0, 1)
	if cell == null:
		harness._ok("tape: setup", false)
		return
	await harness._key(KEY_ESCAPE)
	harness._ok("tape: Esc stops it waiting", guide.tape_cell == "" and not m.properties_panel.tape_armed, guide.tape_cell)
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_confirm()
	harness._ok("tape: after Esc the measurement is a guide", m.doc.ops.back().get("type", "") == "guide"
		and is_equal_approx(_size("b3", 0), 60.0), [m.doc.ops.back(), _size("b3", 0)])
	# a click in the view between the cell and the tape: the tape doesn't wait for the cell
	m.set_tool("select")
	m.sel.set_selection([harness.id("b3")])
	await harness._wait_properties()
	_grid_box(0, 1).grab_focus()
	await harness._frames(1)
	await harness._click_at(Vector3(30, 240, 18))         # on b3 itself: it stays selected
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(1)
	harness._ok("tape: a click in the view first means it doesn't wait for the cell", guide.tape_cell == "", guide.tape_cell)
