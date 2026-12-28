extends RefCounted
## Opening the drawing a step was made from (H864), `m.open_drawing`: a double-clicked face, the centre line, "Edit
## outline" on the right-click menu or on a step in Properties. FreeCAD says which drawing it is (`drawing_at`); this
## enters the board and hands it to tools/edit_drawing_tool.gd. A step with none (a hole, a rounding) shows its size in
## Properties, ready to type; a face another board's cut left says whose cut it is.
## Entry points: open, close, why_not, open_picked.

const TOOL := "edit_drawing"
var m                          # main.gd
var _wanted := {}              # {body, fields, tool, context}: asked for, not answered yet


func _init(main) -> void:
	m = main
	m.doc.idle.connect(func(): if not _wanted.is_empty(): _ask())
	m.files.model_resetting.connect(func(): _wanted = {})


func open(body: String, of := {}) -> void:
	"""of: a face {normal, point} (mm, Vector3 or lists) or a step {object}; {} opens the board's first step.
	With a face, `or_object` is the step to open if that face has no drawing."""
	if body == "": return
	var fields := {"body": body}
	for key in of:
		if key != "or_object": fields[key] = [of[key].x, of[key].y, of[key].z] if of[key] is Vector3 else of[key]
	_wanted = {"body": body, "fields": fields, "tool": m.tool, "context": m.sel.context}
	_wanted["or_object"] = of.get("or_object", "")
	if m.doc.busy(): m._say_status("The drawing opens once FreeCAD has caught up")
	else: _ask()


func _ask() -> void:
	m.doc.requests.ask("drawing_at", _wanted.fields, _on_reply.bind(_wanted))


func _on_reply(resp: Dictionary, counts: bool, asked: Dictionary) -> void:
	if asked != _wanted: return
	if m.tool != asked.tool or m.sel.context != asked.context:      # they went on to something else meanwhile
		_wanted = {}
		return
	if not counts:
		if not m.doc.busy(): _ask()         # else `idle` asks again
		return
	_wanted = {}
	if not resp.get("ok", false):
		m._say_status("Couldn't open the drawing: %s" % resp.get("error", ""))
		return
	if resp.get("drawing") is Dictionary: _enter(asked.body, resp.drawing)
	elif asked.or_object != "": open(asked.body, {"object": asked.or_object})
	elif resp.get("step") is Dictionary and resp.step.kind == "sized": _show_size(asked.body, resp.step)
	elif str(resp.get("reason", "")) != "": m._say_status(m.doc.readable_ids(resp.reason))


func _enter(body: String, drawing: Dictionary) -> void:
	while m.sel.entered_board() != body:
		var was: String = m.sel.context
		m.sel.enter_context_of(body)
		if m.sel.context == was: break
	m.sel.set_selection([])
	m.set_tool(TOOL)
	m.tools[TOOL].open(body, drawing)
	if m.Tool.face_the_drawing: m.camera_rig.face(m.tools[TOOL].middle(), m.tools[TOOL].normal())
	m.show_levels()
	m.ui_hint.text = m._hint_of(TOOL)
	m._show_siblings(body)


func _show_size(body: String, step: Dictionary) -> void:
	m.sel.set_selection([body])
	m.ui.properties_panel.type_size_of(step.object)
	m.properties.request()
	m._say_status("%s: type its size in Properties" % step.label)


func close() -> void:
	"""Out of the drawing, back to its board. Everything finished is in the model already."""
	if m.tool == TOOL: m.set_tool("select")


func why_not() -> String:
	if m.sel.faces.size() == 1 or m.sel.selection.size() == 1 and m.pres.body_tris.has(m.sel.selection[0]): return ""
	return "Pick one board, or one face of it"


func open_picked() -> void:
	if m.sel.faces.size() == 1: open(m.sel.faces[0].body, {"normal": m.sel.faces[0].normal, "point": m.sel.faces[0].point})
	elif why_not() == "": open(m.sel.selection[0])
	else: m._say_status(why_not())
