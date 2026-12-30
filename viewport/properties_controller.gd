extends RefCounted
## Coordinates Properties inspections, edits and Board history with the document, selection and worker.
## Inspections are the document's asks (requests.gd `ask`, `answer`): it numbers them and says which reply counts.

const Computer := preload("res://computer.gd")
const Document := preload("res://document.gd")
const Selection := preload("res://selection.gd")
const PropertyPanel := preload("res://property_panel.gd")
const Inference := preload("res://inference.gd")
const ArrayNumberDraft := preload("res://array_number_draft.gd")
const StepDeletion := preload("res://step_deletion.gd")

signal rotation_drafted

var edge_editor
var show_edge_base: Callable
var restore_edge_base: Callable
var _edge_step := {}
var _edge_ready := false

var rotation_prediction: Callable
var triangles: Callable         # T280: the presenter's mesh of a board in model mm, for a Number edit's draft
var light_tokens: Callable      # H626: the presenter's `light_tokens(lights)`, the formula cell's references lit in the model
var _document: Document
var _selection: Selection
var _panel: PropertyPanel
var _ties
var _snapshot_seq := -1
var _scrub_op := {}     # the latest Board history click's op, whose answer ends the wave on its button (H425)
var _left_shown := 1    # the step shown once the one being deleted is gone (H867)
var _deletion: StepDeletion
var _finish_reference_click := false
var _shown_unit := ""     # the group whose Properties is on show
var _applying := false    # true while _panel.message() tears down the focused field before sync() starts


func _init(document: Document, selection: Selection, panel: PropertyPanel, ties = null) -> void:
	_document = document
	_selection = selection
	_panel = panel
	_ties = ties
	_panel.refresh_requested.connect(request)
	_panel.edit_requested.connect(_edit)
	_panel.edge_edit_requested.connect(_change_edges)
	_panel.edge_done.connect(_done_edges)
	_panel.edge_cancel.connect(cancel_edges)
	_panel.visibility_changed.connect(func(): if not _panel.visible: _leave_edges())
	_panel.tokens_lit.connect(func(lights: Array): if light_tokens.is_valid(): light_tokens.call(lights))
	_panel.select_requested.connect(_select_from_panel)
	_panel.scrub_requested.connect(_scrub_board)
	_panel.apply_step_requested.connect(_apply_board_step)
	_deletion = StepDeletion.new(document)
	_panel.step_menu_opened.connect(_deletion.ask)
	_panel.delete_step_requested.connect(_delete_step)
	_document.sync_started.connect(_on_sync_started)
	_document.idle.connect(request)
	_document.op_added.connect(_on_op_added)
	_selection.selection_changed.connect(_on_selection_changed)


func invalidate() -> void:
	_leave_edges()
	_snapshot_seq = -1
	_document.requests.drop("inspect_properties")


func has_current_snapshot() -> bool:
	return _snapshot_seq == _document.seq


func _on_selection_changed() -> void:
	# When you leave a board, its Board history clicks become one Undo step (U06). A group's clicks are a run of their
	# own (T347), so leaving the group for one of its boards merges them too.
	var picked := _selection.selection
	var unit := _selection.inspection_unit()
	var keep := ""
	if not unit.is_empty():
		# The run's key is the one this selection's clicks get: a group's (`Document.group_key`) only when its clicks
		# name boards, known once that group's Properties is on show; a group not yet on show matches no run (a new
		# view merges the old one).
		keep = picked[0]
		if _group_request(unit):
			var members := _panel.step_members(1) if _shown_unit == str(unit.id) else {}
			if _shown_unit != str(unit.id): keep += " group ?"
			elif not members.is_empty(): keep += Document.group_key(members)
	_document.merge_board_scrubs(keep)
	request()


func _on_sync_started() -> void:
	_leave_edges()
	_snapshot_seq = -1
	if _panel.visible: _panel.message("Waiting for FreeCAD…")


func _on_op_added(op: Dictionary) -> void:
	if not Document.BOARD_HISTORY_OPS.has(op.get("type", "")): _panel.edited()


func request() -> void:
	_leave_edges()
	if not _panel.visible: return
	_document.requests.drop("inspect_properties")
	_snapshot_seq = -1
	var unit := _selection.inspection_unit()
	var body := str(_selection.selection.front()) if not unit.is_empty() else ""
	if body != str(_panel.data.get("body", "")) or unit.is_empty():
		_panel.release_history()
	if unit.is_empty():
		_panel.message("Select a piece or a compound to inspect its properties.", true)
		return
	if _document.busy() or not _document.opened:
		_panel.message("Waiting for FreeCAD…")
		return
	_panel.message("Reading properties…")
	var fields := {"body": body}
	var group := ""     # the group asked for ("" for a board), T347
	if _group_request(unit):
		fields["group"] = {"kind": unit.kind, "members": unit.bodies, "source": unit.id}
		group = str(unit.id)
	_document.requests.ask("inspect_properties", fields, _on_reply.bind(group))


func _group_request(unit: Dictionary) -> bool:
	"""Whether Properties reads this unit as a group (one picked component reads as its board)."""
	return unit.kind != "board" and not (unit.kind == "component" and _selection.selection.size() == 1)


func _on_reply(resp: Dictionary, counts: bool, group: String) -> void:
	if not counts or not _panel.visible: return
	if not resp.get("ok", false):
		_panel.message(str(resp.get("error", "Could not read properties")))
		return
	if _selection.selection.is_empty() or resp.properties.body != _selection.selection[0]: return
	_snapshot_seq = _document.seq
	var body: String = resp.properties.body
	var tree := _document.model_history_tree
	var branches := []
	var branch_boards := {}      # an undone step -> the board it was made on: any of a row's, whichever copy was clicked (H880)
	var unit := _selection.inspection_unit()
	var boards: Array = [body] + (unit.bodies.filter(func(b): return b != body) if unit.get("kind", "") == "row" else [])
	for row in tree.browse_rows(tree.nodes):
		if row.branch or row.get("diagnostic", false) or row.get("active", false): continue
		if not tree.selectable(row.id): continue
		var on := boards.find_custom(func(b): return _document.branch_affects(row.id, b))
		if on < 0: continue
		branches.append(row.id)
		branch_boards[row.id] = boards[on]
	_shown_unit = group
	var snapshot: Dictionary = resp.properties.duplicate()
	if not branches.is_empty(): snapshot.merge({"branch_steps": branches, "branch_boards": branch_boards})
	# The export on screen already knows the support of each separate piece (A61), and ties.gd holds the one follower list (H827).
	if _shown_unit == "":
		var children := []
		for board in _selection.shown_boards:
			var support: String = board.get("support", _selection.sits_on(board))
			if board.id == body and support != "":
				snapshot["support_label"] = _document.board_name(support)
			if support == body:
				children.append(_document.board_name(board.id))
		if not children.is_empty(): snapshot["attached_labels"] = children
		if _ties != null:
			var flw: Array = _ties.follows(body)
			if not flw.is_empty(): snapshot["follows"] = flw
			var by: Array = []
			for t in _ties.followed_by(body):
				var bid := String(t.get("board", ""))
				by.append(t.merged({"board_label": _document.board_name(bid)}))
			if not by.is_empty(): snapshot["followed_by"] = by
	_panel.display(snapshot)


func _change_edges(step: Dictionary) -> void:
	if not has_current_snapshot() or _document.busy(): return
	_edge_step = step
	_panel.release_history()
	_panel.message("")
	_panel.show_edge_edit(step, -1)
	var fields := StepDeletion.fields(step)
	_document.requests.ask("inspect_properties", {"body": step.body, "edge_step": fields, "outdir": _document.out_dir}, _on_edge_base)


func _on_edge_base(resp: Dictionary, counts: bool) -> void:
	if _edge_step.is_empty(): return
	if not counts or not resp.get("ok", false) or not resp.has("edge_preview") \
			or not show_edge_base.call(_edge_step.body, resp.edge_preview.mesh):
		_leave_edges()
		_panel.message(str(resp.get("error", "Could not show this step's edges. Refresh Properties to try again.")))
		return
	_edge_ready = true
	var count: int = edge_editor.begin_edge_edit(_edge_step.body, resp.edge_preview.picked)
	_panel.show_edge_edit(_edge_step, count)


func edge_input(screen: Vector2, click: bool) -> bool:
	if _edge_step.is_empty(): return false
	if _edge_ready:
		var count: int = edge_editor.edit_edge_at(screen, click)
		if click: _panel.show_edge_edit(_edge_step, count)
	return true


func edge_key(e: InputEventKey) -> bool:
	if _edge_step.is_empty(): return false
	if e.keycode == KEY_ESCAPE:
		cancel_edges()
		return true
	return e.keycode in [KEY_DELETE, KEY_BACKSPACE]


func _leave_edges() -> Array:
	if _edge_step.is_empty(): return []
	_edge_step = {}
	_panel.edge_buttons.hide()
	_document.requests.drop("inspect_properties")
	if not _edge_ready: return []
	_edge_ready = false
	var targets: Array = edge_editor.end_edge_edit()
	restore_edge_base.call()
	return targets


func cancel_edges() -> void:
	if _edge_step.is_empty(): return
	_leave_edges()
	request()


func _done_edges() -> void:
	if not _edge_ready or _panel.edge_done_button.disabled: return
	var change := StepDeletion.fields(_edge_step)
	var targets := _leave_edges()
	if targets.is_empty():
		request()
		return
	_edit(change.merged({"type": "change_edges", "targets": targets}))


func _edit(change: Dictionary) -> void:
	if _applying: return
	if not has_current_snapshot() or _document.busy():
		request()
		return
	if _selection.selection.is_empty(): return
	var kind := str(change.get("type", "property_edit"))
	var prediction := {}
	if kind == "rename":
		var target: Dictionary = _panel.data.get("summary", {}).get("rename", {})
		if _panel.data.body != _selection.selection[0] or target.get("kind") != change.get("kind") \
				or target.get("object_id") != change.get("object_id"): return
		change.erase("type")
	elif kind in ["move", "detach"]:              # a copy's typed position or Take out of the row (H285)
		if change.targets.any(func(b): return not _selection.selection.has(b)): return
		change.erase("type")
	elif kind == "array_number":                  # a row's Number (H292): each copy it adds gets a board ID, as ×N's do
		if not _selection.selection.has(change.body): return
		var made: Array = []
		for i in int(change.adding): made.append(_document.next_id("b"))
		var was := int(change.get("was", 0))
		var respace = change.get("respace")
		for key in ["type", "adding", "was", "respace"]: change.erase(key)
		change["new_ids"] = made
		if respace is bool: prediction = _array_number_prediction(change, was, respace)
	elif kind == "array_spacing":                 # a row's world spacing vector (T468)
		if not _selection.selection.has(change.body): return
		change.erase("type")
	elif kind == "untie":                         # Properties Follows / Followed by Untie (H827)
		if String(change.get("body", "")).is_empty() or String(change.get("tie", "")).is_empty(): return
		change.erase("type")
	elif _selection.inspection_unit().is_empty() or change.body != _selection.selection[0]: return
	if (kind == "property_edit" and change.get("mode") == "value") or kind == "unfit":
		change["default_unit"] = str(_panel.default_unit.call())   # a bare number is in the model's units
	if change.has("rotation_draft"):
		var placement: Dictionary = change.rotation_draft
		change.erase("rotation_draft")
		prediction = rotation_prediction.call(change, placement)
	_document.add_action(kind, change, prediction)
	if not prediction.is_empty(): rotation_drafted.emit()
	_snapshot_seq = -1
	_applying = true
	_panel.message("Applying property…")
	_applying = false
	_document.flush_sync()


func _array_number_prediction(change: Dictionary, was: int, respace: bool) -> Dictionary:
	"""T280 (G01): the row's new copies, deletions and (for /N) moved copies, drawn before FreeCAD answers. The
	panel's Number says whether the kept copies spread again (`respace`); a row that can't say gets no draft."""
	if not triangles.is_valid(): return {}
	var members: Array = _selection.body_row.keys().filter(func(b): return _selection.body_row[b] == change.body)
	if not members.has(change.body): members.append(change.body)
	return ArrayNumberDraft.predict(change.body, members, was, int(change.number), change.new_ids, respace, triangles)


func _scrub_board(body: String, step: int, from_step: int) -> void:
	"""Board history in Properties (T312): one undo step per click while the board stays selected, one in all when you
	leave it (U06, `_on_selection_changed`). Unlike a typed value it doesn't wait for FreeCAD: the panel already
	shows the step."""
	if _selection.selection.is_empty() or _selection.selection[0] != body: return
	_scrub_op = _document.scrub_board(body, step, from_step, _panel.step_members(step))


func _apply_board_step(body: String, step: int, at: int, step_ops: Array) -> void:
	"""Right-click a grey step > Apply just this step (H446): a Board history action like a click (U06). The panel
	already shows it as step `at + 1`, with its wave."""
	if _selection.selection.is_empty() or _selection.selection[0] != body: return
	_scrub_op = _document.apply_board_step(body, step, at, step_ops)


func _delete_step(step: int) -> void:
	"""Right-click a step > Delete step (H867). FreeCAD was asked when the menu opened, so the board without it shows at
	once, or why it can't go; a click faster than the answer goes with its wave alone."""
	if _selection.selection.is_empty() or _selection.selection[0] != str(_panel.data.get("body", "")): return
	var st: Dictionary = _panel.data.summary.steps[step - 1]
	var why := _deletion.refusal(st)
	if why != "":
		_panel.keep_step(step, _document.readable_ids(why))
		return
	var prediction := _deletion.prediction(st, triangles)
	_left_shown = _panel.drop_step(step)
	_scrub_op = _document.add_action("delete_step", StepDeletion.fields(st), prediction)
	_selection.say.emit(Computer.words("Deleted step %d, %s. {cmd}Z brings it back") % [step, st.label])


func on_sync_applied(result: Dictionary) -> void:
	"""FreeCAD's answer for the latest Board history click: its button finishes green, or red with the reason (H425). A click
	no longer in the list (merged away, back where its run began) left the board on the step shown: green too."""
	if _scrub_op.is_empty(): return
	var op := _scrub_op
	_scrub_op = {}
	var deleted: bool = op.type == "delete_step"
	var step := _left_shown if deleted else _step_shown(op)
	var body: String = str(_panel.data.get("body", "")) if deleted else str(op.body)      # a group's step names its own board
	for o in result.get("ops", []):
		if o.get("id", "") == op.id and o.get("status", "") != "ok":
			_panel.step_refused(body, step, _document.readable_ids(str(o.get("message", ""))))
			return
	_panel.step_confirmed(body, step)


func _select_from_panel(action: String, bid: String) -> void:
	"""The Properties panel's Select the row (from a copy) and Select Board 1 (from a row), H285."""
	if action == "select_row":
		var path := _selection.context_path()
		var row_level := -1
		for i in path.size():
			if path[i].kind == "row": row_level = i
		if row_level > 0: _selection.go_to_level(row_level - 1)
		elif _selection.context.begins_with("row:"): _selection.leave_context()
		_selection.set_selection(_selection.unit_of(bid).get("bodies", [bid]))
	elif action == "select_board":
		if _selection.unit_of(bid).get("kind", "board") != "board": _selection.enter_context_of(bid)
		_selection.set_selection([bid])


func on_history_undone(op: Dictionary) -> void:
	if Document.BOARD_HISTORY_OPS.has(op.get("type", "")):
		_panel.show_step(str(op.body), int(op.get("prev_step", 0)), op.get("members", {}))


func show_history_tip(op: Dictionary) -> void:
	if Document.BOARD_HISTORY_OPS.has(op.get("type", "")):
		_panel.show_step(str(op.body), _step_shown(op), op.get("members", {}))


static func _step_shown(op: Dictionary) -> int:
	# Apply leaves the replayed step at `at + 1` (H446).
	return int(op.at) + 1 if op.type == "board_apply_step" else int(op.step)


func outline_history_step(id: String) -> void:
	var node: Dictionary = _document.model_history_tree.display_step(id)
	var op: Dictionary = node.get("op", {})
	var keys := [op.id] if not op.is_empty() else []
	if op.has("object"): keys.append("feature:" + str(op.object))
	if op.get("type", "") == "set_board_tip":
		var feature := _panel.history_feature(str(op.body), int(op.step), op.get("members", {}))
		if not feature.is_empty(): keys.append("feature:" + feature)
	_panel.outline_history_step(keys)


func handle_reference_input(event: InputEvent, inference: Inference) -> bool:
	var left: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT
	if _finish_reference_click and left:
		_finish_reference_click = false
		if not event.pressed: return true
	if not _panel.visible or _panel.picking_axis < 0: return false
	if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		_panel.cancel_pick()
		request()
		return true
	if not left: return false
	if event.pressed:
		_finish_reference_click = true  # swallow this click's release too
		var hit := inference.pick(event.position)
		var near := inference.point(event.position, str(_panel.data.body))
		if near.get("kind", "") in ["midpoint", "on edge", "endpoint"] and _panel.data.boards.has(near.body):
			hit = near
		_panel.pick_reference(hit)
	return true
