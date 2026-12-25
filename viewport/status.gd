extends RefCounted
## Owns the middle status label. The save indicator beside it reports disk state independently.
##
## The newest event ordinarily replaces the line. A sync answer picks one message, in order:
## rejection, an action's note, a held note, the current action or tool's note, startup preferences, a closing save
## already on the line, confirmation. Canceling a close or receiving a length error affects the line only while its own
## message is showing.

const Document := preload("res://document.gd")
const Palette := preload("res://palette.gd")

enum Tone { QUIET, WAITING, CONFIRMED, ERROR, INHERIT }
signal working_changed(on: bool)   # an export started or ended: the Export button's face follows (H521)
enum Activity { NONE, CLOSING_SAVE, LENGTH }

var label: Label
var bar: ProgressBar                # beside the line while an export runs; indeterminate when its length can't be known
var working := false                # an export is running: quiet and confirmed lines wait, errors still show
var _activity := Activity.NONE
var _shown_action_notes := {}       # an action's note appears once per open model (H394)
var _held := ""                     # a note shown now that the next sync answer shows again in place of its confirmation
var _note := ""                     # an action or tool's note: stays past this sync's confirmation until the next action


func create_label() -> Label:
	label = Label.new()
	label.theme_type_variation = "Quiet"
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.clip_text = true
	return label


func create_bar() -> ProgressBar:
	bar = ProgressBar.new()
	bar.custom_minimum_size = Vector2(110, 8)
	bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	bar.show_percentage = false
	bar.max_value = 1.0
	bar.step = 0.001
	bar.visible = false
	var fill := StyleBoxFlat.new()
	fill.bg_color = Palette.STATUS_WAITING
	bar.add_theme_stylebox_override("fill", fill)
	return bar


func export_working(text: String, fraction := -1.0) -> void:
	"""An export is running (H521): amber line and bar; fraction < 0 means its length can't be known (the bar slides
	back and forth, never a made-up percentage). The Export button's face stays amber until export_done / export_failed."""
	var was := working
	working = true
	_activity = Activity.NONE
	_note = ""
	label.text = text
	label.add_theme_color_override("font_color", Palette.STATUS_WAITING)
	bar.visible = true
	bar.indeterminate = fraction < 0.0
	if fraction >= 0.0: bar.value = clampf(fraction, 0.0, 1.0)
	if not was: working_changed.emit(true)


func drawing_parts(done: int, total: int) -> void:
	"""A drawing's first half (H793): FreeCAD draws each different part. The plans page and the save after the last one
	can't be counted, so the bar slides until the sheets start."""
	if done >= total: export_working("Making the drawing: saving its views…")
	else: export_working("Making the drawing: part %d of %d…" % [done + 1, total], 0.5 * done / total)


func drawing_sheets(done: int, total: int) -> void:
	"""Its second half: the PDF's sheets, as drawing.py writes them."""
	export_working("Making the drawing: sheet %d of %d…" % [mini(done + 1, total), total], 0.5 + 0.5 * done / total)


func export_done(text: String) -> void:
	_end_working()
	_show(text, Tone.CONFIRMED)


func export_failed(text: String) -> void:
	_end_working()
	_show(text, Tone.ERROR)


func _end_working() -> void:
	var was := working
	working = false
	if bar != null: bar.visible = false
	if was: working_changed.emit(false)


func quiet(text: String) -> void:
	_show(text, Tone.QUIET)


func note(text: String) -> void:
	"""Show an action or tool's note; FreeCAD's confirmation of this sync won't replace it until the next action."""
	var shown := Document.readable_ids(text)
	quiet(shown)
	if not working:
		_note = shown


func hold(text: String) -> void:
	"""Show `text` now and again when the action's sync answers, so FreeCAD's confirmation doesn't hide it (I143)."""
	_held = text
	quiet(text)


func waiting(text: String) -> void:
	_show(text, Tone.WAITING)


func confirmed(text: String) -> void:
	_show(text, Tone.CONFIRMED)


func error(text: String) -> void:
	_show(text, Tone.ERROR)


func worker_message(text: String) -> void:
	error(Document.readable_ids(text))


func sync_failed(reason: String) -> void:
	error("✗ worker error: %s" % reason)


func rejection(reason: String) -> void:
	error("✗ rejected " + Document.readable_ids(reason))
	if label != null:                                    # a fresh refusal flashes, so a repeat of the same text still looks new (H702)
		label.modulate = Color(1, 1, 1, 0.3)
		label.create_tween().tween_property(label, "modulate", Color.WHITE, 0.35)


func clear_action_notes() -> void:
	_shown_action_notes.clear()


func new_action_note(id: String, message: String) -> String:
	if message.is_empty() or _shown_action_notes.has(id): return ""
	_shown_action_notes[id] = true
	return message


func sync_answer(ms: int, rebuilt: bool, rejected: String, action_note: String, startup_note: String) -> bool:
	"""Returns whether the startup preferences note was shown."""
	var held := _held
	var kept_note := _note
	_held = ""
	_note = ""
	if rejected != "":
		rejection(rejected)
	elif action_note != "":
		quiet(Document.readable_ids(action_note))
	elif held != "":
		quiet(held)
	elif kept_note != "":
		quiet(kept_note)
	elif startup_note != "":
		quiet(Document.readable_ids(startup_note))
		return true
	elif _activity == Activity.CLOSING_SAVE:
		return false
	elif rebuilt:
		confirmed("✓ FreeCAD rebuilt the model (undo past its 20-step history, %d ms)" % ms)
	else:
		confirmed("✓ FreeCAD confirmed  (round trip %d ms)" % ms)
	return false


func closing_save(filename: String, after := "closing") -> void:
	_show(Document.readable_ids("saving %s before %s…" % [filename, after]), Tone.ERROR, Activity.CLOSING_SAVE)


func finish_closing_save() -> void:
	if _activity == Activity.CLOSING_SAVE:
		quiet("")


func evaluating_length() -> void:
	_show("Evaluating length…", Tone.QUIET, Activity.LENGTH)


func length_dropped() -> void:
	"""The typed length's answer won't be typed (the model moved on, or the link carrying it dropped)."""
	if _activity == Activity.LENGTH:
		quiet("")


func length_failed(reason: String) -> void:
	if _activity == Activity.LENGTH:
		error("Length: " + reason)


func drawing(text: String) -> void:
	# PDF export has historically used the colour of the sync it follows.
	_show(text, Tone.INHERIT)


func _show(text: String, tone: Tone, activity := Activity.NONE) -> void:
	if working and tone != Tone.ERROR and tone != Tone.INHERIT: return     # the export's line stays amber until it ends
	_activity = activity
	_note = ""
	label.text = text
	match tone:
		Tone.QUIET: label.remove_theme_color_override("font_color")
		Tone.WAITING: label.add_theme_color_override("font_color", Palette.STATUS_WAITING)
		Tone.CONFIRMED: label.add_theme_color_override("font_color", Palette.STATUS_CONFIRMED)
		Tone.ERROR: label.add_theme_color_override("font_color", Palette.STATUS_ERROR)
