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
	await _t_key()
	await _typed_then_tape()
	await _rearm_other_cell()
	await _rearm_click()
	await _other_field()
	await _inner_form()
	await _face_token()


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


func _select_cell(alias: String, axis: int, column: int) -> LineEdit:
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([harness.id(alias)])
	await harness._wait_properties()
	var cell := _grid_box(axis, column)
	if cell == null: return null
	cell.grab_focus()
	await harness._frames(1)
	return cell


func _start(alias: String, axis: int, column: int) -> LineEdit:
	"""Select a board, click one of its grid cells, then pick the tape from the toolbar (it takes no focus)."""
	var cell := await _select_cell(alias, axis, column)
	if cell == null: return null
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


func _t_key() -> void:
	"""The T key straight after clicking a cell picks the tape for it (the focused cell doesn't type a "t")."""
	await harness._fresh("tape_t_key", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var cell := await _select_cell("b3", 0, 1)
	if cell == null: return
	var ev := InputEventKey.new()
	ev.pressed = true; ev.keycode = KEY_T; ev.unicode = "t".unicode_at(0)
	var up := ev.duplicate(); up.pressed = false
	await harness._deliver([ev, up], null, 0)
	await harness._frames(2)
	harness._ok("tape: T in the clicked cell picks the tape and waits for that cell, typing nothing",
		m.tool == "guide" and m.tools["guide"].tape_cell == "X size" and cell.text == "60 mm", [m.tool, cell.text])
	var n: int = m.doc.ops.size()
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_confirm()
	harness._ok("tape: and the measurement goes into it", m.doc.ops.slice(n).size() == 1
		and m.doc.ops[n].has("tape") and absf(_size("b3", 0) - 100.0) < 0.5, [m.doc.ops.slice(n), _size("b3", 0)])


func _typed_then_tape() -> void:
	"""Type 50 in X size without Enter, then pick the tape: the tape wins and the 50 is put back, one edit."""
	await harness._fresh("tape_typed_first", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var cell := await _select_cell("b3", 0, 1)
	if cell == null: return
	cell.select_all()
	await harness._type("50")
	var n: int = m.doc.ops.size()
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(2)
	harness._ok("tape: picking the tape drops the unsent 50", m.doc.ops.size() == n and m.tools["guide"].tape_cell == "X size",
		[m.doc.ops.slice(n), m.tools["guide"].tape_cell])
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_confirm()
	harness._ok("tape: one edit, the tape's", m.doc.ops.slice(n).size() == 1 and m.doc.ops[n].has("tape"),
		m.doc.ops.slice(n))


func _rearm_other_cell() -> void:
	"""With the tape waiting on X size, clicking Y size moves it there."""
	await harness._fresh("tape_rearm", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var cell := await _start("b3", 0, 1)
	if cell == null: return
	_grid_box(1, 1).grab_focus()
	await harness._frames(2)
	harness._ok("tape: clicking Y size while the tape waits moves it to Y size", m.tools["guide"].tape_cell == "Y size",
		m.tools["guide"].tape_cell)
	var n: int = m.doc.ops.size()
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_confirm()
	harness._ok("tape: the measurement goes into Y size", m.doc.ops.slice(n).size() == 1
		and str(m.doc.ops[n].get("property", "")) == "Constraints.Width" and absf(_size("b3", 1) - 100.0) < 0.5,
		[m.doc.ops.slice(n), _size("b3", 1)])


func _rearm_click() -> void:
	"""The tape out first, then a real click on a cell: it waits on that cell (this used to loop forever)."""
	await harness._fresh("tape_rearm_click", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b3")])
	await harness._wait_properties()
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(1)
	var at := _grid_box(1, 1).get_global_rect().get_center()
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = true; ev.position = at; ev.global_position = at
	var up := ev.duplicate(); up.pressed = false
	await harness._deliver([ev, up], at, 1)
	await harness._frames(2)
	harness._ok("tape: clicking a cell with the tape out makes it wait on that cell", m.tools["guide"].tape_cell == "Y size",
		m.tools["guide"].tape_cell)


func _other_field() -> void:
	"""With the tape waiting on X size, clicking a field it can't fill (an angle, a name) stops it waiting."""
	await harness._fresh("tape_other_field", _boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var cell := await _start("b3", 0, 1)
	if cell == null: return
	var other: LineEdit = null
	for input in m.properties_panel.find_children("*", "LineEdit", true, false):
		if not input.has_meta("tape_key") and input.is_visible_in_tree() and input.focus_mode != Control.FOCUS_NONE:
			other = input
			break
	harness._ok("tape: the panel has a field the tape can't fill", other != null)
	if other == null: return
	other.grab_focus()
	await harness._frames(2)
	harness._ok("tape: clicking it stops the tape waiting on X size", m.tools["guide"].tape_cell == ""
		and not m.properties_panel.tape_armed, [m.tools["guide"].tape_cell, other.name])
	other.release_focus()


var _lit: Array = []


func _inner_form() -> void:
	"""H626, William's inner-form case through the window with the real worker: the outer inside width minus half an
	offset. Two tape measurements into one cell (the second becomes a token at the cursor), the formula typed with its
	references as coloured tokens, their ends lit in the model while the cell is edited, Backspace taking a whole token."""
	await harness._fresh("tape_inner_form", _boards() + harness._plank(4, Vector3(100, 120, 0), Vector3(20, 60, 18)))
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var panel = m.properties_panel
	panel.tokens_lit.connect(func(lights: Array): _lit = lights)
	var cell := await _start("b3", 0, 1)
	if cell == null: return
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("formula: the first measurement is the cell's link, 100 mm", is_equal_approx(_size("b3", 0), 100.0), _size("b3", 0))
	# the second measurement joins as a token: the cell keeps its value until the formula names it
	m.set_tool("select")
	await harness._wait_properties()
	cell = _grid_box(0, 1)
	cell.grab_focus()
	await harness._frames(1)
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(1)
	var n: int = m.doc.ops.size()
	await harness._click_at(Vector3(100, 120, 18))
	await harness._click_at(Vector3(120, 120, 18))
	await harness._wait_confirm()
	await harness._wait_properties()
	await harness._wait_confirm()
	await harness._wait_properties()
	var modes := []
	for op in m.doc.ops.slice(n): modes.append(op.get("mode", ""))
	harness._ok("formula: the second measurement is a token, then the formula that names it", modes.size() >= 1
		and modes[0] == "token", [modes, m.doc.ops.slice(n)])
	var links: Array = panel._tape_links(str(m.doc.ops[n].get("object", "")), "Constraints.Length")
	harness._ok("formula: the cell holds two references", links.size() == 2, links)
	if links.size() != 2: return
	var gap := str(links[0].reference)
	var offset := str(links[1].reference)
	# type the inner form into the cell
	m.set_tool("select")
	await harness._wait_properties()
	cell = _grid_box(0, 1)
	var text := "%s.Distance - %s.Distance / 2" % [gap, offset]
	await harness._type_in_field(cell, text, "")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("formula: b3 is 100 - 20/2 = 90 mm", absf(_size("b3", 0) - 90.0) < 0.01, [_size("b3", 0), text, m.doc.ops.back()])
	var row = panel.summary.find_child("formula_size_x", true, false)
	var chips: Array = row.get_node("tokens").get_children().filter(func(c): return c is PanelContainer) if row != null else []
	harness._ok("formula: Properties draws two tokens, ✗ and ✓", row != null and chips.size() == 2
		and row.find_child("formula_cancel", true, false) != null and row.find_child("formula_accept", true, false) != null, chips)
	if chips.size() == 2:
		var c0: Color = chips[0].get_meta("colour")
		var c1: Color = chips[1].get_meta("colour")
		harness._ok("formula: the two tokens differ in lightness as well as hue (G20)",
			absf(c0.get_luminance() - c1.get_luminance()) > 0.12 and c0 != c1, [c0.get_luminance(), c1.get_luminance()])
	cell = _grid_box(0, 1)
	_lit = []
	cell.grab_focus()
	await harness._frames(2)
	harness._ok("formula: editing the cell lights the four tape ends, each in its token's colour", _lit.size() == 4
		and _lit[0].colour != _lit[2].colour and _lit[0].colour == _lit[1].colour, _lit.size())
	cell.release_focus()
	await harness._frames(2)
	harness._ok("formula: leaving the cell turns them off", _lit.is_empty(), _lit)
	# Backspace straight after a token takes the whole token
	cell.text = "%s.Distance - %s.Distance" % [gap, offset]
	cell.grab_focus()
	cell.caret_column = cell.text.length()
	await harness._key(KEY_BACKSPACE)
	harness._ok("formula: Backspace after a token removes the whole token", cell.text == "%s.Distance - " % gap, cell.text)


func _face_token() -> void:
	"""H628: in a cell that already holds two references, a click on a plain face sends a face reference (`face`, mode
	token), and a reference that breaks crumbles its own chip in Properties."""
	await harness._fresh("tape_face_token", _boards() + harness._plank(4, Vector3(100, 120, 0), Vector3(20, 60, 18)))
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	var panel = m.properties_panel
	var cell := await _start("b3", 0, 1)
	if cell == null: return
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_confirm()
	await harness._wait_properties()
	m.set_tool("select")
	await harness._wait_properties()
	cell = _grid_box(0, 1)
	cell.grab_focus()
	await harness._frames(1)
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(1)
	await harness._click_at(Vector3(100, 120, 18))
	await harness._click_at(Vector3(120, 120, 18))
	await harness._wait_confirm()
	await harness._wait_properties()
	await harness._wait_confirm()
	await harness._wait_properties()
	m.set_tool("select")
	await harness._wait_properties()
	cell = _grid_box(0, 1)
	cell.grab_focus()
	await harness._frames(1)
	m.ui.tool_buttons["guide"].pressed.emit()
	await harness._frames(1)
	harness._ok("face: a cell holding references offers faces", m.tools["guide"].face_token, m.tools["guide"].tape_cell)
	var n: int = m.doc.ops.size()
	await harness._click_at(Vector3(70, 33, 18))
	var sent: Dictionary = m.doc.ops[n] if m.doc.ops.size() > n else {}
	harness._ok("face: a click on a plain face is a token with a face, not a tape", sent.get("mode", "") == "token"
		and sent.has("face") and not sent.has("tape") and sent.face.body != "", sent)
	await harness._wait_confirm()
	# the crumble: a chip the panel drew crumbles where it stood; one it never drew does nothing
	harness._ok("crumble: an unknown reference has no chip to crumble", not panel.crumble_chip("Nothing"), "")
	panel._chip_memory["Gone"] = {"rect": Rect2(10, 10, 60, 18), "colour": Color.RED, "text": "Gone"}
	harness._ok("crumble: a remembered chip crumbles on its own", panel.crumble_chip("Gone")
		and panel.find_child("crumbling_Gone", true, false) != null, "")
	await harness._frames(40)
	harness._ok("crumble: the crumbled chip is gone after its animation", panel.find_child("crumbling_Gone", true, false) == null, "")
