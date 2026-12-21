extends Node
## The measurements box (VCB, T75): the typed value at the bottom right, what it's labelled, and where the typed
## text goes. `m.measure`; tools and tests read `m.measure.vcb`, `.typing`, `.length_pending`, `.ui_box`; main keeps `apply_vcb()` and `_update_vcb()`.
## A worker length reply reaches `typed()` only if the document's requests say it answers the latest length ask
## while the model and its state are unchanged (requests.gd `answer`), and the tool and tool state it was asked for
## still hold: a keypress, click or tool change cancels the pending input.
##
## Routes count syntax and anything a tool's `typed_raw()` claims (Centre Arc degrees) to tools; strips/restores
## Arc's `r` radius suffix around length evaluation; evaluates lengths locally (`units.gd`), sends what it declines
## as `length` (with `default_unit`, through the document's requests), and drops stale replies. Owns display units (`default_units`: preferences ->
## `user://settings.cfg` `[units] last` outside test mode -> `fallback_spec`; preference changes never alter the open
## model's units) and resends `set_units` after open/reconnect if unanswered.
## Entry points: build, update, apply, on_length, type_char, backspace, stop_typing.
##
## Move counts and Centre Arc angles reach the tool as typed. Lengths are worked out by units.gd and handed
## to the tool in mm; only what it declines waits for a `length` reply from FreeCAD (T32).
## `typing` (I48): once the box is clicked or typed in, Delete / Backspace edit it until a click in the view or a
## new selection.

const Units := preload("res://units.gd")
const Status := preload("res://status.gd")
const FIRST_UNIT_PROMPT := "Include a unit on your first length (e.g. 4\" or 100mm); future lengths use that system (change in Preferences)."

var m                               # main.gd: tools, tool, client, doc, model_path, seq, UI styling
var status: Status
var ui                              # supplied by ui.gd; standalone users fall back to m.ui
var mismatch_log                    # supplied by Main; standalone MeasureBox users have no diagnostics
var vcb := ""                       # the text typed so far
var last_value := ""                # last committed/dragged value kept in the box, selected in system blue
var _live_value := ""               # live vcb_value seen during a gesture, promoted to last_value on commit
var _last_seq := 0                  # last doc.seq seen, to detect committed actions vs undo/cancel
var typing := false                 # the measurements box has Delete/Backspace: since a click on it or a typed key, until a click in the view (I48)
var length_id: int:                 # the latest length ask's request_id (requests.gd numbers it)
	get: return int(m.doc.requests.ask_ids.get("length", 0)) if m != null and m.doc != null else 0
var length_pending := {}            # a length waiting for startup facts or a FreeCAD reply: the tool, its state, the text
var waiting_for_startup_units := false

# Display units (I57, I59, I62): shown immediately, saved in the model's .FCStd Meta via set_units.
var units := Units.DEFAULT_SPEC     # canonical '<format>:<rounding>'
var fallback_spec := Units.DEFAULT_SPEC
var settings_path := ""             # user://settings.cfg in the app; "" in tests unless a test supplies a temp path
var pref_default_units := ""        # from preferences.json units.default (I62, I63); "" if not set
var units_dirty := false            # local choice not yet acknowledged by the worker (resent on reconnect)
var units_user_set := false         # user picked units for this model before its open reply arrived
var units_explicit := false         # true once units came from saved Meta, Units menu, or first typed explicit unit (I67)
var units_pending_rev := 0          # revision a set_units reply said it will save as (resent if worker restarts unsaved)
var units_seq := 0                  # numbers set_units requests; stale replies are ignored

var ui_label: Label                 # what the box measures (the tool's vcb_label)
var ui_box: PanelContainer
var ui_value: Label
var _style: StyleBoxFlat
var _style_typing: StyleBoxFlat
var _style_selected: StyleBoxFlat


func init_units(cfg_path := "", fallback := Units.DEFAULT_SPEC) -> void:
	settings_path = cfg_path
	fallback_spec = fallback
	units = default_units()
	units_dirty = false
	units_user_set = false
	units_explicit = false
	units_pending_rev = 0


func default_units() -> String:
	"""Preference default (I62, I63), else last units used (settings.cfg), else fallback_spec (fractional inches 1/16\" in the app, mm in tests; I57)."""
	if pref_default_units != "":
		var pref := Units.parse_spec(pref_default_units)
		if pref.ok: return pref.spec
	if settings_path != "":
		var cfg := ConfigFile.new()
		if cfg.load(settings_path) == OK:
			var saved := Units.parse_spec(String(cfg.get_value("units", "last", "")))
			if saved.ok: return saved.spec
	return fallback_spec


func has_saved_default_units() -> bool:
	"""True if test isolation (no settings_path), a valid preference default, or a saved last-used unit exists (I70)."""
	if settings_path == "": return true
	if pref_default_units != "":
		if Units.parse_spec(pref_default_units).ok: return true
	var cfg := ConfigFile.new()
	if cfg.load(settings_path) == OK:
		if Units.parse_spec(String(cfg.get_value("units", "last", ""))).ok: return true
	return false


func _remember_units(spec: String) -> void:
	if settings_path == "": return
	var cfg := ConfigFile.new()
	cfg.load(settings_path)
	cfg.set_value("units", "last", spec)
	cfg.save(settings_path)


func default_unit() -> String:
	"""The unit a bare typed number takes (I59)."""
	return Units.default_unit_of(units)


func default_length_mm() -> float:
	"""A starting length for a tool with none of its own (H622): 1/8" in inch units, else 3 mm."""
	return 3.175 if default_unit() in ["in", "ft", "yd"] else 3.0


func format_length(mm: float, down := false) -> String:
	return Units.format_length(mm, units, 0, down)


func _is_opened() -> bool:
	return m != null and m.doc != null and m.doc.opened


func _send_units() -> void:
	if m == null or m.client == null or m.doc.model_path == "": return
	units_seq += 1
	m.client.send({"cmd": "set_units", "model": m.doc.model_path, "units": units, "seq": units_seq})


func _notify_units_changed() -> void:
	update()
	if m == null: return
	m.menus.update_units_menu()
	if m.has_method("_update_tip") and m.has_method("_cursor_pos") and m.get("ui_tip") != null:
		m._update_tip(m._cursor_pos())


func set_units(spec: String, from_user := true) -> bool:
	"""Switch display units immediately (never waits on FreeCAD) and persist to the model."""
	var parsed := Units.parse_spec(spec)
	if not parsed.ok: return false
	units = parsed.spec
	if from_user:
		units_user_set = true
		units_explicit = true
		_remember_units(units)
	units_dirty = true
	_notify_units_changed()
	if _is_opened(): _send_units()
	return true


func set_format(fmt: String) -> bool:
	return set_units(Units.with_format(units, fmt), true)


func set_precision(prec: String) -> bool:
	return set_units(Units.with_precision(units, prec), true)


func reset_for_model() -> void:
	"""Switching models: forget the old model's in-flight units request and start from last units used."""
	clear_last()
	units_seq += 1
	units_user_set = false
	units_explicit = false
	units_dirty = false
	units_pending_rev = 0
	units = default_units()
	_notify_units_changed()


func on_opened(resp: Dictionary, adopt := true) -> void:
	"""Model opened: adopt its saved units unless the user already picked units meanwhile; if none saved (new or
	pre-T66 / unreadable file, I62/I67), keep last units used without locking so the first typed length with an
	explicit unit can set them."""
	if not adopt:
		if units_user_set: _send_units()
		return
	if units_user_set:
		units_explicit = true
		_send_units()
		return
	var saved := Units.parse_spec(String(resp.get("units", "")))
	if saved.ok:
		units = saved.spec
		units_explicit = true
		units_dirty = false
		units_pending_rev = 0
		_notify_units_changed()
	else:
		units_explicit = false
		units_dirty = false


func on_reloaded(resp: Dictionary) -> void:
	"""Outside save reloaded (A36): take the units from FreeCAD's file (or leave unset if the file has none)."""
	units_user_set = false
	var saved := Units.parse_spec(String(resp.get("units", "")))
	if saved.ok:
		units = saved.spec
		units_explicit = true
		units_dirty = false
		units_pending_rev = 0
		_notify_units_changed()
	else:
		units_explicit = false
		units_dirty = false


func on_set_units_reply(resp: Dictionary) -> void:
	if int(resp.get("seq", -1)) != units_seq: return
	if m != null and resp.has("model") and String(resp["model"]) != m.doc.model_path.simplify_path(): return
	if not resp.get("ok", false): return
	units_dirty = false
	var rev := int(resp.get("rev", 0))
	if m != null and m.doc != null and rev > m.doc.saved_rev:
		units_pending_rev = maxi(units_pending_rev, rev)
		m.doc.pending_rev = maxi(m.doc.pending_rev, rev)
		m.doc.save_changed.emit()


func on_link_up() -> void:
	"""Worker link came back: if a units change hasn't been acknowledged (or saved before a crash), send it again.
	If the model isn't open yet, on_opened() sends it right after the open reply. A length the lost link carried
	will never be answered (Document.on_link_down ended its ask): stop waiting for it, so the tool follows the
	pointer again."""
	if m != null and m.doc != null and not m.doc.requests.waiting("length") \
			and not length_pending.is_empty() and not length_pending.get("waiting_for_facts", false):
		length_pending = {}
		if status != null: status.length_dropped()
	if not _is_opened(): return
	if not m.doc.outside.is_empty(): return
	if units_dirty or units_pending_rev > m.doc.saved_rev:
		_send_units()


func flush_units_if_dirty() -> void:
	if units_dirty and _is_opened(): _send_units()


func build(row: Container) -> void:
	"""The label and the box, at the end of the status bar's row."""
	ui_label = Label.new(); ui_label.theme_type_variation = "Quiet"
	ui_box = PanelContainer.new()
	ui_box.custom_minimum_size = Vector2(150, 0)
	var u = ui if ui != null else m.ui
	_style = u.box(u.c(Color(1, 1, 1), Color(0.11, 0.11, 0.12)), 5, u.c(Color(0.75, 0.75, 0.77), Color(0.33, 0.33, 0.35)), 1, Vector2(8, 2))
	_style_typing = _style.duplicate()
	_style_typing.border_color = u.accent; _style_typing.set_border_width_all(2)
	_style_selected = u.box(u.selection_color(), 2, Color(0, 0, 0, 0), 0, Vector2(3, 0))
	ui_box.add_theme_stylebox_override("panel", _style)
	ui_box.gui_input.connect(func(ev):
		if ev is InputEventMouseButton and ev.pressed and ev.button_index == MOUSE_BUTTON_LEFT:
			typing = true; update())
	ui_value = Label.new()
	ui_value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	ui_value.size_flags_horizontal = Control.SIZE_SHRINK_END
	ui_box.add_child(ui_value)
	row.add_child(ui_label); row.add_child(ui_box)


func _submit_typed(active, text: String) -> void:
	active.typed(text)
	if m.tool_ctx != null: m.tool_ctx.document._send_queued()  # seq identifies the committed measurement


func _doc_seq() -> int:
	return m.doc.seq if (m != null and m.doc != null) else 0


func _tool_in_gesture(t) -> bool:
	if t == null or not t.has_method("in_gesture"): return false
	if m.tool == "guide" and t.get("state") is Dictionary:
		return not t.state.is_empty()
	return t.in_gesture()


func is_selected() -> bool:
	"""True when the box shows the last action's value highlighted for replacement."""
	return last_value != "" and vcb == ""


func clear_last() -> void:
	"""Clear the kept last value and selection highlight (tool switch or Esc)."""
	last_value = ""
	_live_value = ""
	typing = false
	_last_seq = _doc_seq()


func update() -> void:
	if m == null: return
	var t = m.tools[m.tool]
	var seq_now := _doc_seq()
	var tool_val: String = t.vcb_value()
	var in_gesture := _tool_in_gesture(t)
	if vcb == "":
		if in_gesture:
			last_value = ""
			if tool_val != "":
				_live_value = tool_val
		elif seq_now != _last_seq:
			if _live_value != "":
				last_value = tool_val if (m.tool == "rect" and tool_val != "") else _live_value
				_live_value = ""
			else:
				last_value = ""
	_last_seq = seq_now
	if ui_label == null or ui_value == null or ui_box == null: return
	var val: String = vcb if vcb != "" else (last_value if last_value != "" else tool_val)
	ui_label.text = t.vcb_label()
	ui_value.text = val
	ui_box.add_theme_stylebox_override("panel", _style_typing if vcb != "" or typing else _style)   # typing: accent ring
	if is_selected() and _style_selected != null:
		ui_value.add_theme_stylebox_override("normal", _style_selected)
	else:
		ui_value.remove_theme_stylebox_override("normal")


func type_char(ch: String) -> void:
	last_value = ""
	_live_value = ""
	vcb += ch; typing = true; update()


func backspace() -> void:
	if vcb == "" and last_value != "":
		last_value = ""
	else:
		vcb = vcb.left(-1)
	update()


func stop_typing() -> void:
	"""A click in the view or a new selection gives Delete back to the model (I48)."""
	if typing: typing = false; update()


func _adopt_typed_units(raw_txt: String) -> bool:
	"""If this model has no explicit units yet, adopt the explicit unit from the first valid typed length (I67).
	If the user has never chosen a unit (no preference default or saved last-used unit) and typed a bare number,
	prompt for a unit without committing (I70). Otherwise a bare first typed length locks the current default units."""
	if units_explicit: return true
	var detected := Units.detect_typed_spec(raw_txt)
	if detected != "":
		set_units(detected, true)
		return true
	if not has_saved_default_units():
		if status != null:
			status.quiet(FIRST_UNIT_PROMPT)
		return false
	units_explicit = true
	units_dirty = true
	if _is_opened(): _send_units()
	return true


func apply() -> void:
	var tool: String = m.tool
	var active = m.tools[tool]
	var txt := vcb.strip_edges()
	if txt != "":
		var raw: bool = active.has_method("typed_raw") and active.typed_raw()
		# Polygon's side count: 8s at any time, or a plain whole number before a gesture, where the box says Sides (I73)
		var side_count: bool = tool == "polygon" and ((txt.to_lower().ends_with("s") and txt.left(-1).strip_edges().is_valid_int())
			or (not active.busy() and txt.is_valid_int()))
		var count: bool = tool in ["move", "guide"] and not Units.parse_array_count(txt).is_empty()
		# ÷2 (or /2) while pulling to another board's face: halfway there, kept linked (T345); Push/Pull reads it
		count = count or (tool == "push" and not Units.parse_share(txt).is_empty())
		var takes_length: bool = tool in ["rect", "circle", "line", "arc", "push", "move", "guide", "fillet", "hole"] or (tool == "polygon" and active.busy())
		var uses_facts: bool = not raw and not count and (side_count or takes_length)
		# A startup entry stays in the box until the worker provides the facts and the model's units.
		if uses_facts and (waiting_for_startup_units or not Units.has_facts()):
			length_pending = {"waiting_for_facts": true, "tool": tool, "model": m.doc.model_path,
				"state": active.state.duplicate(true), "text": vcb}
			return
		var seq_before := _doc_seq()
		var typed_display := ""
		vcb = ""
		if raw or side_count or count:
			length_pending = {}
			_submit_typed(active, txt)
			if _doc_seq() != seq_before and not _tool_in_gesture(active):
				if raw:
					typed_display = txt if txt.ends_with("°") else ("%s°" % txt)
				elif count:
					typed_display = txt
		elif tool == "polygon" and not active.busy():
			pass      # before a gesture only a whole side count means anything: a length here mustn't set the units
		elif takes_length:
			var suffix := ""
			if tool == "arc" and active.radius_input() and txt.to_lower().ends_with("r"):
				suffix = "r"
				txt = txt.left(-1).strip_edges()
			var wants_pair: bool = tool == "rect" and (not active.has_method("expects_pair") or active.expects_pair())
			var allow_pair: bool = wants_pair or (tool in ["rect", "hole"] and active.has_method("accepts_pair") and active.accepts_pair())
			# Chamfer's "6,10" is two distances and "6,30°" a distance and an angle (the angle stays degrees: `d` after it)
			var chamfering: bool = tool == "fillet" and active.has_method("accepts_pair") and active.accepts_pair() and txt.contains(",")
			if chamfering:
				var bits := txt.split(",")
				var tail := bits[1].strip_edges().to_lower() if bits.size() == 2 else ""
				var angle := RegEx.create_from_string("^([0-9]*\\.?[0-9]+)\\s*(°|deg|d)$").search(tail)
				if angle != null:
					suffix = ",%sd" % angle.get_string(1)
					txt = bits[0].strip_edges()
					chamfering = false
			var pair_input: bool = wants_pair or chamfering or (allow_pair and txt.contains(","))
			var texts := txt.split(",") if pair_input else PackedStringArray([txt])
			var du := default_unit()
			# Worked out here, at once, the way FreeCAD would (units.gd evaluate_length: 150, 3/4", 1' 6 1/2",
			# 5in + 23mm, 1'-6" = 6", I35; bare numbers in the model's units, I59): drafts never wait for FreeCAD.
			# What it declines goes to FreeCAD (T32).
			var here := Units.evaluate_pair(txt, du) if pair_input else Units.evaluate_length(txt, du)
			if here.ok:
				length_pending = {}
				if _adopt_typed_units(txt):
					var checking: bool = mismatch_log != null and mismatch_log.enabled(m.test_mode)
					var previous = m.doc.ops.back() if checking and not m.doc.ops.is_empty() else null
					_submit_typed(active, "%.12f,%.12f" % [here.a_mm, here.b_mm] if pair_input else ("%.12f" % here.mm) + suffix)
					if _doc_seq() != seq_before and not _tool_in_gesture(active):
						if pair_input:
							typed_display = "%s, %s" % [format_length(here.a_mm), format_length(here.b_mm)]
						elif suffix.begins_with(",") and suffix.ends_with("d"):
							typed_display = "%s, %s°" % [format_length(here.mm), suffix.substr(1, suffix.length() - 2)]
						else:
							typed_display = format_length(here.mm)
					if checking:
						var last = m.doc.ops.back() if not m.doc.ops.is_empty() else null
						# A staged length (e.g. a rotated rectangle's first edge) has no op yet.
						var action := {"id": null, "kind": tool}
						if last is Dictionary and not is_same(last, previous):
							action = {"id": last.id, "kind": last.type}
						var values := [here.a_mm, here.b_mm] if pair_input else [here.mm]
						mismatch_log.verify_length.call_deferred(m.client, m.doc.model_path, action, Array(texts), du, values, Units.dashed_fractions)
			elif texts.size() != (2 if pair_input else 1):
				if status != null:
					status.quiet("Enter two lengths separated by a comma")
			else:
				length_pending = {"tool": tool, "state": active.state.duplicate(true), "suffix": suffix, "raw_txt": txt}
				m.doc.requests.ask("length", {"texts": Array(texts), "default_unit": du, "dashed_fractions": Units.dashed_fractions})
				if status != null:
					status.evaluating_length()
		if typed_display != "":
			last_value = typed_display
			_live_value = ""
			_last_seq = _doc_seq()
	else:
		vcb = ""
		if active.has_method("enter_pressed"): active.enter_pressed()    # Return with nothing typed (Curve finishes)
	update()


func apply_waiting_for_facts() -> void:
	waiting_for_startup_units = false
	if not length_pending.get("waiting_for_facts", false): return
	var pending := length_pending
	length_pending = {}
	if m.tool == pending.tool and m.doc.model_path == pending.model and vcb == pending.text \
			and m.tools[m.tool].state == pending.state:
		apply()


func on_length(resp: Dictionary) -> void:
	if mismatch_log != null and mismatch_log.on_length(resp): return
	var counts: bool = m.doc.requests.answer("length", resp)
	if m.doc.requests.waiting("length"): return             # an older ask's reply: the latest is still out
	if length_pending.is_empty() or length_pending.get("waiting_for_facts", false): return   # cancelled meanwhile
	# Nothing more is coming for this length: stop waiting even when its answer is out of date, so the tool follows
	# the pointer again (the model changed, reloaded or switched while FreeCAD worked it out).
	var pending := length_pending
	length_pending = {}
	if not counts:
		if status != null: status.length_dropped()
		return
	var tool: String = m.tool
	if tool != pending.tool or m.tools[tool].state != pending.state: return
	if not resp.get("ok", false):
		if status != null:
			status.length_failed(str(resp.get("error", "Invalid input")))
		return
	if not _adopt_typed_units(String(pending.get("raw_txt", ""))):
		update()
		return
	var values := PackedStringArray()
	for value in resp.values: values.append("%.12f" % float(value))
	var seq_before := _doc_seq()
	var sfx: String = pending.get("suffix", "")
	_submit_typed(m.tools[tool], ",".join(values) + sfx)
	if _doc_seq() != seq_before and not _tool_in_gesture(m.tools[tool]):
		var formatted := PackedStringArray()
		for value in resp.values: formatted.append(format_length(float(value)))
		if sfx.begins_with(",") and sfx.ends_with("d"):
			last_value = "%s, %s°" % [formatted[0], sfx.substr(1, sfx.length() - 2)]
		else:
			last_value = ", ".join(formatted)
		_live_value = ""
		_last_seq = _doc_seq()
	update()
