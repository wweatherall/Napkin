extends PanelContainer
## Native FreeCAD properties. Values and expressions are deliberately separate editing modes.
##
## Handles one selected piece (not bulk edits). Value mode clears existing formulas; Expression mode uses `setExpression`.
## `pick_reference` / `_preview` projects four corner rays onto the target face's plane for plane fits. Non-rectangular
## and cut boards expose the driving sketch and feature dimensions. Coordinates are local to owner.
## The values (H285, T181): the worker's `summary.values` sections (an array's Number, Offset and Span; a board's 2D
## shape, pull and the shapes drawn on it; its position; then each joined piece's, under its `heading`) as text boxes; a calculated one is greyed with a dashed
## outline and says what it comes from, and typing in it still writes the value it comes from (`edit.template`).
## Board history (T312, H424, H438; named by kind, `history_name`): a board's 3D shape steps from the worker's `summary.steps` (`summary.step` is the one shown):
## a row of step buttons that wraps (the shown step green, later grey, a broken one at or before it red: a later step
## is never red ahead of a try, H425); a click moves the green at
## once (`scrub_requested`) and the worker's answer redraws the board. While stepped back the panel says where a new cut goes (G13). A group's Group history is the same list over every shape it holds (T347, its steps' `at`); drawings keep
## the read-only breadcrumb (`piece_history`).
## A click runs the confirmation wave's look across the clicked button (H425, W01–W09): a green fill led by an amber
## front, breathing while FreeCAD works (`step_wave`, drawn on a "wave" child of the button with the waves' timing),
## then finishing green (`step_confirmed`), or turning red and fading back to a later step's grey (`step_refused`, the
## reason in the notice).
## Right-click (or Control-click) a grey step: Apply just this step (H446, T323 stage 2): the step moves at once to
## just after the shown one and is shown (`apply_step`), its wave runs there, and FreeCAD makes it again on the board as
## it is (`apply_step_requested`); refused, it goes back to its place, red fading to grey, with the reason.
## Right-click a shown fillet, chamfer, edge profile or screw hole step (one the worker marks `bake`): Bake in (T415,
## `bake_step`), a "bake" edit; FreeCAD moves it under the steps kept last and later steps go on top of it.
## A thin line joins the step buttons in step order, wrapping as text reads (H451, `_draw_step_line`): green up to the shown
## step, grey after; drawn by the flow container behind its buttons, so a wave never covers it.
## Entry points: display, message, format_length, evaluate_length, refresh_requested, edit_requested, select_requested,
## scrub_requested, apply_step_requested, delete_step_requested, drop_step, keep_step, scrub_to, apply_step, bake_step, show_step, release_history, step_confirmed, step_refused.
signal affected_changed(bodies: Array)
var affected_boards: Array = []

signal branch_requested(id: String, body: String, at: Vector2)
var branch_label: Callable
var _branch_steps := HFlowContainer.new()   # undone steps, at the foot of the panel: an undo never moves the boxes (H880)
var _branch_box: VBoxContainer
const BRANCH_STEPS_TALL := 90.0      # tunable [Undone steps height]: px; more of them than fit in this scroll (H880)
var edge_buttons := HBoxContainer.new()
var edge_done_button := Button.new()
var edge_cancel_button := Button.new()

signal refresh_requested
signal edit_requested(change: Dictionary)
signal edge_edit_requested(step: Dictionary)
signal edge_done
signal edge_cancel
signal outline_requested(body: String, object: String)      # Edit outline on a step (H864): its FreeCAD name
signal select_requested(action: String, body: String)
signal history_steps_changed(board: String, keys: Array)
signal history_step_hovered(keys: Array)
signal scrub_requested(body: String, step: int, from_step: int)   # Board history (T312): show the board at a step
signal apply_step_requested(body: String, step: int, at: int, ops: Array)   # H446: apply just one later step
signal step_menu_opened(step: Dictionary)                 # H867: a step's right-click menu opens (its entry in the list)
signal delete_step_requested(step: int)
var data := {}
var object_picker: OptionButton
var fields: VBoxContainer
var status: Label
var help: Label
var feature_name := ""
var _native_built := false      # the native section's rows are made when it is opened, not for every snapshot (H811)
var ready_to_edit := false
var reference_picker: MenuButton
var active_input: LineEdit
signal preview_changed(lines: PackedVector3Array)
## Tape links (William, 2026-12-17): click a length cell, pick the tape, and its first measurement goes into the cell,
## live. `tape_target` is the length cell clicked last; `tape_armed` while the tape waits to fill it.
signal tape_target_changed
signal tokens_lit(lights: Array)   # H626: [{point: [x, y, z] mm, colour: Color}] for the formula cell being edited, [] when it's left
signal tape_requested        # T pressed in an unchanged length cell: pick the tape for it
var tape_target := {}
var tape_armed := false
const TAPE_CELL := Color(0.95, 0.72, 0.3)      # the cell the tape will fill: the amber of a draft
var direct_link := false
var picking_axis := -1
var pending := {}
var follows_box: VBoxContainer
var summary: VBoxContainer
var piece_header: VBoxContainer
var piece_title: Label
var piece_subtitle: Label
var piece_history: Label
var history_scroll: ScrollContainer
var history_box: VBoxContainer          # T312: the Board history block
var history_title: Label
var history_notice: Label
var _history_hover: Button
var _global_outline := {}
var history_steps: HFlowContainer        # H424: one button per step, wrapping when they don't fit
var shown_step := 0                      # the step on show in the panel (moves at once when you scrub)
var _held_body := ""                     # a scrub is on its way: keep the Board history block while FreeCAD catches up
var step_wave := {}                      # H425: the clicked step's wave: body, step, from, state (pending/ok/rejected), p, ...
var refusal := ""                        # H425: why FreeCAD refused the last click, shown in the notice until the next
var step_menu: PopupMenu                 # H446: a grey step's right-click menu (Apply just this step)
var amber := Color(0.95, 0.72, 0.3)      # the waves' amber ("new"): main hands over its draft colour
const Waves := preload("res://waves.gd")
const FULL_BOTTOM := -45.0               # the full panel stops above the status bar
const STEP_WAVE_DUR := 0.5               # seconds for the front to cross a button (begin_wave's shortest wave)
const STEP_BAND := 0.18                  # the amber front's half-width, as a fraction of the button
const ERROR_RED := Color(0.75, 0.1, 0.1)
const LATER := Color(0.55, 0.55, 0.6)
var rename_input: LineEdit
var parametric_badge: Label
var native_toggle: Button
var native_section: VBoxContainer
var native_scroll: ScrollContainer
var format_length: Callable = func(mm: float) -> String: return "%.2f mm" % mm
var evaluate_length: Callable = func(text: String) -> Dictionary: return Units.evaluate_length(text)
## The unit a bare typed number takes in this model (I59; William, 2026-12-17: Properties cells too). Sent with each
## typed value so the worker reads 24 as 24" in an inch model, as the measurements box does.
var default_unit: Callable = func() -> String: return "mm"
var values_box: VBoxContainer
var values_scroll: ScrollContainer
var shared_note: Label
const Palette := preload("res://palette.gd")
const Units := preload("res://units.gd")
const CALCULATED := Color(0.55, 0.55, 0.6)
var result: Label
var mode_picker: OptionButton
var apply_fit: Button
const FACE_NAMES := ["Left", "Right", "Front", "Back", "Bottom", "Top"]


func _ready() -> void:
	get_viewport().gui_focus_changed.connect(_on_focus_changed)
	visibility_changed.connect(func():
		if not visible:
			_show_affected([])
			_history_hover = null
			history_step_hovered.emit([]))
	custom_minimum_size.x = 350
	var column := VBoxContainer.new()
	add_child(column)
	var header := HBoxContainer.new()
	column.add_child(header)
	var title := Label.new()
	title.text = "Properties"
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(title)
	var refresh := Button.new()
	refresh.text = "Refresh"
	refresh.pressed.connect(func(): refresh_requested.emit())
	header.add_child(refresh)
	var close := Button.new()
	close.text = "×"
	close.pressed.connect(hide)
	header.add_child(close)
	status = Label.new()
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	status.text = "Select one piece to inspect its properties."
	column.add_child(status)
	edge_buttons.hide()
	column.add_child(edge_buttons)
	edge_done_button.text = "Done"
	edge_done_button.pressed.connect(func(): edge_done.emit())
	edge_buttons.add_child(edge_done_button)
	edge_cancel_button.text = "Cancel"
	edge_cancel_button.pressed.connect(func(): edge_cancel.emit())
	edge_buttons.add_child(edge_cancel_button)
	piece_header = VBoxContainer.new()
	piece_header.visible = false
	column.add_child(piece_header)
	var title_row := HBoxContainer.new()
	piece_header.add_child(title_row)
	piece_title = Label.new()
	piece_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	piece_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	piece_title.mouse_filter = Control.MOUSE_FILTER_STOP
	piece_title.gui_input.connect(_name_input)
	piece_title.add_theme_font_size_override("font_size", 15)
	title_row.add_child(piece_title)
	rename_input = LineEdit.new()
	rename_input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	rename_input.expand_to_text_length = false
	rename_input.hide()
	rename_input.gui_input.connect(func(event: InputEvent):
		if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
			rename_input.accept_event()
			_cancel_rename())
	rename_input.text_submitted.connect(_submit_rename)
	rename_input.focus_exited.connect(func():       # leaving the box renames, as Enter does (H442)
		if rename_input.text != piece_title.text: _submit_rename(rename_input.text)
		else: _cancel_rename())
	title_row.add_child(rename_input)
	parametric_badge = Label.new()
	parametric_badge.text = "Parametric"
	parametric_badge.add_theme_font_size_override("font_size", 11)
	parametric_badge.add_theme_color_override("font_color", Palette.SELECTED_LINE)
	parametric_badge.visible = false
	title_row.add_child(parametric_badge)
	piece_subtitle = Label.new()
	piece_subtitle.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	piece_subtitle.add_theme_font_size_override("font_size", 11)
	piece_subtitle.add_theme_color_override("font_color", Color(0.65, 0.65, 0.7))
	piece_header.add_child(piece_subtitle)
	shared_note = Label.new()
	shared_note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	shared_note.add_theme_font_size_override("font_size", 11)
	shared_note.add_theme_color_override("font_color", Color(0.85, 0.5, 0.1))
	shared_note.visible = false
	piece_header.add_child(shared_note)
	history_scroll = ScrollContainer.new()
	history_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	history_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	piece_header.add_child(history_scroll)
	piece_history = Label.new()
	piece_history.add_theme_font_size_override("font_size", 11)
	history_scroll.add_child(piece_history)
	_make_history()
	follows_box = VBoxContainer.new()
	follows_box.name = "follows_box"
	follows_box.add_theme_constant_override("separation", 4)
	follows_box.visible = false
	column.add_child(follows_box)
	summary = VBoxContainer.new()
	column.add_child(summary)
	values_scroll = ScrollContainer.new()          # a copy's panel is taller than a small window (H285)
	values_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	values_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	values_scroll.visible = false
	column.add_child(values_scroll)
	values_box = VBoxContainer.new()
	values_box.add_theme_constant_override("separation", 6)
	values_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	values_scroll.add_child(values_box)
	visibility_changed.connect(func():
		if not visible:
			_lit = {}
			cancel_pick()
			_cancel_rename())
	_make_branch_box(column)
	native_toggle = Button.new()
	native_toggle.text = "Native FreeCAD properties"
	native_toggle.toggle_mode = true
	native_toggle.button_pressed = false
	native_toggle.visible = false
	column.add_child(native_toggle)
	native_section = VBoxContainer.new()
	native_section.visible = false
	native_section.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(native_section)
	native_toggle.toggled.connect(func(on):
		if on and ready_to_edit and not _native_built: _build_native()
		native_section.visible = on)
	object_picker = OptionButton.new()
	object_picker.fit_to_longest_item = false
	object_picker.clip_text = true
	object_picker.item_selected.connect(func(_index): _show_feature())
	native_section.add_child(object_picker)
	help = Label.new()
	help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	help.text = "Feature dimensions can affect linked copies. Locations are local to their parent. Use ObjectName.Property for references."
	help.add_theme_font_size_override("font_size", 11)
	native_section.add_child(help)
	reference_picker = MenuButton.new()
	reference_picker.text = "Insert object reference…"
	reference_picker.tooltip_text = "Choose an expression field first, then insert a native object name"
	reference_picker.get_popup().id_pressed.connect(func(index):
		if is_instance_valid(active_input):
			active_input.insert_text_at_caret(str(data.references[index].name) + ".")
			active_input.grab_focus())
	native_section.add_child(reference_picker)
	native_scroll = ScrollContainer.new()
	native_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	native_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	native_section.add_child(native_scroll)
	fields = VBoxContainer.new()
	fields.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	native_scroll.add_child(fields)

func fit(full: bool) -> void:
	"""Full height, or just as tall as its lines (T577); the top right corner stays where it is."""
	anchor_bottom = 1.0 if full else anchor_top
	offset_bottom = FULL_BOTTOM if full else offset_top


func _show_affected(bodies: Array) -> void:
	if affected_boards == bodies: return
	affected_boards = bodies
	affected_changed.emit(bodies)


func _preview_shared(control: Control, family: Array) -> void:
	if family.is_empty(): return
	control.mouse_entered.connect(_show_affected.bind(family))
	control.mouse_exited.connect(_show_affected.bind([]))
	control.focus_entered.connect(_show_affected.bind(family))
	control.focus_exited.connect(_show_affected.bind([]))


func message(text: String, nothing := false) -> void:
	"""Show a line in place of the properties. `nothing`: there is nothing to show, so the panel shrinks to it; any
	other message is on the way to another board's properties, and the panel keeps the size it has."""
	if nothing: fit(false)
	_show_affected([])
	_cancel_rename()
	ready_to_edit = false
	cancel_pick()
	if _held_body != "" and _held_body == str(data.get("body", "")):   # mid-scrub: the Board history stays under the pointer
		follows_box.hide()
		summary.hide()
		values_scroll.hide()
		native_toggle.hide()
		native_section.hide()
		status.visible = true
		status.text = text
		return
	piece_header.hide()
	follows_box.hide()
	summary.hide()
	values_scroll.hide()
	_branch_box.hide()
	native_toggle.hide()
	native_section.hide()
	status.visible = true
	status.text = text
	for child in fields.get_children(): child.queue_free()
	_native_built = false

func show_edge_edit(step: Dictionary, count: int) -> void:
	edge_buttons.show()
	edge_done_button.disabled = count <= 0
	status.text = "%s  %s" % [step.title, step.size_text]
	if count < 0:
		status.text += "\nReading edges…"
	else:
		status.text += "\n%d edge%s · Click an edge or face to add it. Click again to remove it." % [count, "" if count == 1 else "s"]
		if count == 0: status.text += "\nKeep at least one edge. Delete removes the step."


func display(snapshot: Dictionary) -> void:
	fit(true)
	_show_affected([])
	_cancel_rename()
	data = snapshot
	if not tape_target.is_empty() and tape_target.body != str(data.get("body", "")): forget_tape_target()
	ready_to_edit = not data.objects.is_empty()
	cancel_pick()
	var sum: Dictionary = data.get("summary", {})
	piece_title.text = str(sum.get("label", data.objects[0].label if not data.get("objects", []).is_empty() else ""))
	piece_history.text = " → ".join(PackedStringArray(sum.get("history", [])))
	_held_body = ""
	_fill_branch_steps(snapshot.get("branch_steps", []))
	_fill_history()
	history_scroll.visible = not piece_history.text.is_empty() and not history_box.visible
	history_scroll.scroll_horizontal = 0
	piece_title.tooltip_text = "Double-click to rename" if sum.has("rename") else ""
	piece_subtitle.text = str(sum.get("context", ""))
	if data.has("support_label"):
		piece_subtitle.text += "\nAttached to %s · moves with it" % data.support_label
	if data.has("attached_labels"):
		var attached: Array = data.attached_labels
		piece_subtitle.text += "\nMoving this board also moves %s" % (attached[0] if attached.size() == 1 else "%d attached pieces" % attached.size())
	piece_subtitle.visible = piece_subtitle.text != ""
	parametric_badge.visible = bool(sum.get("parametric", false))
	shared_note.text = str(sum.get("shared", ""))
	shared_note.visible = shared_note.text != ""
	piece_header.show()
	status.visible = false
	status.text = piece_title.text
	native_toggle.visible = ready_to_edit
	native_section.visible = ready_to_edit and native_toggle.button_pressed
	_build_follows()
	_build_summary()
	_build_values()
	_finish_token_insert()
	if tape_armed: _tape_note("Tape: measure for %s · Esc cancels" % tape_target.label)
	_native_built = false
	if native_toggle.button_pressed: _build_native()
	else:
		for child in fields.get_children(): child.queue_free()


func _build_native() -> void:
	"""The "Native FreeCAD properties" section: its object and reference menus and the chosen object's rows."""
	_native_built = true
	reference_picker.get_popup().clear()
	for ref in data.get("references", []): reference_picker.get_popup().add_item("%s (%s)" % [ref.label, ref.name])
	object_picker.clear()
	var selected := 0
	for i in data.objects.size():
		var obj: Dictionary = data.objects[i]
		object_picker.add_item("%s (%s)" % [obj.label, obj.name])
		if obj.name == feature_name: selected = i
	if object_picker.item_count > 0: object_picker.select(selected)
	_show_feature()

# ---------------- Board history (T312, H438) ----------------
const HISTORY_NAMES := {"board": "Board history", "row": "Array history", "component": "Component history",
	"assembly": "Group history"}
func _make_history() -> void:
	history_box = VBoxContainer.new()
	history_box.name = "history"
	history_box.visible = false
	history_box.add_theme_constant_override("separation", 2)
	piece_header.add_child(history_box)
	history_title = Label.new()
	history_title.add_theme_font_size_override("font_size", 12)
	history_box.add_child(history_title)
	var steps_margin := MarginContainer.new()      # room for the step line's turns beside the first and last buttons
	for side in ["margin_left", "margin_right"]: steps_margin.add_theme_constant_override(side, STEP_LINE_TURN + 1)
	history_box.add_child(steps_margin)
	history_steps = HFlowContainer.new()
	history_steps.add_theme_constant_override("h_separation", 8)
	history_steps.add_theme_constant_override("v_separation", 7)
	history_steps.draw.connect(_draw_step_line)    # the container draws before its buttons: the line runs behind them
	history_steps.sort_children.connect(history_steps.queue_redraw)   # a resize rewraps the buttons: the line follows
	steps_margin.add_child(history_steps)
	history_notice = Label.new()
	history_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	history_notice.add_theme_font_size_override("font_size", 11)
	history_box.add_child(history_notice)


func history_name() -> String:
	"""The block says whose history it is (H438, G05): the selection's kind as the worker names it (`summary.rename.kind`,
	from board_kinds: today only a board, a Body or Link, has steps); the whole model's is Model history, elsewhere."""
	var kind := str(data.get("summary", {}).get("rename", {}).get("kind", "board"))
	return HISTORY_NAMES.get(kind, kind.capitalize() + " history")


func _steps() -> Array:
	return data.get("summary", {}).get("steps", [])


func step_members(step: int) -> Dictionary:
	"""A Group history step's `at` (T347): where a click on it leaves each shape in the group. {} for a board's, and for
	a group whose one shape is the selected board itself: its click is a board's."""
	var steps := _steps()
	var at: Dictionary = steps[step - 1].get("at", {}) if step >= 1 and step <= steps.size() else {}
	return {} if at.size() == 1 and at.has(str(data.get("body", ""))) else at


func group_history_shown() -> bool:
	"""Whether the history on show is a group's of several shapes (T347), whose step numbers count the group's steps."""
	var steps := _steps()
	return not steps.is_empty() and steps[0].get("at", {}).size() > 1


func _history_counts(members: Dictionary) -> bool:
	"""Whether a click's step number counts the history on show: a board's click on a board's (or one shape's) history,
	a group's click (`members`, T347) on the history of that same group of shapes."""
	if members.is_empty(): return not group_history_shown()
	if _steps().is_empty(): return false
	var shown: Array = _steps()[0].get("at", {}).keys()
	var named: Array = members.keys()
	shown.sort()
	named.sort()
	return shown == named


func history_feature(body: String, step: int, members := {}) -> String:
	if body != str(data.get("body", "")) or not _history_counts(members): return ""
	var steps := _steps()
	return str(steps[step - 1].feature) if step >= 1 and step <= steps.size() else ""


func _make_branch_box(column: VBoxContainer) -> void:
	_branch_box = VBoxContainer.new()
	_branch_box.name = "undone_steps"
	_branch_box.visible = false
	var title := Label.new()
	title.text = "Undone steps"
	title.add_theme_font_size_override("font_size", 12)
	_branch_box.add_child(title)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_branch_steps.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_branch_steps)
	_branch_steps.minimum_size_changed.connect(func():
		scroll.custom_minimum_size.y = minf(_branch_steps.get_combined_minimum_size().y, BRANCH_STEPS_TALL))
	_branch_box.add_child(scroll)
	column.add_child(_branch_box)


func _fill_branch_steps(ids: Array) -> void:
	for child in _branch_steps.get_children():
		_branch_steps.remove_child(child)
		child.queue_free()
	_branch_box.visible = not ids.is_empty()
	for id in ids:
		var button := Button.new()
		button.text = "⑂ " + (str(branch_label.call(id)) if branch_label.is_valid() else str(id))
		button.tooltip_text = "On a branch · Right-click to apply"
		button.set_meta("branch_step", id)
		button.add_theme_font_size_override("font_size", 11)
		button.add_theme_color_override("font_color", LATER)
		button.gui_input.connect(_branch_input.bind(id, button))
		_branch_steps.add_child(button)


func _branch_input(event: InputEvent, id: String, button: Button) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_RIGHT or (event.button_index == MOUSE_BUTTON_LEFT and event.ctrl_pressed):
			get_viewport().set_input_as_handled()
			branch_requested.emit(id, data.get("branch_boards", {}).get(id, data.body), button.get_global_transform() * event.position)


func _fill_history() -> void:
	"""Draw the Board history block for `shown_step`, from the worker's step list (or hide it: not a board, or no steps)."""
	var steps := _steps()
	history_box.visible = not steps.is_empty()
	_history_hover = null
	history_step_hovered.emit([])
	if steps.is_empty():
		history_title.text = history_name()
		history_notice.hide()
		history_steps_changed.emit("", [])
		return
	var step_keys := _step_keys()
	var all_keys := []
	for keys in step_keys: all_keys.append_array(keys)
	history_steps_changed.emit(str(data.get("body", "")), all_keys)
	var n := steps.size()
	if _held_body == "": shown_step = clampi(int(data.summary.get("step", n)), 1, n)
	history_title.text = "%s (Step %d of %d)" % [history_name(), shown_step, n]
	history_notice.visible = shown_step < n
	if shown_step < n:
		history_notice.text = "Viewing step %d of %d — new cuts will insert before %s" % [shown_step, n, steps[shown_step].label]
	# H425: only a step the board is built through can be broken; a later one is tried afresh when clicked (William:
	# "you change something that makes it now possible. It shouldn't still be red.")
	var broken: Array = steps.slice(0, shown_step).filter(func(st): return not st.get("valid", true))
	if not broken.is_empty() and shown_step < n:
		history_notice.text += "\n%s no longer fits: %s" % [broken[0].label, broken[0].get("error", "")]
	if refusal != "":
		history_notice.visible = true
		history_notice.text = "✗ " + refusal + ("\n" + history_notice.text if shown_step < n else "")
	var waving: bool = not step_wave.is_empty() and step_wave.body == str(data.get("body", "")) and step_wave.step <= n
	for c in history_steps.get_children():
		history_steps.remove_child(c)
		c.queue_free()
	for i in n:
		var st: Dictionary = steps[i]
		var b := Button.new()
		b.name = "step%d" % (i + 1)
		b.text = str(st.label)
		b.add_theme_font_size_override("font_size", 11)
		var wave_here: bool = waving and step_wave.step == i + 1
		var filled := i + 1 == shown_step and not wave_here
		for state in ["normal", "hover", "pressed", "focus"]:
			b.add_theme_stylebox_override(state, _step_box(filled, state, i + 1 == shown_step))
		var detail := _fill(str(st.get("detail", "")), st.get("detail_mm", []))
		b.tooltip_text = "%d. %s%s%s" % [i + 1, (str(st.board) + ": ") if st.has("board") else "", st.label,
			(": " + detail) if detail != "" else ""]
		var later := i + 1 > shown_step
		var colour := Color.WHITE if filled else LATER if later else Color(0, 0, 0, 0)
		if wave_here and step_wave.state == "rejected" and not step_wave.get("fading", false):
			colour = Color(0, 0, 0, 0)        # the panel's own text colour reads on the red and on the empty part alike
		if not st.get("valid", true) and not later:
			colour = ERROR_RED if i + 1 != shown_step else colour
			b.tooltip_text += "\nNo longer fits: %s" % st.get("error", "")
		if colour.a > 0:
			for key in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
				b.add_theme_color_override(key, colour)
		b.set_meta("step_keys", step_keys[i])
		_preview_shared(b, data.get("summary", {}).get("affected", []))
		b.mouse_entered.connect(_hover_history_step.bind(b))
		b.mouse_exited.connect(_leave_history_step.bind(b))
		b.draw.connect(_draw_global_outline.bind(b))
		b.set_meta("later", later)
		b.set_meta("shown", i + 1 == shown_step)
		b.set_meta("wave", step_wave.state if wave_here else "")
		var step := i + 1
		b.pressed.connect(func(): scrub_to(step))
		b.gui_input.connect(_step_button_input.bind(step, b))
		history_steps.add_child(b)
		if wave_here: _attach_wave(b)


# ---------------- the step line (H451) ----------------
const STEP_LINE_TURN := 4.0              # how far the line goes past a row's last button (and before the next row's first) to turn
const STEP_LINE_WIDTH := 1.5


func _step_links() -> Array:
	"""The step line between the buttons, in step order, as text reads: along a row from one button's right side to the
	next one's left, and at a row's end out past the last button, down into the gap between the rows, back to before
	the next row's first button and into it. One entry per step after the first: {to (1-based step), points}."""
	var buttons := history_steps.get_children().filter(func(c): return c is Button and not c.is_queued_for_deletion())
	var links := []
	for i in range(1, buttons.size()):
		var a: Rect2 = buttons[i - 1].get_rect()
		var b: Rect2 = buttons[i].get_rect()
		var out := Vector2(a.end.x, a.get_center().y)
		var into := Vector2(b.position.x, b.get_center().y)
		var pts := PackedVector2Array([out])
		if b.position.y > a.position.y + a.size.y * 0.5:     # b starts a new row
			var gap_y := (a.end.y + b.position.y) * 0.5
			pts.append_array([Vector2(out.x + STEP_LINE_TURN, out.y), Vector2(out.x + STEP_LINE_TURN, gap_y),
				Vector2(into.x - STEP_LINE_TURN, gap_y), Vector2(into.x - STEP_LINE_TURN, into.y)])
		pts.append(into)
		links.append({"to": i + 1, "points": pts})
	return links


func step_line_points() -> PackedVector2Array:
	"""The whole step line (tests): each button's left and right middle in step order, with the links' turns between."""
	var buttons := history_steps.get_children().filter(func(c): return c is Button and not c.is_queued_for_deletion())
	var pts := PackedVector2Array()
	var links := _step_links()
	for i in buttons.size():
		var r: Rect2 = buttons[i].get_rect()
		if i > 0: pts.append_array(links[i - 1].points.slice(1, -1))
		pts.append_array([Vector2(r.position.x, r.get_center().y), Vector2(r.end.x, r.get_center().y)])
	return pts


func step_line_colour(to: int) -> Color:
	"""The link into step `to`: grey-green through the steps the board shows, grey after."""
	return Palette.STEP_LINE_SHOWN if to <= shown_step else Palette.STEP_LINE


func _draw_step_line() -> void:
	for link in _step_links():
		history_steps.draw_polyline(link.points, step_line_colour(link.to), STEP_LINE_WIDTH, true)


func _step_keys() -> Array:
	# The worker already includes the native feature's action stamps in its read-only fields.
	var by_name := {}
	for obj in data.get("objects", []):
		var ids := {}
		ids["feature:" + str(obj.name)] = true
		for field in obj.fields:
			if field.path == "SSOp" or field.path == "SSOps":
				for id in str(field.value).split(",", false): ids[id] = true
		by_name[obj.name] = ids.keys()
	return _steps().map(func(step): return by_name.get(step.feature, []))


func _hover_history_step(button: Button) -> void:
	_history_hover = button
	history_step_hovered.emit(button.get_meta("step_keys"))


func _leave_history_step(button: Button) -> void:
	if _history_hover != button: return
	_history_hover = null
	history_step_hovered.emit([])


func outline_history_step(keys: Array) -> void:
	_global_outline.clear()
	for key in keys: _global_outline[key] = true
	for button in history_steps.get_children(): button.queue_redraw()


func _draw_global_outline(button: Button) -> void:
	if button.get_meta("step_keys").any(func(key): return _global_outline.has(key)):
		button.draw_rect(Rect2(Vector2.ONE, button.size - Vector2(2, 2)), Palette.SELECTION_BOX, false, 1.5)


func _step_box(shown: bool, state: String, outlined := false) -> StyleBoxFlat:
	"""A step button's face: the shown step filled green (SHOWN_STEP), the rest outlined only (green while its wave
	runs, `outlined`)."""
	var box := StyleBoxFlat.new()
	box.set_corner_radius_all(4)
	box.content_margin_left = 6
	box.content_margin_right = 6
	box.content_margin_top = 1
	box.content_margin_bottom = 1
	box.set_border_width_all(1)
	box.border_color = Palette.SHOWN_STEP if shown or outlined else Palette.STEP_LINE
	box.bg_color = Palette.SHOWN_STEP if shown else Color(0.5, 0.5, 0.55, 0.15 if state == "hover" else 0.0)
	return box


func scrub_to(step: int) -> void:
	"""Show the board at `step` here at once and ask for it: one undo step per click while you stay in the board,
	one in all when you leave it (U06). `from` is the step on show, not the worker's last answer (clicks run ahead)."""
	var steps := _steps()
	if steps.is_empty(): return
	step = clampi(step, 1, steps.size())
	var at: Dictionary = steps[step - 1].get("at", {})    # T347: a group's steps that leave it alike show the last of them
	while not at.is_empty() and step < steps.size() and steps[step].get("at", {}) == at: step += 1
	# A board of the group stepped back on its own leaves the group between steps (`mixed`): a click on the step shown
	# still moves it, from no step (`prev_step` 0).
	var mixed: bool = _held_body == "" and bool(data.get("summary", {}).get("mixed", false))
	if step == shown_step and not mixed: return
	var from := shown_step
	shown_step = step
	_held_body = str(data.get("body", ""))
	refusal = ""
	_start_wave(_held_body, step, from)
	_fill_history()
	scrub_requested.emit(_held_body, step, 0 if mixed else from)


func _step_button_input(event: InputEvent, step: int, button: Button) -> void:
	"""A step's right-click (or Control-click, as on a Mac) opens its menu: a grey step's Apply just this step (H446);
	a shown fillet, chamfer, edge profile or screw hole's Bake in (T415), greyed with the reason once it's baked."""
	var mb := event as InputEventMouseButton
	if mb == null or not mb.pressed: return
	if mb.button_index != MOUSE_BUTTON_RIGHT and not (mb.button_index == MOUSE_BUTTON_LEFT and mb.ctrl_pressed): return
	get_viewport().set_input_as_handled()
	if step_menu == null:
		step_menu = PopupMenu.new()
		step_menu.name = "StepMenu"
		step_menu.id_pressed.connect(_step_menu_pressed)
		add_child(step_menu)
	step_menu.clear()
	var st: Dictionary = _steps()[step - 1]
	if step > shown_step and not st.get("ops", []).is_empty():
		step_menu.add_item("Apply just this step", 0)
	if step <= shown_step and st.get("drawn", false): step_menu.add_item("Edit outline", 4)
	if step <= shown_step and st.has("bake"):
		step_menu.add_item("Bake in · Later pulls and edges go on top of it", 2)
	elif step <= shown_step and st.get("baked", false):
		step_menu.add_item("Bake in · Already baked in", 3)
		step_menu.set_item_disabled(step_menu.item_count - 1, true)
	if not st.get("first", true): step_menu.add_item("Delete step", 5)        # the first is the board itself (H867)
	step_menu.add_item("Apply to current model · Already on the current path", 1)
	step_menu.set_item_disabled(step_menu.item_count - 1, true)
	step_menu.set_meta("step", step)
	step_menu.reset_size()
	step_menu.popup(Rect2i(Vector2i(button.get_global_transform() * mb.position), Vector2i.ZERO))     # where the click was (H862)
	step_menu_opened.emit(st)


func _step_menu_pressed(id: int) -> void:
	var step := int(step_menu.get_meta("step"))
	if id == 0: apply_step(step)
	elif id == 2: bake_step(step)
	elif id == 4: outline_requested.emit(str(data.get("body", "")), str(_steps()[step - 1].feature))
	elif id == 5: delete_step_requested.emit(step)


func bake_step(step: int) -> void:
	"""Bake in (T415): this fillet, chamfer, edge profile or screw hole becomes an ordinary step of the board, so it no
	longer moves to the end and later pulls, edges and holes go on top of it. FreeCAD reorders the steps; Properties
	reads them again when it answers."""
	var st: Dictionary = _steps()[step - 1] if step >= 1 and step <= _steps().size() else {}
	if not st.has("bake"): return
	edit_requested.emit({"type": "bake", "body": str(data.get("body", "")), "of": str(st.bake)})


func apply_step(step: int) -> void:
	"""Apply just this step (H446): the later `step` goes at once to just after the shown one, shown (G01), with the
	wave on its button; the steps between stay grey. FreeCAD makes it again by replay; refused, it goes back to its
	place (`step_refused`)."""
	var steps := _steps()
	if step <= shown_step or step > steps.size() or steps[step - 1].get("ops", []).is_empty(): return
	var body := str(data.get("body", ""))
	var at := shown_step
	var before: Array = steps.duplicate(true)
	var moved: Dictionary = steps[step - 1].duplicate(true)
	var predicted: Array = steps.duplicate(true)
	predicted.remove_at(step - 1)
	moved.active = true
	moved.valid = true
	predicted.insert(at, moved)
	data.summary.steps = predicted
	shown_step = at + 1
	_held_body = body
	refusal = ""
	_start_wave(body, shown_step, at)
	step_wave.applied = step               # where it goes back to if FreeCAD refuses it
	step_wave.restore = before
	_fill_history()
	apply_step_requested.emit(body, step, at, moved.ops)


func drop_step(step: int) -> int:
	"""Delete step (H867): its button goes at once (G01), the ones after it move up, and the wave runs on the step then
	shown until FreeCAD has done it; refused, everything goes back (`step_refused`). Returns the step then shown."""
	var steps := _steps()
	var before: Array = steps.duplicate(true)
	var left: Array = steps.duplicate(true)
	var of: String = str(steps[step - 1].get("body", ""))
	left.remove_at(step - 1)
	for i in range(step - 1, left.size()):                 # a group's steps say where each shape is then (T347)
		if left[i].get("at", {}).has(of): left[i].at[of] = int(left[i].at[of]) - 1
	var was := shown_step
	data.summary.steps = left
	shown_step = maxi(1, shown_step - 1) if step <= shown_step else shown_step
	_held_body = str(data.get("body", ""))
	refusal = ""
	_start_wave(_held_body, shown_step, was)
	step_wave.applied = step
	step_wave.restore = before
	_fill_history()
	return shown_step


func keep_step(step: int, why: String) -> void:
	"""Delete step, known at the click to be refused: the button turns red, and the notice says why (G10)."""
	var body := str(data.get("body", ""))
	_start_wave(body, step, shown_step)
	step_refused(body, step, why)


func show_step(body: String, step: int, members := {}) -> void:
	"""⌘Z or ⇧⌘Z moved this board's Board history (U06): move the green there at once, before FreeCAD answers (G01).
	A group's click (`members`, T347) counts its group's steps, so it moves the green only on that group's history."""
	if body != str(data.get("body", "")) or _steps().is_empty() or step < 1 or not _history_counts(members): return
	shown_step = clampi(step, 1, _steps().size())
	_held_body = body
	step_wave = {}
	refusal = ""
	set_process(false)
	_fill_history()


func release_history() -> void:
	"""Another piece, or none: stop holding the Board history block (and its wave)."""
	_held_body = ""
	step_wave = {}
	refusal = ""
	set_process(false)


# ---------------- the step button's wave (H425) ----------------
func _start_wave(body: String, step: int, from: int) -> void:
	"""The wave starts on the clicked button at once (G01) and runs to the waves' HOLD, then breathes."""
	step_wave = {"body": body, "step": step, "from": from, "state": "pending", "p": 0.0, "v": 1.0 / STEP_WAVE_DUR,
		"bphase": 0.0, "rt": -1.0}
	set_process(true)


func step_confirmed(body: String, step: int) -> void:
	"""FreeCAD built the board at the clicked step: the front runs on and the button finishes green."""
	if step_wave.get("body", "") != body or step_wave.get("step", -1) != step or step_wave.state != "pending": return
	step_wave.state = "ok"
	_mark_wave()


func step_refused(body: String, step: int, why: String) -> void:
	"""FreeCAD refused the clicked step (G10): the green goes back to where the board stayed at once, the clicked
	button turns red and fades back to a later step's grey, and the notice says why."""
	if step_wave.get("body", "") != body or step_wave.get("step", -1) != step: return
	step_wave.state = "rejected"
	step_wave.rt = 0.0
	shown_step = int(step_wave.from)
	if step_wave.has("restore"):           # an Apply refused (H446): the step goes back to its place, and turns red there
		data.summary.steps = step_wave.restore
		step_wave.step = int(step_wave.applied)
	refusal = why
	_fill_history()


func edited() -> void:
	"""An ordinary change was made: a refused click's reason goes from the notice (H425)."""
	if refusal == "": return
	refusal = ""
	if history_box.visible: _fill_history()


func _mark_wave() -> void:
	for b in history_steps.get_children():
		if b.get_meta("wave", "") != "": b.set_meta("wave", step_wave.get("state", ""))


func _attach_wave(b: Button) -> void:
	var face := Control.new()
	face.name = "wave"
	face.mouse_filter = Control.MOUSE_FILTER_IGNORE
	face.set_anchors_preset(Control.PRESET_FULL_RECT)
	face.show_behind_parent = true                    # under the button's outline and label
	face.clip_contents = true
	face.draw.connect(_draw_wave.bind(face))
	b.add_child(face)


func _process(delta: float) -> void:
	if step_wave.is_empty():
		set_process(false)
		return
	var w := step_wave
	var v0 := 1.0 / STEP_WAVE_DUR
	if w.state == "pending":
		# as waves.gd: run, ease into HOLD, then glide between BREATH_LO and HOLD while FreeCAD works
		var goal := Waves.HOLD
		if w.bphase > 0.0:
			var mid := (Waves.HOLD + Waves.BREATH_LO) * 0.5
			goal = mid + (Waves.HOLD - mid) * cos(w.bphase)
		var vdes := v0 * clampf((goal - (w.p + Waves.LEAD * w.v)) / Waves.SLOW, -1.0, 1.0)
		w.v += (vdes - w.v) * (1.0 - exp(-delta / Waves.TAU))
		if w.bphase > 0.0 or absf(w.v) < 0.15 * v0: w.bphase += Waves.BREATH_W * delta
	elif w.state == "ok":
		w.v += (v0 - w.v) * (1.0 - exp(-delta / Waves.TAU_UP))
		if w.p >= 1.0 + STEP_BAND:                 # the front has left the button: plain green from here
			step_wave = {}
			set_process(false)
			_fill_history()
			return
	else:
		w.rt += delta
		if w.rt >= Waves.REJECT_DUR and not w.get("fading", false):   # the red is across: its label goes back too
			w.fading = true
			_fill_history()
		if w.rt >= 2.0 * Waves.REJECT_DUR:          # red back across, then the fade to grey
			step_wave = {}
			set_process(false)
			_fill_history()
			return
	w.p += w.v * delta if w.state != "rejected" else 0.0
	if w.state == "pending": w.p = minf(w.p, Waves.HOLD)   # a long frame never carries the front past the hold
	for b in history_steps.get_children():
		var face = b.get_node_or_null("wave")
		if face != null: face.queue_redraw()


func wave_look() -> Dictionary:
	"""What the clicked button's wave shows now (tests, screenshots): its state, the fill colour behind the front,
	the front's colour and where it is (0..1 across the button), and the red's strength while it fades."""
	if step_wave.is_empty(): return {}
	var w := step_wave
	if w.state == "rejected":
		var red := 1.0 if w.rt < Waves.REJECT_DUR else 1.0 - smoothstep(0.0, 1.0, (w.rt - Waves.REJECT_DUR) / Waves.REJECT_DUR)
		return {"state": "rejected", "fill": ERROR_RED, "front": ERROR_RED,
			"at": 1.0 - smoothstep(0.0, 1.0, minf(w.rt / Waves.REJECT_DUR, 1.0)), "red": red}
	return {"state": w.state, "fill": Palette.SHOWN_STEP, "front": amber, "at": w.p, "red": 0.0}


func _draw_wave(face: Control) -> void:
	"""The clicked button's face: green behind an amber front (the edit wave's band), or a red front running back to
	the start and then fading out to the later step's grey. Every band is cut to the button's rounded shape."""
	var look := wave_look()
	if look.is_empty(): return
	var sz := face.size
	var at: float = look.at
	var radius := _button_radius(face)
	if look.state == "rejected":
		var red: Color = look.fill
		red.a = look.red
		_draw_rounded_band(face, at * sz.x, sz.x, red, radius)   # the red covers from the right back to its front
		return
	var x := clampf(at, 0.0, 1.0) * sz.x
	if x > 0.5: _draw_rounded_band(face, 0.0, x, look.fill, radius)
	var half := STEP_BAND * sz.x
	var steps := 8
	for k in steps:                                   # a soft amber band, strongest at the front
		var u0 := -1.0 + 2.0 * k / steps
		var u1 := -1.0 + 2.0 * (k + 1) / steps
		var c: Color = look.front
		c.a = exp(-pow((u0 + u1) * 0.5 * 1.6, 2.0)) * 0.95
		var x0 := clampf(x + u0 * half, 0.0, sz.x)
		var x1 := clampf(x + u1 * half, 0.0, sz.x)
		if x1 > x0: _draw_rounded_band(face, x0, x1, c, radius)


func _button_radius(face: Control) -> float:
	"""The corner radius of the step button's own face (its normal StyleBox), so the wave's corners match it."""
	var b := face.get_parent()
	var box = b.get_theme_stylebox("normal") if b is Control else null
	return float(box.corner_radius_top_left) if box is StyleBoxFlat else 0.0


func _round_inset(d: float, radius: float) -> float:
	"""How far a rounded rectangle's top edge sits below the top at distance `d` from its nearest side (0 inside the
	straight part, `radius` at the side itself)."""
	if radius <= 0.0 or d >= radius: return 0.0
	return radius - sqrt(maxf(0.0, radius * radius - (radius - d) * (radius - d)))


func _draw_rounded_band(face: Control, x0: float, x1: float, colour: Color, radius: float) -> void:
	"""A vertical band from x0 to x1 cut to the face's rounded rectangle: a polygon along its top and bottom edges."""
	var sz := face.size
	var r := clampf(radius, 0.0, minf(sz.x, sz.y) * 0.5)
	x0 = clampf(x0, 0.0, sz.x)
	x1 = clampf(x1, 0.0, sz.x)
	if x1 - x0 < 0.25: return
	var n := maxi(2, int(ceilf((x1 - x0) / 0.5)))    # a point every half pixel: smooth corners at 4x zoom too
	var top := PackedVector2Array()
	var bottom := PackedVector2Array()
	for i in n + 1:
		var x := x0 + (x1 - x0) * i / n
		var d := minf(x, sz.x - x)
		var inset := _round_inset(d, r)
		top.append(Vector2(x, inset))
		bottom.append(Vector2(x, sz.y - inset))
	bottom.reverse()
	top.append_array(bottom)
	face.draw_colored_polygon(top, colour)


func _name_input(event: InputEvent) -> void:
	if not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT
			and event.pressed and event.double_click and data.get("summary", {}).has("rename")): return
	piece_title.accept_event()
	rename_input.text = piece_title.text
	piece_title.hide()
	rename_input.show()
	rename_input.grab_focus()
	rename_input.select_all()


func _cancel_rename() -> void:
	if not rename_input.visible: return
	rename_input.hide()
	piece_title.show()


func _submit_rename(text: String) -> void:
	if not rename_input.visible: return
	var change: Dictionary = data.summary.rename.duplicate()
	_cancel_rename()
	change["type"] = "rename"
	change["label"] = text
	edit_requested.emit(change)


func _show_feature() -> void:
	for child in fields.get_children():
		fields.remove_child(child)
		child.queue_free()
	if data.get("objects", []).is_empty(): return
	var obj: Dictionary = data.objects[object_picker.selected]
	feature_name = obj.name
	var identity := Label.new()
	identity.text = "%s · %s" % [obj.name, obj.type]
	identity.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	fields.add_child(identity)
	var details := VBoxContainer.new()
	for entry in obj.fields:
		if entry.path in ["Label", "Length", "Width", "Height", "LengthFwd", "LengthRev", "Radius", "Size", "Size2", "Angle", "Count"] or entry.path.begins_with("Placement.") or entry.path.begins_with("Constraints."):
			_add_field(obj, entry, fields)
		else:
			_add_field(obj, entry, details)
	var toggle := Button.new()
	toggle.text = "Other native properties"
	toggle.toggle_mode = true
	toggle.toggled.connect(func(on):
		details.visible = on
		if not on or details.get_child_count() == 0: return
		var first_row := details.get_child(0) as Control
		# The button can be at the bottom edge of the scroll area. Reveal a row after layout.
		await get_tree().process_frame
		if is_instance_valid(first_row) and first_row.is_visible_in_tree():
			native_scroll.ensure_control_visible(first_row))
	fields.add_child(toggle)
	fields.add_child(details)
	details.hide()

func _add_field(obj: Dictionary, entry: Dictionary, parent: VBoxContainer) -> void:
	var box := VBoxContainer.new()
	parent.add_child(box)
	var label := Label.new()
	label.text = entry.name
	box.add_child(label)
	if str(entry.get("note", "")) != "":         # a native row's warning (H414: ModelThread is slow)
		var warn := Label.new()
		warn.text = str(entry.note)
		warn.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		warn.add_theme_font_size_override("font_size", 11)
		warn.add_theme_color_override("font_color", Color(0.85, 0.5, 0.1))
		box.add_child(warn)
	if not entry.editable:
		var value := Label.new()
		value.text = str(entry.value)
		value.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		value.tooltip_text = ("Read-only native property · " + str(entry.note)) if str(entry.get("note", "")) != "" else "Read-only native property"
		box.add_child(value)
		return
	var input := LineEdit.new()
	input.text = entry.expression if entry.expression != "" else str(entry.value)
	input.tooltip_text = "Native property: " + entry.path
	if entry.kind == "enum": input.tooltip_text += " · " + ", ".join(entry.choices)
	box.add_child(input)
	input.focus_entered.connect(func(): active_input = input)
	if entry.kind == "length": _tape_cell(input, obj.name, entry.path, entry.name)
	var controls := HBoxContainer.new()
	box.add_child(controls)
	var mode := OptionButton.new()
	mode.add_item("Value")
	if entry.kind in ["number", "length", "angle"]: mode.add_item("Expression")
	mode.select(1 if entry.expression != "" else 0)
	controls.add_child(mode)
	var note := Label.new()
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	note.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	note.text = "= " + str(entry.value) if entry.expression != "" else ""
	controls.add_child(note)
	mode.item_selected.connect(func(index):
		input.text = entry.expression if index == 1 else str(entry.value)
		note.text = "Replaces expression" if index == 0 and entry.expression != "" else "")
	var apply := Button.new()
	apply.text = "Apply"
	controls.add_child(apply)
	var submit := func():
		if not ready_to_edit: return
		var text := input.text
		if mode.selected == 0 and entry.kind == "length": text = Units.normalize_dashed_fractions(text)
		edit_requested.emit({"body": data.body, "object": obj.name, "property": entry.path,
			"mode": "expression" if mode.selected == 1 else "value", "value": text,
			"expected": {"value": entry.value, "expression": entry.expression}})
	apply.pressed.connect(submit)
	input.text_submitted.connect(func(_text): submit.call())
	_apply_on_leave(input)

func cancel_pick() -> void:
	direct_link = false
	picking_axis = -1
	pending.clear()
	preview_changed.emit(PackedVector3Array())
	if is_instance_valid(apply_fit): apply_fit.disabled = true

func _format_mm(mm: float) -> String:
	return str(format_length.call(mm))


func _parse_mm(text: String) -> float:
	var s := text.strip_edges()
	if s.ends_with(" mm"): s = s.substr(0, s.length() - 3).strip_edges()
	return float(s)


func _location_row(title: String, value: String, calculated := false) -> void:
	var row := HBoxContainer.new()
	summary.add_child(row)
	var label := Label.new()
	label.text = title
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(label)
	var field := Label.new()
	field.text = value
	if calculated: field.modulate = Color(0.65, 0.65, 0.7)
	row.add_child(field)


func _format_vector(values: Array) -> String:
	var lengths := PackedStringArray()
	for value in values: lengths.append(_format_mm(float(value)))
	return ", ".join(lengths)


func _show_location(location: Dictionary, with_position := true) -> void:
	if with_position:
		_location_row(location.label, _format_vector(location.value), location.has("slot"))
	if location.has("gap"):
		_location_row("Gap", _format_vector(location.gap))
		_location_row("Count", str(int(location.count)))
	if location.has("slot"):
		_location_row("Slot", str(int(location.slot)))
		_location_row("Nudge", _format_mm(float(location.nudge)))


const FOLLOWED_BY_FOLD := 3


static func _link_accent() -> Color:
	return Color(Palette.LINKED.r, Palette.LINKED.g, Palette.LINKED.b, 1.0)


static func _dominant_side(n: Array) -> int:
	if n.size() < 3: return -1
	var k := 0
	for i in 3:
		if absf(float(n[i])) > absf(float(n[k])): k = i
	return -1 if absf(float(n[k])) < 1e-6 else 2 * k + (1 if float(n[k]) > 0 else 0)


static func _face_name_from_normal(n: Array) -> String:
	var s := _dominant_side(n)
	return "" if s < 0 else ["left face", "right face", "front face", "back face", "bottom face", "top face"][s]


static func _follow_part(t: Dictionary) -> String:
	var kind := String(t.get("kind", ""))
	if kind == "attach": return "Position"
	if kind == "trim": return "Trim"
	var p := String(t.get("part", ""))
	if p.is_empty():
		var s := _dominant_side(t.get("normal", []))
		if s >= 0: p = ["left end", "right end", "front end", "back end", "bottom", "top"][s]
	return p.substr(0, 1).to_upper() + p.substr(1) if not p.is_empty() else "End"


static func _chain_label(accent: Color) -> Label:
	var chain := Label.new()
	chain.text = "⛓"
	chain.set_meta("link_accent", true)
	chain.add_theme_color_override("font_color", accent)
	return chain


func _untie_button(bid: String, tid: String) -> Button:
	var btn := Button.new()
	btn.name = "untie"
	btn.text = "Untie"
	btn.add_theme_font_size_override("font_size", 11)
	btn.pressed.connect(func(): edit_requested.emit({"type": "untie", "body": bid, "tie": tid}))
	return btn


static func _follow_target(t: Dictionary) -> String:
	var kind := String(t.get("kind", ""))
	var lbl := String(t.get("label", ""))
	var out := lbl
	if kind == "trim":
		out = "%s · its whole shape" % lbl
	elif kind == "tape":
		if out.begins_with("the "): out = out.substr(4)
		out = out.substr(0, 1).to_upper() + out.substr(1)
	elif kind == "pocket_floor":
		out = out.substr(0, 1).to_upper() + out.substr(1)
	else:
		var tf = t.get("target_face")
		var fn := _face_name_from_normal(tf.get("normal", [])) if tf is Dictionary else ""
		if not fn.is_empty(): out = "%s · %s" % [lbl, fn]
	var share := float(t.get("share", 1.0))
	if absf(share - 1.0) > 1e-6 and absf(share) > 1e-9:
		var div := 1.0 / share
		out += " ÷ %s" % (str(int(roundf(div))) if is_equal_approx(div, roundf(div)) else String.num(div, 4))
	if String(t.get("does", "")) == "paused":
		out += " · paused"
	return out


func _build_follows() -> void:
	"""H827 (W17): Follows (what this board follows) and under it Followed by (what follows this board)."""
	for child in follows_box.get_children():
		follows_box.remove_child(child)
		child.queue_free()
	var follows: Array = data.get("follows", [])
	var followed_by: Array = data.get("followed_by", [])
	if follows.is_empty() and followed_by.is_empty():
		follows_box.visible = false
		return
	follows_box.visible = true
	if not follows.is_empty():
		var head := Label.new()
		head.name = "follows_heading"
		head.text = "Follows"
		head.add_theme_font_size_override("font_size", 12)
		follows_box.add_child(head)
		for t in follows:
			follows_box.add_child(_follow_row(t))
	var by_section := _build_followed_by(followed_by)
	if by_section != null:
		follows_box.add_child(by_section)
	follows_box.add_child(HSeparator.new())


func _follow_row(t: Dictionary) -> Control:
	var accent := _link_accent()
	var row := HBoxContainer.new()
	row.name = "follow_" + String(t.get("id", "")).replace(":", "_")
	row.add_theme_constant_override("separation", 5)
	row.add_child(_chain_label(accent))
	var part := Label.new()
	part.text = _follow_part(t)
	part.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	part.clip_text = true
	part.add_theme_font_size_override("font_size", 12)
	row.add_child(part)
	var chip := PanelContainer.new()
	chip.name = "chip"
	chip.set_meta("link_chip", true)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(accent, 0.16)
	style.border_color = accent
	style.set_border_width_all(1)
	style.set_corner_radius_all(4)
	style.content_margin_left = 5
	style.content_margin_right = 5
	style.content_margin_top = 1
	style.content_margin_bottom = 1
	chip.add_theme_stylebox_override("panel", style)
	var tgt := Label.new()
	tgt.name = "target"
	tgt.text = _follow_target(t)
	tgt.set_meta("link_accent", true)
	tgt.add_theme_font_size_override("font_size", 11)
	tgt.add_theme_color_override("font_color", accent)
	chip.add_child(tgt)
	if String(t.get("does", "")) == "paused":
		chip.tooltip_text = "Paused while the target face is turned"
	row.add_child(chip)
	row.add_child(_untie_button(String(t.get("board", data.get("body", ""))), String(t.get("id", ""))))
	return row


func _build_followed_by(followed_by: Array) -> Control:
	"""W17: Followed by — kept self-contained so it is easy to remove if William dislikes it.
	Starts folded above FOLLOWED_BY_FOLD lines and builds folded rows lazily on first open."""
	if followed_by.is_empty():
		return null
	var box := VBoxContainer.new()
	box.name = "followed_by_box"
	box.add_theme_constant_override("separation", 3)
	var rows := VBoxContainer.new()
	rows.name = "followed_by_rows"
	rows.add_theme_constant_override("separation", 3)
	var populate := func() -> void:
		var accent := _link_accent()
		for t in followed_by:
			var row := HBoxContainer.new()
			row.name = "follower_" + String(t.get("id", "")).replace(":", "_")
			row.add_theme_constant_override("separation", 5)
			row.add_child(_chain_label(accent))
			var who := Label.new()
			who.text = String(t.get("board_label", t.get("board", "")))
			who.add_theme_font_size_override("font_size", 12)
			row.add_child(who)
			var part := Label.new()
			part.text = _follow_part(t).to_lower()
			part.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			part.clip_text = true
			part.add_theme_font_size_override("font_size", 11)
			part.add_theme_color_override("font_color", CALCULATED)
			row.add_child(part)
			row.add_child(_untie_button(String(t.get("board", "")), String(t.get("id", ""))))
			rows.add_child(row)
	if followed_by.size() <= FOLLOWED_BY_FOLD:
		var head := Label.new()
		head.name = "followed_by_heading"
		head.text = "Followed by"
		head.add_theme_font_size_override("font_size", 12)
		box.add_child(head)
		populate.call()
		box.add_child(rows)
	else:
		var toggle := Button.new()
		toggle.name = "followed_by_toggle"
		toggle.flat = true
		toggle.alignment = HORIZONTAL_ALIGNMENT_LEFT
		toggle.text = "▸ Followed by (%d)" % followed_by.size()
		toggle.add_theme_font_size_override("font_size", 12)
		var built := [false]
		rows.visible = false
		toggle.pressed.connect(func():
			if not built[0]:
				built[0] = true
				populate.call()
			rows.visible = not rows.visible
			toggle.text = ("%s Followed by (%d)" % ["▾" if rows.visible else "▸", followed_by.size()]))
		box.add_child(toggle)
		box.add_child(rows)
	return box


func _build_summary() -> void:
	for child in summary.get_children():
		summary.remove_child(child)
		child.queue_free()
	var board: Dictionary = data.boards.get(data.body, {})
	var location: Dictionary = data.get("summary", {}).get("location", {})
	var inline_position := _inline_position()
	var has_values: bool = not data.get("summary", {}).get("values", []).is_empty()
	var has_position_value: bool = data.get("summary", {}).get("values", []).any(func(s): return s.get("key", "") == "position")
	if not inline_position and not location.is_empty(): _show_location(location, not has_position_value)
	if board.is_empty() or not board.get("rectangular", true):
		var show_extents: bool = data.objects.is_empty() or _steps().is_empty() or not data.summary.get("values", []).any(
			func(section): return section.get("main", false) and not section.fields.is_empty())
		var dims: Array = data.get("summary", {}).get("dimensions", []) if show_extents or not has_values else []
		summary.visible = not dims.is_empty() or not board.is_empty() or not location.is_empty()
		if not dims.is_empty():
			var ro_title := Label.new()
			ro_title.text = "Overall size"
			summary.add_child(ro_title)
			for dim in dims:
				var row := HBoxContainer.new()
				summary.add_child(row)
				var k := Label.new()
				k.text = str(dim.get("label", ""))
				k.size_flags_horizontal = Control.SIZE_EXPAND_FILL
				row.add_child(k)
				var v := Label.new()
				v.text = _format_mm(float(dim.get("value_mm", 0.0)))
				v.tooltip_text = "Measured from the outside faces of the selection." + (
					"" if data.objects.size() > 0 else " A group's size comes from its boards: change a board to change it.")
				v.mouse_filter = Control.MOUSE_FILTER_PASS
				row.add_child(v)
		if not board.is_empty() and str(board.get("extrusion", "")) != "":
			var pick := Button.new()
			pick.text = "Pick face…"
			pick.pressed.connect(func():
				cancel_pick()
				picking_axis = 2
				result.text = "Click a planar face, edge or corner on another board · Esc cancels")
			summary.add_child(pick)
			var actions := HBoxContainer.new()
			summary.add_child(actions)
			mode_picker = OptionButton.new()
			for item in ["Butt to plane","Slice at plane","Fully reach plane"]: mode_picker.add_item(item)
			mode_picker.item_selected.connect(func(_i): _preview())
			actions.add_child(mode_picker)
			apply_fit = Button.new()
			apply_fit.text = "Apply fit"
			apply_fit.disabled = true
			apply_fit.pressed.connect(func():
				if not pending.is_empty():
					var pl := _target_face_plane(data.boards[pending.target], pending.face)
					var fref := {"normal": [pl.normal.x, pl.normal.y, pl.normal.z], "point": [pl.point.x, pl.point.y, pl.point.z]}
					edit_requested.emit({"type":"fit","body":data.body,"axis":pending.axis,"target_body":pending.target,"face":fref,"fit_mode":mode_picker.selected,"reverse":board.get("reverse",false)}))
			actions.add_child(apply_fit)
			result = Label.new()
			result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			result.text = str(board.get("result", ""))
			summary.add_child(result)
		return
	summary.visible = true
	var title := Label.new()
	title.text = "Axis     Dimensions             Position" if inline_position else "Axis     Dimensions"
	summary.add_child(title)
	var sum_dims: Array = data.get("summary", {}).get("dimensions", [])
	var linked_dim: Dictionary = {}
	var tape_rows: Array = []      # each tape-linked size or position: its formula row, under the grid
	for i in 3:
		var row := HBoxContainer.new()
		summary.add_child(row)
		var axis := Label.new()
		axis.text = "XYZ"[i]
		row.add_child(axis)
		var field := LineEdit.new()
		field.text = _format_mm(float(board.sizes[i]))
		if board.linked_axis == i:
			field.focus_entered.connect(func(): field.select_all.call_deferred())
			if i < sum_dims.size(): linked_dim = sum_dims[i]
		field.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		field.custom_minimum_size.x = 62
		var native_name: String = board.extrusion if i == 2 else board.plane
		# the board's sketch names its sides Constraints.Length / Constraints.Width and its Pad has Length (A54);
		# Width / Length / LengthFwd are the retired Part::Plane and Part::Extrusion names (A59)
		var props: Array = [["Constraints.Length", "Length"], ["Constraints.Width", "Width"], ["Length", "LengthFwd"]][i]
		var size_path := _native_path(native_name, props)
		var size_tape := _tape_link(native_name, size_path)
		field.tooltip_text = "Current evaluated length · Enter a new length to remove the fit" if board.linked_axis == i else "Size along the stock axis · Enter to apply"
		row.add_child(field)
		if board.linked_axis != i and size_path != "": _tape_cell(field, native_name, size_path, "XYZ"[i] + " size")
		if not size_tape.is_empty(): tape_rows.append(_tape_look(field, size_tape, "size_" + "xyz"[i]))
		_preview_shared(field, data.get("summary", {}).get("affected", []))
		if not board.fitted or board.linked_axis == i:
			field.gui_input.connect(func(event):
				if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
					if tape_armed: return      # the tape is waiting to fill a cell: a click here moves it, no fit pick
					cancel_pick()
					direct_link = true
					picking_axis = i
					result.text = "Type a length or click a face, edge or corner to link.")
		var root: Dictionary = data.objects[0]
		var path := "Placement.Base." + "xyz"[i]
		for entry in root.fields if inline_position else []:
			if entry.path != path: continue
			var position_input := LineEdit.new()
			position_input.text = _format_mm(_parse_mm(str(entry.value)))
			position_input.custom_minimum_size.x = 60
			position_input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			var position_tape := _tape_link(root.name, path)
			position_input.editable = entry.editable and (entry.expression == "" or not position_tape.is_empty())
			position_input.tooltip_text = "Position in the model · Enter to apply"
			if not position_input.editable:
				position_input.tooltip_text = "Position follows " + str(entry.expression) if entry.expression != "" else "FreeCAD controls this placement."
			row.add_child(position_input)
			if position_input.editable: _tape_cell(position_input, root.name, path, "XYZ"[i] + " position")
			if not position_tape.is_empty(): tape_rows.append(_tape_look(position_input, position_tape, "position_" + "xyz"[i]))
			elif data.has("support_label") and entry.expression == "":
				tape_rows.append(_support_look(position_input, str(data.support_label), "position_" + "xyz"[i]))
			position_input.focus_entered.connect(cancel_pick)
			position_input.text_submitted.connect(func(value):
				var mode := _cell_mode(root.name, entry.path, value)
				if mode == "value": value = Units.normalize_dashed_fractions(value)
				edit_requested.emit({"body":data.body,"object":root.name,"property":entry.path,"value":value,"mode":mode,"expected":{"value":entry.value,"expression":entry.expression}}))
			_apply_on_leave(position_input)
		field.text_submitted.connect(func(value):
			if board.linked_axis == i:
				edit_requested.emit({"type":"unfit","body":data.body,"axis":i,"value":Units.normalize_dashed_fractions(value)})
				return
			for obj in data.objects:
				if obj.name != native_name: continue
				for entry in obj.fields:
					if entry.path not in props: continue
					if entry.expression == "" or not _tape_link(native_name, entry.path).is_empty():
						var mode := _cell_mode(native_name, entry.path, value)
						if mode == "value": value = Units.normalize_dashed_fractions(value)
						edit_requested.emit({"body":data.body,"object":native_name,"property":entry.path,"value":value,"mode":mode,"expected":{"value":entry.value,"expression":entry.expression}})
					else: status.text = "Edit the existing expression in native properties."
					return
			status.text = "This size can't be set here; use native properties.")
		_apply_on_leave(field)
		var pick := Button.new()
		pick.text = "Pick face…"
		pick.disabled = board.fitted and board.linked_axis != i
		pick.pressed.connect(func():
			cancel_pick()
			picking_axis = i
			result.text = "Click a face, edge or corner on another rectangular board · Esc cancels")
		row.add_child(pick)
	for tape_row in tape_rows: summary.add_child(tape_row)
	if inline_position:   # translations are in the grid above; the board angles follow them
		for section in data.get("summary", {}).get("values", []):
			for entry in section.fields if section.key == "position" else []:
				if entry.get("unit") == "deg": _add_value(entry, summary)
	var actions := HBoxContainer.new()
	summary.add_child(actions)
	mode_picker = OptionButton.new()
	for item in ["Butt to plane","Slice at plane","Fully reach plane"]: mode_picker.add_item(item)
	mode_picker.item_selected.connect(func(_i): _preview())
	actions.add_child(mode_picker)
	apply_fit = Button.new()
	apply_fit.text = "Apply fit"
	apply_fit.disabled = true
	apply_fit.pressed.connect(func():
		if not pending.is_empty():
			var pl := _target_face_plane(data.boards[pending.target], pending.face)
			var fref := {"normal": [pl.normal.x, pl.normal.y, pl.normal.z], "point": [pl.point.x, pl.point.y, pl.point.z]}
			edit_requested.emit({"type":"fit","body":data.body,"axis":pending.axis,"target_body":pending.target,"face":fref,"fit_mode":mode_picker.selected,"reverse":board.get("reverse",false)}))
	actions.add_child(apply_fit)
	result = Label.new()
	result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	result.text = board.result
	summary.add_child(result)
	if not linked_dim.is_empty():
		var linked_label := Label.new()
		linked_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		var tgt := str(linked_dim.get("target_label", ""))
		var face := str(linked_dim.get("target_face", ""))
		var off := float(linked_dim.get("offset_mm", 0.0))
		var header_txt := "🔗 %s · %s" % [tgt, face] if face != "" else "🔗 %s" % tgt
		if absf(off) > 1e-6: header_txt += " (offset %s)" % _format_mm(off)
		linked_label.text = "%s\nCurrent evaluated length: %s" % [header_txt, _format_mm(float(linked_dim.get("value_mm", board.sizes[board.linked_axis])))]
		summary.add_child(linked_label)

func _inline_position() -> bool:
	"""A plain rectangular board shows its position beside its sizes."""
	var board: Dictionary = data.get("boards", {}).get(data.get("body", ""), {})
	var location: Dictionary = data.get("summary", {}).get("location", {})
	for section in data.get("summary", {}).get("values", []):
		if section.key == "position" and section.has("affected"): return false
	return not board.is_empty() and board.get("rectangular", true) and location.get("label", "Position") == "Position" \
		and not data.get("objects", []).is_empty() and data.objects[0].type != "Part::Mirroring"


func _build_values() -> void:
	for child in values_box.get_children():
		values_box.remove_child(child)
		child.queue_free()
	var board: Dictionary = data.get("boards", {}).get(data.get("body", ""), {})
	var grid: bool = not board.is_empty() and board.get("rectangular", true)   # sizes already shown beside the fits
	var one_board: bool = not data.get("objects", []).is_empty()
	if _lit.get("body", "") != str(data.get("body", "")): _lit = {}
	var group := ""
	for section in data.get("summary", {}).get("values", []):
		if grid and section.get("main", false):
			if section.get("key", "") == "shape":
				var pos_fields: Array = section.get("fields", []).filter(
					func(f): return str(f.get("key", "")).begins_with("shape.position."))
				if not pos_fields.is_empty():
					_add_section(section.merged({"fields": pos_fields}, true), one_board)
			continue
		if section.key == "position" and _inline_position(): continue
		if section.get("group", "") != "" and section.group != group:
			var heading := Label.new()
			heading.name = "group"
			heading.text = section.group
			heading.add_theme_font_size_override("font_size", 13)
			values_box.add_child(heading)
		group = section.get("group", "")
		if section.get("heading", "") != "":         # a board joined into this one (H898)
			values_box.add_child(HSeparator.new())
			var piece := Label.new()
			piece.name = "piece_" + str(section.key).replace(".", "_")
			piece.text = section.heading
			piece.add_theme_font_size_override("font_size", 15)
			values_box.add_child(piece)
		_add_section(section, one_board if group == "" else _is_lit(section))
	values_scroll.visible = values_box.get_child_count() > 0
	values_scroll.scroll_vertical = 0
	_focus_size()


var _type_size := ""        # the step whose first size takes the keyboard once its values are on show


func type_size_of(object: String) -> void:
	"""Open Properties at a step's size, ready to type (H864: a double-click on a hole's or a rounding's face)."""
	_type_size = object
	show()


func _focus_size() -> void:
	if _type_size == "": return
	for section in data.get("summary", {}).get("values", []):
		for entry in section.get("fields", []):
			var change = entry.get("edit")
			if not change is Dictionary or change.get("object", "") != _type_size: continue
			var box := values_box.get_node_or_null(_section_name(section))
			if box == null: continue
			var toggle = box.get_node_or_null("fold")
			if toggle != null: toggle.button_pressed = true
			var row = box.find_child("value_" + str(entry.key).replace(".", "_"), true, false)
			_type_size = ""
			if row != null:
				var input: LineEdit = row.get_node("input")
				input.grab_focus()
				input.select_all()
				values_scroll.ensure_control_visible.call_deferred(input)
			return
	_type_size = ""


func _fill(text: String, lengths: Array) -> String:
	"""A worker's '= 3 × {0}' with its lengths in display units."""
	for i in lengths.size(): text = text.replace("{%d}" % i, _format_mm(float(lengths[i])))
	return text


var _lit := {}      # the open line of a list: its board, key and title


func _is_lit(section: Dictionary) -> bool:
	return _lit.get("key", "") == section.key and _lit.get("title", "") == section.title


func _light(section: Dictionary, on: bool) -> void:
	"""A line of a list like Unique parts (T565) opened or closed: one is open at a time, and the model shows where it
	is (`show`, points in pairs)."""
	if on:
		_lit = {"body": str(data.get("body", "")), "key": section.key, "title": section.title}
		for other in values_box.get_children():
			var toggle = other.get_node_or_null("fold")
			if toggle != null and other.has_meta("group") and other.name != _section_name(section): toggle.button_pressed = false
	elif _is_lit(section): _lit = {}
	else: return                        # closed by the next one opening
	var lines := PackedVector3Array()
	if on:
		for p in section.show: lines.append(_vec(p))
	preview_changed.emit(lines)


static func _section_name(section: Dictionary) -> String:
	return "section_" + str(section.key).replace(".", "_")


func _add_section(section: Dictionary, open: bool) -> void:
	var box := VBoxContainer.new()
	box.name = _section_name(section)
	values_box.add_child(box)
	var body := VBoxContainer.new()
	var title := str(section.get("title", ""))
	var brief := _fill(str(section.get("summary", "")), section.get("summary_mm", []))
	if section.get("fold", false):           # shapes drawn on the board fold behind their name in an array's panel
		var toggle := Button.new()
		toggle.name = "fold"
		toggle.toggle_mode = true
		toggle.flat = true
		toggle.alignment = HORIZONTAL_ALIGNMENT_LEFT
		var label_for := func(on: bool) -> String: return ("▾ " if on else "▸ ") + title + ("  " + brief if brief != "" else "")
		toggle.button_pressed = open
		toggle.text = label_for.call(open)
		body.visible = open
		toggle.toggled.connect(func(on: bool):
			body.visible = on
			toggle.text = label_for.call(on))
		if section.has("group"):
			box.set_meta("group", section.group)
			toggle.toggled.connect(func(on: bool): _light(section, on))
			_preview_shared(toggle, section.affected)
			if open: _light(section, true)
		box.add_child(toggle)
	else:
		var heading := Label.new()
		heading.text = title
		heading.add_theme_font_size_override("font_size", 13)
		box.add_child(heading)
	if str(section.get("note", "")) != "":
		var note := Label.new()
		note.text = str(section.note)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		note.add_theme_font_size_override("font_size", 11)
		note.add_theme_color_override("font_color", CALCULATED)
		if section.has("edge_step"):
			var line := HBoxContainer.new()
			body.add_child(line)
			note.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			line.add_child(note)
			var change := Button.new()
			change.name = "ChangeEdges"
			change.text = "Change edges…"
			var step: Dictionary = section.edge_step.merged({"body": data.body, "title": title, "size_text": brief})
			change.pressed.connect(func(): edge_edit_requested.emit(step))
			line.add_child(change)
		else:
			(body if section.get("fold", false) else box).add_child(note)
	box.add_child(body)
	var affected: Array = section.get("affected", [] if section.key == "position" else data.summary.get("affected", []))
	for entry in section.get("fields", []): _add_value(entry, body, affected)
	for action in section.get("buttons", []):
		var button := Button.new()
		button.text = str(action.label)
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.pressed.connect(func(): _act(action))
		body.add_child(button)


func _value_text(entry: Dictionary) -> String:
	match str(entry.get("unit", "mm")):
		"mm": return _format_mm(float(entry.value))
		"deg": return "%s°" % String.num(float(entry.value), 4)
		"vector":
			var v: Array = entry.value
			return "%s, %s, %s" % [_format_mm(float(v[0])), _format_mm(float(v[1])), _format_mm(float(v[2]))]
	return str(int(entry.value))


func _add_value(entry: Dictionary, parent: VBoxContainer, affected: Array = []) -> void:
	var row := HBoxContainer.new()
	row.name = "value_" + str(entry.key).replace(".", "_")
	parent.add_child(row)
	var label := Label.new()
	label.text = str(entry.label)
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(label)
	var input := LineEdit.new()
	input.name = "input"
	input.custom_minimum_size.x = 120
	input.text = _value_text(entry)
	var change = entry.get("edit")
	input.editable = change != null
	input.tooltip_text = "Enter to apply" if change != null else _fill(str(entry.get("source", "")), entry.get("source_mm", []))
	if input.tooltip_text.is_empty(): input.tooltip_text = "FreeCAD calculates this value from its feature."
	_preview_shared(input, affected)
	if change != null and not change.has("type") and str(entry.get("unit", "mm")) == "mm" \
			and not str(change.property).begins_with("unique."):      # one board's own size takes no formula or tape
		_tape_cell(input, str(change.object), str(change.property), str(entry.label))
	if entry.key.begins_with("position.") and entry.unit == "deg":
		var axis: String = {"Yaw": "Z", "Pitch": "Y", "Roll": "X"}[entry.label]
		input.tooltip_text = "%s about %s · degrees" % [entry.label, axis]
		input.tooltip_text += "\nAt ±90° pitch, FreeCAD shows yaw as 0° and combines yaw and roll in the roll field."
	row.add_child(input)
	if entry.get("calculated", false):       # greyed with a dashed outline, and says what it comes from
		input.add_theme_color_override("font_color", CALCULATED)
		input.add_theme_stylebox_override("normal", StyleBoxEmpty.new())
		input.add_theme_stylebox_override("read_only", StyleBoxEmpty.new())
		var dash := Control.new()
		dash.name = "dashed"
		dash.mouse_filter = Control.MOUSE_FILTER_IGNORE
		dash.set_anchors_preset(Control.PRESET_FULL_RECT)
		input.add_child(dash)
		dash.draw.connect(func():
			var r := Rect2(Vector2(0.5, 0.5), dash.size - Vector2.ONE)
			for edge in [[r.position, Vector2(r.end.x, r.position.y)], [Vector2(r.end.x, r.position.y), r.end],
					[r.end, Vector2(r.position.x, r.end.y)], [Vector2(r.position.x, r.end.y), r.position]]:
				dash.draw_dashed_line(edge[0], edge[1], CALCULATED, 1.0, 3.0))
		var source := Label.new()
		source.name = "source_" + str(entry.key).replace(".", "_")
		source.text = _fill(str(entry.get("source", "")), entry.get("source_mm", []))
		source.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
		source.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		source.add_theme_font_size_override("font_size", 11)
		source.add_theme_color_override("font_color", CALCULATED)
		if entry.has("link"):
			parent.add_child(_link_row(entry, source))
			input.tooltip_text = "Linked to %s's %s · type /3 for a third of the way, or a number to unlink" % [
				entry.link.label, entry.link.face]
			if str(entry.link.get("kind", "")) == "tape":
				input.tooltip_text = "Measured with the tape, %s · type /2 for half, or a number to unlink" % entry.link.label
			elif str(entry.link.get("kind", "")) == "fit":      # a pull fitted up to a face (H619)
				input.tooltip_text = ("Fitted to %s's %s · type a number to unfit" if change != null else
					"Fitted to %s's %s · later steps build on this fit: step back to it in Board history to change it") % [
					entry.link.label, entry.link.face]
			if change != null:
				_apply_on_leave(input)
				input.text_submitted.connect(func(text: String): submit_value(entry, text))
			return
		parent.add_child(source)
		if change != null:
			input.tooltip_text = "Calculated %s · type to change %s" % [source.text,
				"its station position" if str(change.get("type", "")) == "move" else "what it comes from"]
	if change != null:
		_apply_on_leave(input)
		input.text_submitted.connect(func(text: String): submit_value(entry, text))


func apply_palette() -> void:
	"""Recolour every live link accent and chip in Properties when Palette.LINKED changes (H827, W17)."""
	var accent := _link_accent()
	for root in [follows_box, summary, values_box]:
		if root != null: _recolour_links(root, accent)


static func _recolour_links(node: Node, accent: Color) -> void:
	if node is Control:
		if node.get_meta("link_accent", false):
			node.add_theme_color_override("font_color", accent)
		if node.get_meta("link_chip", false):
			var sb := node.get_theme_stylebox("panel") as StyleBoxFlat
			if sb != null:
				sb.bg_color = Color(accent, sb.bg_color.a)
				sb.border_color = accent
			if node.has_meta("colour"): node.set_meta("colour", accent)
	for child in node.get_children():
		_recolour_links(child, accent)


func _support_look(input: LineEdit, support: String, key: String) -> Control:
	"""H709 (I125): a position that moves with the board this one is drawn on, shown the spreadsheet way: linked colour,
	with what it refers to under the grid (`= Board 1 · moves with it`) and a chain on its row. Typing a number over it
	still moves the board, which unties it (ties.property_edit_unties)."""
	var accent := _link_accent()
	input.set_meta("link_accent", true)
	input.add_theme_color_override("font_color", accent)
	input.tooltip_text = "Moves with %s · type a number to move it off (that unties it)" % support
	var row := HBoxContainer.new()
	row.name = "support_" + key
	row.alignment = BoxContainer.ALIGNMENT_END
	var chain := Label.new()
	chain.name = "chain"
	chain.text = "⛓"
	chain.set_meta("link_accent", true)
	chain.add_theme_color_override("font_color", accent)
	row.add_child(chain)
	var ref := Label.new()
	ref.name = "reference"
	ref.text = "= %s · moves with it" % support
	ref.set_meta("link_accent", true)
	ref.add_theme_font_size_override("font_size", 11)
	ref.add_theme_color_override("font_color", accent)
	row.add_child(ref)
	return row


func _link_row(entry: Dictionary, source: Label) -> Control:
	"""T345, W17: a linked cell's formula, `= [Board 2 · top face] ÷ 2`, with the reference as a coloured chip in
	Palette.LINKED; the plain `source` text stays under it for a reader without colour."""
	var accent := _link_accent()
	var link: Dictionary = entry.link
	var box := VBoxContainer.new()
	box.name = "link_" + str(entry.key).replace(".", "_")
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_END
	var eq := Label.new()
	eq.text = "="
	eq.add_theme_color_override("font_color", CALCULATED)
	row.add_child(eq)
	var chip := PanelContainer.new()
	chip.name = "chip"
	chip.set_meta("link_chip", true)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(accent, 0.22)
	style.border_color = accent
	style.set_border_width_all(1)
	style.set_corner_radius_all(4)
	style.content_margin_left = 5
	style.content_margin_right = 5
	chip.add_theme_stylebox_override("panel", style)
	var ref := Label.new()
	ref.name = "reference"
	ref.text = "%s · %s" % [link.label, link.face]
	ref.set_meta("link_accent", true)
	ref.add_theme_font_size_override("font_size", 11)
	ref.add_theme_color_override("font_color", accent)
	chip.add_child(ref)
	chip.tooltip_text = "%s to that face now" % _format_mm(float(link.get("distance_mm", 0.0)))
	if str(link.get("kind", "")) == "tape":
		ref.text = "%s tape" % link.label
		chip.tooltip_text = "The tape reads %s now" % _format_mm(float(link.get("distance_mm", 0.0)))
	row.add_child(chip)
	if float(link.get("factor", 1.0)) != 1.0:
		var share := Label.new()
		share.name = "share"
		var divisor := float(link.divisor)
		share.text = "÷ %s" % (str(int(divisor)) if divisor == roundf(divisor) else String.num(divisor, 9))
		share.set_meta("link_accent", true)
		share.add_theme_color_override("font_color", accent)
		row.add_child(share)
	box.add_child(row)
	source.visible = false      # kept for tests and readers of the snapshot text; the chip says the same
	box.add_child(source)
	return box


# ---------------- tape links (William, 2026-12-17) ----------------
func _native_path(object: String, paths: Array) -> String:
	"""The first of `paths` that `object` has among the snapshot's native rows ("" if none)."""
	for obj in data.get("objects", []):
		if obj.name != object: continue
		for entry in obj.fields:
			if entry.path in paths: return str(entry.path)
	return ""


func _native_row(object: String, path: String) -> Dictionary:
	for obj in data.get("objects", []):
		if obj.name != object: continue
		for entry in obj.fields:
			if entry.path == path: return entry
	return {}


func _tape_link(object: String, path: String) -> Dictionary:
	"""The tape link that sets `object`'s `path` (summary.tape_links), or {}."""
	for link in data.get("summary", {}).get("tape_links", []):
		if link.get("object", "") == object and link.get("property", "") == path: return link
	return {}


func _tape_cell(input: LineEdit, object: String, path: String, label: String) -> void:
	"""Clicking a length cell remembers it for the tape: pick the tape next, and its first measurement goes in. The
	cell the tape is waiting on stays outlined in amber while the panel rebuilds."""
	input.set_meta("tape_key", object + "|" + path)
	input.focus_entered.connect(func():
		if tape_armed: tokens_lit.emit([])
		tape_target = {"body": str(data.get("body", "")), "object": object, "property": path, "label": label}
		tape_armed = false
		tape_target_changed.emit())
	input.text_submitted.connect(func(_text: String):     # a value typed in: the click was for that, not the tape
		if tape_target.get("object", "") == object and tape_target.get("property", "") == path:
			forget_tape_target())
	input.gui_input.connect(func(event: InputEvent):
		if not (event is InputEventKey and event.pressed and not event.echo): return
		if tape_target.get("object", "") != object or tape_target.get("property", "") != path: return
		if event.keycode == KEY_ESCAPE and tape_armed:
			forget_tape_target()              # Esc in the waiting cell: the tape stops waiting for it
		elif event.keycode == KEY_T and not (event.ctrl_pressed or event.meta_pressed or event.alt_pressed \
				or event.shift_pressed) and input.text == str(input.get_meta("applied", input.text)) \
				and not (input.has_meta("formula_links") and input.has_selection()):     # a formula's name starts with a T (H626)
			input.accept_event()              # T in a cell left as it was picks the tape, not the letter
			tape_requested.emit())
	if tape_armed and tape_target.get("object", "") == object and tape_target.get("property", "") == path:
		var style := StyleBoxFlat.new()
		style.bg_color = Color(TAPE_CELL, 0.12)
		style.border_color = TAPE_CELL
		style.set_border_width_all(2)
		style.set_corner_radius_all(3)
		style.content_margin_left = 4
		style.content_margin_right = 4
		input.add_theme_stylebox_override("normal", style)
		input.add_theme_stylebox_override("focus", style)
		input.set_meta("tape_armed", true)


func _tape_links(object: String, path: String) -> Array:
	"""Every tape reference the cell holds (summary.tape_links), in stable colour order across undo and reload."""
	var out := []
	for link in data.get("summary", {}).get("tape_links", []):
		if link.get("object", "") == object and link.get("property", "") == path: out.append(link)
	# FreeCAD can enumerate the VarSets in either order. Keep TapeLink before TapeRef1, TapeRef2, … TapeRef10.
	out.sort_custom(func(a, b): return str(a.get("reference", "")).naturalnocasecmp_to(str(b.get("reference", ""))) < 0)
	return out


func _taken_reference(name: String) -> bool:
	for link in data.get("summary", {}).get("tape_links", []):
		if str(link.get("reference", "")) == name: return true
	return false


func _finish_token_insert() -> void:
	"""The worker has the new reference (a snapshot names it): the formula now names it too, at the cursor. A cell
	that held one reference in the worker's own form takes it after a `+` (the maths between is the person's to edit)."""
	if _token_insert.is_empty(): return
	var job := _token_insert
	_token_insert = {}
	var links := _tape_links(job.object, job.property)
	var fresh := -1
	for n in links.size():
		if str(links[n].get("reference", "")) == job.name: fresh = n
	if fresh < 0: return
	var text := str(job.text)
	var caret := int(job.caret)
	var others := links.filter(func(l): return l.get("reference", "") != job.name)
	if _is_single_reference(text, others):
		text = str(others[0].get("reference", "")) + ".Distance + "
		caret = text.length()
	var insert := "%s.Distance" % job.name
	text = text.substr(0, caret) + insert + text.substr(caret)
	var row := _native_row(job.object, job.property)
	edit_requested.emit({"body": data.body, "object": job.object, "property": job.property, "value": text,
		"mode": "expression", "expected": {"value": row.get("value", ""), "expression": row.get("expression", "")}})


func _cell_mode(object: String, path: String, text: String) -> String:
	"""A tape cell whose typed text names one of its own references is a formula (`expression`); anything else is a value."""
	for piece in formula_pieces(text, _tape_links(object, path)):
		if piece.has("ref"): return "expression"
	return "value"


func _is_single_reference(formula: String, links: Array) -> bool:
	"""The plain one-reference form the worker writes for a tape cell (`Name.Distance * Name.Share`)."""
	return links.size() == 1 and formula.strip_edges() == "%s.Distance * %s.Share" % [links[0].get("reference", ""), links[0].get("reference", "")]


static func formula_pieces(formula: String, links: Array) -> Array:
	"""A formula cut into pieces: {text} between references, {ref: index} for each `Name.Distance` naming one of
	`links`' references (its place in `links` picks its colour). `Name.Share` stays as text."""
	var names := []
	for link in links: names.append(str(link.get("reference", "")))
	var out := []
	var i := 0
	var rest_from := 0
	while i < formula.length():
		var hit := -1
		var length := 0
		if i == 0 or not (formula[i - 1] == "_" or formula[i - 1] == "." or formula[i - 1].to_upper() != formula[i - 1].to_lower() or formula[i - 1].is_valid_int()):
			for n in names.size():
				var token: String = names[n] + ".Distance"
				if names[n] != "" and formula.substr(i, token.length()) == token:
					hit = n
					length = token.length()
					break
		if hit >= 0:
			if i > rest_from: out.append({"text": formula.substr(rest_from, i - rest_from)})
			out.append({"ref": hit, "span": formula.substr(i, length)})
			i += length
			rest_from = i
		else:
			i += 1
	if rest_from < formula.length(): out.append({"text": formula.substr(rest_from)})
	return out


func _formula_row(input: LineEdit, link: Dictionary, links: Array, formula: String, key: String) -> Control:
	"""H626, William's Numbers picture: the cell's formula as typed, each reference a rounded token in its own colour,
	✗ and ✓ at the ends. The cell's own field holds the formula text (a reference is `Name.Distance`): the tokens
	redraw as it is typed, Backspace after one takes the whole token away, and the model lights each reference's ends."""
	var object := str(link.get("object", ""))
	var path := str(link.get("property", ""))
	input.text = formula
	input.set_meta("applied", formula)
	input.set_meta("formula_links", links)
	input.tooltip_text = "A formula over tape references: type maths between them · Return ✓ · Esc ✗"
	var box := HBoxContainer.new()
	box.name = "formula_" + key
	box.alignment = BoxContainer.ALIGNMENT_END
	var cancel := Button.new()
	cancel.name = "formula_cancel"
	cancel.text = "✗"
	cancel.flat = true
	cancel.focus_mode = Control.FOCUS_NONE
	cancel.pressed.connect(func():
		input.text = str(input.get_meta("applied", formula))
		_redraw_formula(box, input, links))
	box.add_child(cancel)
	var body := HBoxContainer.new()
	body.name = "tokens"
	box.add_child(body)
	var accept := Button.new()
	accept.name = "formula_accept"
	accept.text = "✓"
	accept.flat = true
	accept.focus_mode = Control.FOCUS_NONE
	accept.pressed.connect(func(): input.text_submitted.emit(input.text))
	box.add_child(accept)
	input.text_changed.connect(func(_t: String): _redraw_formula(box, input, links))
	input.focus_entered.connect(func(): _light_tokens(input, links))
	input.focus_exited.connect(func():
		if not tape_armed: tokens_lit.emit([]))
	input.gui_input.connect(func(event: InputEvent):
		if event is InputEventKey and event.pressed and event.keycode == KEY_BACKSPACE and not input.has_selection():
			var gone := _token_before_caret(input.text, input.caret_column, links)
			if not gone.is_empty():
				input.accept_event()
				input.text = input.text.substr(0, gone.start) + input.text.substr(gone.end)
				input.caret_column = gone.start
				_redraw_formula(box, input, links))
	_redraw_formula(box, input, links)
	return box


static func _token_before_caret(text: String, caret: int, links: Array) -> Dictionary:
	"""{start, end} of the reference that ends exactly at the caret (Backspace takes it whole), or {}."""
	var at := 0
	for piece in formula_pieces(text, links):
		var length: int = piece.span.length() if piece.has("span") else piece.text.length()
		if piece.has("ref") and at + length == caret: return {"start": at, "end": at + length}
		at += length
	return {}


func _redraw_formula(box: Control, input: LineEdit, links: Array) -> void:
	var body: Control = box.get_node("tokens")
	for child in body.get_children():
		body.remove_child(child)
		child.queue_free()
	for piece in formula_pieces(input.text, links):
		if piece.has("ref"):
			var colour: Color = _link_accent()
			var chip := PanelContainer.new()
			chip.name = "token_%d" % int(piece.ref)
			chip.set_meta("colour", colour)
			chip.set_meta("link_chip", true)
			var style := StyleBoxFlat.new()
			style.bg_color = Color(colour, 0.25)
			style.border_color = colour
			style.set_border_width_all(1)
			style.set_corner_radius_all(8)
			style.content_margin_left = 6
			style.content_margin_right = 6
			chip.add_theme_stylebox_override("panel", style)
			var label := Label.new()
			label.text = str(links[int(piece.ref)].get("label", "tape"))
			label.add_theme_font_size_override("font_size", 11)
			chip.add_child(label)
			chip.tooltip_text = "The tape reads %s now" % _format_mm(float(links[int(piece.ref)].get("distance_mm", 0.0)))
			chip.set_meta("reference", str(links[int(piece.ref)].get("reference", "")))
			body.add_child(chip)
		else:
			var text := Label.new()
			text.text = str(piece.text).replace("*", "×").replace("/", "÷").replace(".Share", "")
			text.add_theme_color_override("font_color", CALCULATED)
			body.add_child(text)
	_remember_chips.call_deferred(body)
	if input.has_focus() or (tape_armed and input.get_meta("tape_armed", false)): _light_tokens(input, links)


var _chip_memory := {}      # H628: reference name -> {rect, colour, text} of its chip as last drawn, for the crumble


func _remember_chips(body: Control) -> void:
	"""Where each chip sits once laid out: a reference that breaks is gone from the redrawn formula, so its chip's last
	place is kept to crumble there."""
	if not is_instance_valid(body) or not body.is_inside_tree(): return
	for chip in body.get_children():
		if chip is PanelContainer and chip.has_meta("reference"):
			_chip_memory[str(chip.get_meta("reference"))] = {"rect": chip.get_global_rect(),
				"colour": chip.get_meta("colour"), "text": (chip.get_child(0) as Label).text}


func crumble_chip(reference: String) -> bool:
	"""H628: a reference broke: its chip crumbles where it stood (the model's break plays the same red shards); the
	other tokens stay. False when the panel never drew that chip."""
	var seen: Dictionary = _chip_memory.get(reference, {})
	if seen.is_empty(): return false
	_chip_memory.erase(reference)
	var crumb := PanelContainer.new()
	crumb.name = "crumbling_" + reference
	crumb.top_level = true
	crumb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var colour := Palette.TIE_CRUMBLE
	var style := StyleBoxFlat.new()
	style.bg_color = Color(colour, 0.3)
	style.border_color = colour
	style.set_border_width_all(1)
	style.set_corner_radius_all(8)
	style.content_margin_left = 6
	style.content_margin_right = 6
	crumb.add_theme_stylebox_override("panel", style)
	var label := Label.new()
	label.text = str(seen.text)
	label.add_theme_font_size_override("font_size", 11)
	crumb.add_child(label)
	add_child(crumb)
	crumb.global_position = (seen.rect as Rect2).position
	crumb.size = (seen.rect as Rect2).size
	crumb.pivot_offset = crumb.size / 2.0
	var tween := crumb.create_tween().set_parallel(true)
	var seconds := 0.45
	tween.tween_property(crumb, "modulate:a", 0.0, seconds)
	tween.tween_property(crumb, "scale", Vector2(0.6, 0.6), seconds)
	tween.tween_property(crumb, "rotation", 0.35, seconds)
	tween.tween_property(crumb, "global_position:y", (seen.rect as Rect2).position.y + 14.0, seconds)
	tween.chain().tween_callback(crumb.queue_free)
	return true


func _light_tokens(input: LineEdit, links: Array) -> void:
	"""The tape's two ends light up in the model, in the colour of the token that names them (only references the
	formula text names now)."""
	var lights := []
	for piece in formula_pieces(input.text, links):
		if not piece.has("ref"): continue
		var colour: Color = _link_accent()
		var face = links[int(piece.ref)].get("face_lit")
		if face is Dictionary:      # H628: a face reference lights the picked face, not an end
			lights.append({"point": face.point, "normal": face.normal, "colour": colour})
			continue
		for point in links[int(piece.ref)].get("ends", []): lights.append({"point": point, "colour": colour})
	tokens_lit.emit(lights)


func _tape_look(input: LineEdit, link: Dictionary, key: String) -> Control:
	"""A size or position set by a tape link: greyed like a calculated value, with its formula row (the chip) to go
	under the grid. ÷2 there halves the share; a number of its own breaks the link."""
	input.add_theme_color_override("font_color", CALCULATED)
	input.tooltip_text = "Measured with the tape, %s · type /2 for half, or a number to unlink" % link.get("label", "")
	var links := _tape_links(str(link.get("object", "")), str(link.get("property", "")))
	var formula := str(_native_row(str(link.get("object", "")), str(link.get("property", ""))).get("expression", ""))
	if links.size() > 1 or (formula != "" and not _is_single_reference(formula, links)):
		return _formula_row(input, link, links, formula, key)
	var source := Label.new()
	source.name = "source_" + key
	var divisor := float(link.get("divisor", 1.0))
	source.text = "= %s tape%s" % [link.get("label", ""), "" if float(link.get("factor", 1.0)) == 1.0 else " ÷ %s" % (
		str(int(divisor)) if divisor == roundf(divisor) else String.num(divisor, 9))]
	return _link_row({"key": key, "link": link}, source)


var tape_cursor := {}         # H626: a formula cell's text and cursor when the tape took the keys
var _token_insert := {}       # H626: a token just measured: the formula edit that names it once the worker has it
var _token_serial := 0


func arm_tape(take_keys := true) -> Dictionary:
	"""The tape tool asks for the cell it fills: {who: "box" or "formula", label} (guide_tool's `tape_for`; a formula
	holds tape references, so a click on a face can add one), or {} when nothing waits (no cell clicked, another board
	on show, a value that isn't a length or follows a fit or expression of its own). Picking the tape (`take_keys`)
	takes the keys from the cell, putting back anything typed there unsent; a cell clicked while the tape is out keeps
	them, so its own typing still works (and a focus change from inside the cell's own focus signal would loop)."""
	tape_armed = false
	if tape_target.is_empty() or not visible or tape_target.body != str(data.get("body", "")): return {}
	var row := _native_row(tape_target.object, tape_target.property)
	if row.is_empty() or str(row.get("kind", "")) != "length" or not row.get("editable", false): return {}
	if str(row.get("expression", "")) != "" and _tape_link(tape_target.object, tape_target.property).is_empty() \
			and not _face_linked(tape_target.object, tape_target.property):
		_tape_note("%s follows an expression: type a number in it first, then measure" % tape_target.label)
		return {}
	cancel_pick()        # a size field's click also starts picking a face to fit to; the tape takes over
	tape_armed = true
	var focused := get_viewport().gui_get_focus_owner() if get_viewport() != null else null
	if take_keys and focused is LineEdit and is_ancestor_of(focused):
		if focused.has_meta("formula_links"):      # H626: a formula cell keeps what was typed; the token goes in at the cursor
			tape_cursor = {"text": focused.text, "caret": focused.caret_column}
		elif focused.has_meta("applied"): focused.text = str(focused.get_meta("applied"))
		focused.release_focus()      # keys go to the tape now: Esc cancels it, digits type its distance
	_tape_note("Tape: measure for %s · Esc cancels" % tape_target.label)
	_mark_armed_cell()
	var holds_references := not _tape_links(tape_target.object, tape_target.property).is_empty()
	return {"who": "formula" if holds_references else "box", "label": str(tape_target.label)}


func _face_linked(object: String, path: String) -> bool:
	"""A Length linked to another board's face (T345): a tape reading replaces that link, as a typed number does."""
	for section in data.get("summary", {}).get("values", []):
		for entry in section.get("fields", []):
			var change = entry.get("edit")
			if entry.has("link") and change is Dictionary and change.get("object", "") == object \
					and change.get("property", "") == path: return true
	return false


func _mark_armed_cell() -> void:
	for input in find_children("*", "LineEdit", true, false):
		if str(input.get_meta("tape_key", "")) == tape_target.object + "|" + tape_target.property:
			var style := StyleBoxFlat.new()
			style.bg_color = Color(TAPE_CELL, 0.12)
			style.border_color = TAPE_CELL
			style.set_border_width_all(2)
			style.set_corner_radius_all(3)
			style.content_margin_left = 4
			style.content_margin_right = 4
			input.add_theme_stylebox_override("normal", style)
			input.add_theme_stylebox_override("focus", style)
			input.set_meta("tape_armed", true)
			# The tape took focus from the editor, but the formula is still armed.
			if input.has_meta("formula_links"): _light_tokens(input, input.get_meta("formula_links"))


func _tape_note(text: String) -> void:
	status.text = text
	status.visible = true


func _on_focus_changed(control: Control) -> void:
	"""Another field of the panel clicked while the tape waits on a cell (one it can't fill, like an angle): the tape
	stops waiting, so its next measurement can't land in a cell the person has left."""
	if tape_target.is_empty() or control == null or not is_ancestor_of(control): return
	if control is LineEdit and control.has_meta("tape_key"): return
	forget_tape_target()


func forget_tape_target() -> void:
	"""Nothing waits for the tape: a click elsewhere, Esc, another tool or another board."""
	var was := tape_armed
	tape_target = {}
	tape_cursor = {}
	tape_armed = false
	for input in find_children("*", "LineEdit", true, false):
		if input.get_meta("tape_armed", false):
			input.remove_theme_stylebox_override("normal")
			input.remove_theme_stylebox_override("focus")
			input.set_meta("tape_armed", false)
	if was:
		tokens_lit.emit([])
		status.visible = false
		tape_target_changed.emit()


func submit_tape(tape: Dictionary) -> void:
	"""The tape's first measurement goes into the cell it was waiting on: `tape` is {a, b, along?} (a live link the
	worker keeps measuring), or {mm} when a distance was typed instead (a plain value, no link)."""
	if not tape_armed or tape_target.is_empty(): return
	var target := tape_target
	var cursor := tape_cursor
	forget_tape_target()
	var row := _native_row(target.object, target.property)
	if row.is_empty() or target.body != str(data.get("body", "")):
		_tape_note("That value is no longer on show; click it again, then measure")
		return
	var change := {"body": data.body, "object": target.object, "property": target.property, "mode": "value",
		"expected": {"value": row.value, "expression": row.expression}}
	if tape.has("mm"):
		change["value"] = String.num(float(tape.mm), 9) + " mm"
	elif not _tape_links(target.object, target.property).is_empty() or tape.has("face"):
		# H626: the cell already holds references: this one joins them as a token at the cursor, the value unchanged
		_token_serial += 1
		var names := []
		for link in _tape_links(target.object, target.property): names.append(str(link.get("reference", "")))
		var name := "TapeRef%d" % _token_serial
		while name in names or _taken_reference(name): 
			_token_serial += 1
			name = "TapeRef%d" % _token_serial
		var text := str(cursor.get("text", row.expression))
		if text == "": text = str(row.expression)
		_token_insert = {"object": target.object, "property": target.property, "name": name, "text": text,
			"caret": clampi(int(cursor.get("caret", text.length())), 0, text.length())}
		change["value"] = ""
		change["mode"] = "token"
		change["token"] = name
		if tape.has("face"): change["face"] = tape.face
		else: change["tape"] = tape
	else:
		change["value"] = ""
		change["tape"] = tape
	edit_requested.emit(change)


func _input(event: InputEvent) -> void:
	"""A click anywhere outside the field being typed in (the 3D view, a label) leaves it, as on a Mac (H442): Godot
	moves focus only to another control that takes it."""
	if not (event is InputEventMouseButton and event.pressed) or get_viewport() == null: return
	var owner := get_viewport().gui_get_focus_owner()
	if owner is LineEdit and is_ancestor_of(owner) and not owner.get_global_rect().has_point(event.position):
		owner.release_focus()


func _apply_on_leave(input: LineEdit) -> void:
	"""Leaving a field (a click elsewhere, Tab) applies a changed value exactly as Enter does; an unchanged one does
	nothing, and Esc puts the last applied value back (H442). A field taken away by a new snapshot applies nothing:
	its value belongs to what the panel showed before."""
	var built_for := data
	input.set_meta("applied", input.text)
	input.text_submitted.connect(func(text: String): input.set_meta("applied", text))
	input.gui_input.connect(func(event: InputEvent):
		if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
			input.text = str(input.get_meta("applied"))
			input.accept_event()
			input.release_focus())
	input.focus_exited.connect(func():
		if not input.editable or not is_same(built_for, data): return
		if input.text != str(input.get_meta("applied")): input.text_submitted.emit(input.text))


func rotation_snapshot() -> Dictionary:
	for section in data.get("summary", {}).get("values", []):
		if section.key == "position": return section.get("rotation", {})
	return {}


func submit_value(entry: Dictionary, text: String) -> void:
	"""Every value goes back as one op: a property_edit (H285 step 5), a copy's typed position as a move out of
	its row (the design's 'Take out of the row'), or a row's Number as an array_number (H292)."""
	if data.is_empty(): return
	var change: Dictionary = entry.edit
	var typed := text.strip_edges()
	var length: Dictionary = evaluate_length.call(typed) if str(entry.get("unit", "mm")) == "mm" else {}
	if str(change.get("type", "")) == "array_number":   # a row's Number: copies added or deleted at its end (H292)
		if not typed.is_valid_int() or int(typed) < 1:
			status.text = "Enter a whole number of boards, 1 or more"
			status.visible = true
			return
		edit_requested.emit({"type": "array_number", "body": change.body, "row": change.row, "number": int(typed),
			"adding": maxi(int(typed) - int(change.number), 0), "was": int(change.number),
			"respace": entry.get("respace")})
		return
	if str(change.get("type", "")) == "array_spacing":  # a row's world spacing vector (T468)
		var raw := typed
		if (raw.begins_with("(") and raw.ends_with(")")) or (raw.begins_with("[") and raw.ends_with("]")):
			raw = raw.substr(1, raw.length() - 2)
		var parts := raw.split(",")
		if parts.size() != 3:
			status.text = "Enter three lengths separated by commas (e.g. 0, 14\", 0)"
			status.visible = true
			return
		var vec := []
		for part in parts:
			var r: Dictionary = evaluate_length.call(part.strip_edges())
			if not r.get("ok", false):
				status.text = "Enter three valid lengths separated by commas (e.g. 0, 14\", 0)"
				status.visible = true
				return
			vec.append(float(r.mm))
		if Vector3(vec[0], vec[1], vec[2]).length() < 1e-4:
			status.text = "Row spacing cannot be zero"
			status.visible = true
			return
		edit_requested.emit({"type": "array_spacing", "body": change.body, "row": change.row, "vector": vec})
		return
	if str(change.get("type", "")) == "move":
		if not length.get("ok", false):
			status.text = "Enter a length"
			status.visible = true
			return
		var vector := [0.0, 0.0, 0.0]
		vector[int(change.axis)] = float(length.mm) - float(entry.value)
		edit_requested.emit({"type": "move", "targets": change.get("targets", [change.body]), "vector": vector, "detach": not change.has("targets")})
		return
	if entry.key.begins_with("position.") and entry.unit == "deg":
		var degrees = Units.parse_angle(typed)
		if degrees == null:
			status.text = "Enter an angle in degrees or radians"
			status.visible = true
			return
		edit_requested.emit({"body": data.body, "object": change.object, "property": change.property,
			"value": degrees, "mode": "value", "expected": change.expected, "rotation_draft": rotation_snapshot()})
		return
	if str(change.get("type", "")) == "unfit":      # a size fitted to a face (H619): a number takes the fit off
		if not Units.parse_share(typed).is_empty():
			status.text = "A fitted end keeps no share yet: pull a shape drawn on the board to the face and type /2 there"
			status.visible = true
			return
		if not length.get("ok", false):
			status.text = "Enter a length"
			status.visible = true
			return
		edit_requested.emit({"type": "unfit", "body": change.body, "axis": int(change.axis),
			"value": String.num(float(length.mm), 9) + " mm"})
		return
	if entry.has("link") and not Units.parse_share(typed).is_empty():
		length = {}      # /3 in a linked cell keeps the link at a third of the way; the worker reads it (T345)
	if length.get("ok", false): typed = String.num(float(length.mm), 9) + " mm"   # a bare number in the model's units (G06)
	elif str(entry.get("unit", "mm")) == "mm": typed = Units.normalize_dashed_fractions(typed)
	edit_requested.emit({"body": data.body, "object": change.object, "property": change.property,
		"value": str(change.template).replace("{}", typed), "mode": "value", "expected": change.expected})


func _act(action: Dictionary) -> void:
	if action.action == "detach":
		edit_requested.emit({"type": "detach", "targets": [action.body]})
	else:
		select_requested.emit(str(action.action), str(action.body))


func _vec(a: Array) -> Vector3:
	return Vector3(a[0],a[1],a[2])

func _target_face_plane(b: Dictionary, face: int) -> Dictionary:
	if not b.get("rectangular", true):
		var pfaces: Array = b.get("planar_faces", [])
		if face >= 0 and face < pfaces.size():
			return {"point": _vec(pfaces[face].point), "normal": _vec(pfaces[face].normal)}
		return {}
	var fe = b.get("fitted_end", null)
	if fe is Dictionary and int(fe.get("face", -1)) == face:
		return {"point": _vec(fe.point), "normal": _vec(fe.normal)}
	var i := floori(face / 2.0)
	var axis_n := _vec(b.axes[i])
	var side := face % 2
	return {"point": _vec(b.origin) + axis_n * float(b.sizes[i]) * side, "normal": axis_n if side else -axis_n}

func pick_reference(hit: Dictionary) -> void:
	var target: String = hit.get("body","")
	if target == data.body or not data.boards.has(target):
		result.text = "Pick a planar face on another board."
		return
	var src_ext := str(data.boards.get(data.body, {}).get("extrusion", ""))
	var dst_ext := str(data.boards[target].get("extrusion", ""))
	if src_ext != "" and src_ext == dst_ext:
		result.text = "Pick a planar face on another board."
		return
	var b: Dictionary = data.boards[target]
	var direction := _vec(data.boards[data.body].axes[picking_axis])
	var edge_point: Vector3 = hit.get("edge_point",hit.get("point",Vector3.ZERO))
	var candidates := []
	var face_count: int = 6 if b.get("rectangular", true) else b.get("planar_faces", []).size()
	for face in face_count:
		var plane := _target_face_plane(b, face)
		if plane.is_empty(): continue
		var outward: Vector3 = plane.normal
		var score := absf(outward.dot(direction))
		if hit.has("normal"):
			if outward.dot(hit.normal) < 0.999: continue
		else:
			if absf(outward.dot(edge_point - plane.point)) > 0.002: continue
		candidates.append({"face": face, "score": score})
	candidates.sort_custom(func(x,y): return x.score > y.score if x.score != y.score else x.face < y.face)
	var axis := picking_axis
	for candidate in candidates:
		pending = {"target":target,"face":candidate.face,"axis":axis}
		_preview()
		if apply_fit.disabled: continue
		picking_axis = -1
		if direct_link:
			direct_link = false
			apply_fit.pressed.emit()
		return
	pending.clear()
	result.text = "Choose a face reachable along this dimension."

func _preview() -> void:
	if pending.is_empty(): return
	var a: Dictionary = data.boards[data.body]
	var b: Dictionary = data.boards[pending.target]
	var axis: int = pending.axis
	var face: int = pending.face
	var i := floori(face / 2.0)
	var plane := _target_face_plane(b, face)
	var n: Vector3 = plane.normal
	var point: Vector3 = plane.point
	var d := _vec(a.axes[axis])
	var o := _vec(a.origin)
	if a.get("reverse",false):
		o += d * float(a.sizes[axis])
		d = -d
	var denom := d.dot(n)
	var u := (axis+1)%3
	var v := (axis+2)%3
	var dx := _vec(a.axes[u])*float(a.sizes[u])
	var dy := _vec(a.axes[v])*float(a.sizes[v])
	var corners := PackedVector3Array([o,o+dx,o+dx+dy,o+dy])
	var depths: Array[float] = []
	var lines := PackedVector3Array()
	apply_fit.disabled = true
	if absf(denom) > 0.000001:
		for c in corners: depths.append((point-c).dot(n)/denom)
	if depths.is_empty() or depths.min() <= 0.000001:
		result.text = "This plane cannot be reached along the selected axis."
		preview_changed.emit(lines)
		return
	var ends := PackedVector3Array()
	for j in 4:
		var length: float = [depths.min(),depths[j],depths.max()][mode_picker.selected]
		ends.append(corners[j]+d*length)
	for j in 4: lines.append_array(PackedVector3Array([corners[j],ends[j],ends[j],ends[(j+1)%4]]))
	preview_changed.emit(lines)
	var face_z := n
	var face_x := Vector3.RIGHT
	if b.get("rectangular", true):
		face_x = _vec(b.axes[(i+1)%3])
		if absf(face_x.dot(face_z)) > 0.999: face_x = _vec(b.axes[(i+2)%3])
	else:
		face_x = Vector3.RIGHT if absf(face_z.x) < 0.9 else Vector3.UP
		face_x = face_z.cross(face_x).normalized()
	var face_y := face_z.cross(face_x).normalized()
	face_x = face_y.cross(face_z).normalized()
	var source_x := _vec(a.axes[0])
	var source_z := _vec(a.axes[2])
	var relative := Basis(source_x,source_z.cross(source_x),source_z).inverse()*Basis(face_x,face_y,face_z)
	var angles := relative.get_euler(EULER_ORDER_ZYX)*180.0/PI
	var size_text := _format_mm(depths.min())
	if mode_picker.selected == 2: size_text = _format_mm(depths.max())
	elif mode_picker.selected == 1: size_text = "%s–%s" % [_format_mm(depths.min()), _format_mm(depths.max())]
	var face_name: String = FACE_NAMES[face] if b.get("rectangular", true) and face < FACE_NAMES.size() else "Face %d" % (face + 1)
	result.text = "%s → %s face\nResult: %s · X %.1f°  Y %.1f°  Z %.1f°" % [b.label,face_name,size_text,angles.x,angles.y,angles.z]
	apply_fit.disabled = false
