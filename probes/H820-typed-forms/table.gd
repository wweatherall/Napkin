extends SceneTree
## H820: every tool, in each state it can be in, against every typed form: what the measurements box does with the
## text, which characters the keys let into the box, what the box is labelled, and what the key overlay is told.
## Runs on main at a8403d70 (before.txt, through `route_before`) and on H820's branch (after.txt, through `route`).
## Run: cp probes/H820-typed-forms/table.gd viewport/h820_table.gd &&
##   Godot --headless --path viewport --script res://h820_table.gd > probes/H820-typed-forms/<name>.txt; rm viewport/h820_table.gd
const ToolContext := preload("res://tool_context.gd")
const Units := preload("res://units.gd")
const MeasureBox := preload("res://measure_box.gd")
const TEXTS := ["5", "-5", "5s", "8", "3x", "x3", "*3", "/3", "/2", "÷2", "5,10", "5, 10", "6,30°", "6,30d", "50r", "1,2,3",
	"[1,2,3]", "30deg", "30°", "1'6\"", "5 mm", "abc", "2.5"]
const CHARS := "0123456789.,-+*/()^÷ x[]°srdm'\"a"


class FakeDoc:
	var ops: Array = []
	func op_of(id: String) -> Dictionary:
		for o in ops:
			if o.get("id", "") == id: return o
		return {}


class FakeSel:
	var context := ""
	var selection: Array = []
	var body_assembly := {}


class FakeMeasure:
	var vcb := ""
	func update() -> void: pass
	func format_length(mm: float, _down := false) -> String: return "%g" % mm
	func default_length_mm() -> float: return 3.0


var doc := FakeDoc.new()
var measure := FakeMeasure.new()
var ctx: ToolContext


func _init() -> void:
	ctx = ToolContext.new({"doc": doc, "measure": measure, "sel": FakeSel.new()})
	for row in _states():
		var t = row.tool
		doc.ops = row.ops
		for line in _describe(row.id, row.name, t): print(line)
	quit()


func _make(script: String):
	var t = load("res://tools/%s_tool.gd" % script).new()
	t.setup_context(ctx)
	return t


func _last(t, _field: String, op: Dictionary, before := {}) -> void:
	"""The tool has just made `op`, the document's latest action. (`_field`: what before.txt's tools called it.)"""
	doc.ops = [op]
	if t.has_method("remember_last"): t.remember_last(op.id, before)
	else: t.set(_field, op.id)


func _states() -> Array:
	var out := []
	var add := func(id: String, name: String, t) -> void:      # the document as `_last` left it goes with the state
		out.append({"id": id, "name": name, "tool": t, "ops": doc.ops.duplicate(true)})
		doc.ops = []
	for id in ["circle", "polygon"]:
		add.call(id, "idle", _make(id))
		var t = _make(id); _last(t, "last_id", {"id": "r1", "type": id, "radius": 5.0}); add.call(id, "just made", t)
		t = _make(id); t.state = {"active": true, "radius": 4.0}; add.call(id, "radius", t)
		t = _make(id); t.tilt.stage = t.tilt.Stage.HINGE; add.call(id, "tilt: hinge", t)
		t = _make(id); t.tilt.stage = t.tilt.Stage.ANGLE; add.call(id, "tilt: angle", t)
		t = _make(id); t.tilt.stage = t.tilt.Stage.SET; add.call(id, "tilt: set", t)
	add.call("rect", "idle", _make("rect"))
	var r = _make("rect"); _last(r, "last_id", {"id": "r1", "type": "rect", "size": [5.0, 6.0], "corner": [5.0, 6.0]}); add.call("rect", "just made", r)
	r = _make("rect"); r.stage = r.Stage.WIDTH; r.state = {"du": 3.0, "dv": 4.0}; add.call("rect", "width", r)
	r = _make("rect"); r.rotated = true; r.stage = r.Stage.EDGE; r.state = {"du": 3.0, "dv": 4.0}; add.call("rect", "rotated: edge", r)
	r = _make("rect"); r.rotated = true; r.stage = r.Stage.WIDTH; r.state = {"du": 3.0, "dv": 4.0}; add.call("rect", "rotated: width", r)
	r = _make("rect"); r.rotated = true; add.call("rect", "rotated: idle", r)
	r = _make("rect"); r.tilt.stage = r.tilt.Stage.ANGLE; add.call("rect", "tilt: angle", r)
	r = _make("rect"); r.lock = {"axis": 2}; add.call("rect", "plane locked", r)
	add.call("line", "idle", _make("line"))
	var l = _make("line"); _last(l, "last_id", {"id": "l1", "type": "line"}); add.call("line", "just made", l)
	l = _make("line"); l.state = {"start": Vector3.ZERO, "end": Vector3.ONE}; add.call("line", "drawing", l)
	l = _make("line"); l.tilt.stage = l.tilt.Stage.ANGLE; add.call("line", "tilt: angle", l)
	l = _make("line"); l.curve = true; l.state = {"poles": [Vector3.ZERO]}; add.call("line", "curve", l)
	add.call("arc", "idle", _make("arc"))
	var a = _make("arc"); a.stage = a.Stage.SECOND_POINT; a.state = {"first": Vector3.ZERO, "second": Vector3.ONE}; add.call("arc", "chord", a)
	a = _make("arc"); a.stage = a.Stage.SHAPE; a.state = {"height": 2.0}; add.call("arc", "bulge", a)
	a = _make("arc"); a.centre = true; a.stage = a.Stage.SECOND_POINT; a.state = {"first": Vector3.ZERO, "second": Vector3.ONE}; add.call("arc", "centre: start", a)
	a = _make("arc"); a.centre = true; a.stage = a.Stage.SHAPE; a.state = {"sweep": 1.0}; add.call("arc", "centre: sweep", a)
	add.call("push", "idle", _make("push"))
	var p = _make("push"); p.state = {"active": true, "dist": 3.0}; add.call("push", "pulling", p)
	p = _make("push"); _last(p, "last_id", {"id": "p1", "type": "push_pull"}); add.call("push", "just pulled", p)
	p = _make("push"); p.connect_mode = true; add.call("push", "connect", p)
	p = _make("push"); p.connect_mode = true; p.state = {"connect": true, "sections": []}; add.call("push", "connect: picking", p)
	p = _make("push"); p.sweep_mode = true; p.state = {"sweep": true}; add.call("push", "sweep: picking", p)
	p = _make("push"); p.to_point_mode = true; p.state = {"to_point": true}; add.call("push", "to a point: apex", p)
	add.call("move", "idle", _make("move"))
	var mv = _make("move"); mv.state = {"active": true, "vec": Vector3(1, 0, 0)}; add.call("move", "moving", mv)
	mv = _make("move"); mv.how = "copy"; mv.state = {"active": true, "vec": Vector3(1, 0, 0)}; add.call("move", "copying", mv)
	mv = _make("move"); mv.how = "mirror"; mv.state = {"active": true, "vec": Vector3(1, 0, 0)}; add.call("move", "mirroring", mv)
	mv = _make("move"); _last(mv, "last_oid", {"id": "m1", "type": "move", "copy": false}); add.call("move", "just moved", mv)
	mv = _make("move"); _last(mv, "last_oid", {"id": "m1", "type": "move", "copy": true}); add.call("move", "just copied", mv)
	add.call("guide", "idle", _make("guide"))
	var g = _make("guide"); g.state = {"start": Vector3.ZERO, "point": Vector3.ONE, "direction": Vector3.ZERO}; add.call("guide", "drawing", g)
	g = _make("guide"); doc.ops = [{"id": "g1", "type": "guide"}]
	if g.has_method("remember_last"): g.remember_last("g1", {"ids": ["g1"]})
	else: g.last = {"ids": ["g1"]}
	add.call("guide", "just placed", g)
	add.call("fillet", "nothing listed", _make("fillet"))
	var f = _make("fillet"); f.rows = [{"label": "Edge"}]; add.call("fillet", "fillet: listed", f)
	f = _make("fillet"); f.rows = [{"label": "Edge"}]; f.chamfer = true; add.call("fillet", "chamfer: listed", f)
	f = _make("fillet"); f.rows = [{"label": "Edge"}]; f.profile = "cut"; add.call("fillet", "profile: listed", f)
	f = _make("fillet"); f.rows = [{"label": "Edge"}]; f.chamfer = true; f.stop_mode = true; add.call("fillet", "chamfer: stop distance", f)
	add.call("hole", "idle", _make("hole"))
	add.call("rotate", "centre", _make("rotate"))
	var q = _make("rotate"); q.stage = q.Stage.TURN; q.state = {"angle": 10.0}; add.call("rotate", "turning", q)
	q = _make("rotate"); q.copy = true; q.stage = q.Stage.TURN; q.state = {"angle": 10.0}; add.call("rotate", "copying", q)
	q = _make("rotate"); _last(q, "last_oid", {"id": "q1", "type": "rotate"}, {"copy": true})
	if not q.has_method("remember_last"): q.memo = {"q1": {"copy": true}}
	add.call("rotate", "just turned", q)
	add.call("select", "idle", _make("select"))
	add.call("paint", "idle", _make("paint"))
	return out


func _describe(id: String, name: String, t) -> Array:
	var lines := []
	var head := "%s / %s" % [id, name]
	var saved_ops := doc.ops.duplicate()
	measure.vcb = ""
	lines.append("%s | label %s | busy %s | gesture %s | holding %s" % [head, t.vcb_label(), t.busy(), t.in_gesture(), t.holding()])
	var kn: Dictionary = t.keys_now()
	var keys := kn.keys(); keys.sort()
	lines.append("%s | keys_now %s | copy %s | tape %s" % [head, ", ".join(keys.map(func(k): return "%s=%s" % [k, kn[k]])),
		str(t.copy) if id in ["move", "rotate"] else "-", str(t.can_tape()) if id == "push" else "-"])
	for so_far in ["", "5"]:
		measure.vcb = so_far
		var taken := ""
		for ch in CHARS:
			var ok: bool = t.accepts(ch) if t.busy() else t.accepts_idle(ch, so_far)
			if ok: taken += ch
		lines.append("%s | after \"%s\" takes %s" % [head, so_far, taken])
	measure.vcb = ""
	for txt in TEXTS:
		doc.ops = saved_ops.duplicate()
		lines.append("%s | %s -> %s" % [head, txt, route(id, t, txt)])
	doc.ops = saved_ops
	return lines


## After: the tool's `takes()`, read by measure_box.gd `read()`.
func route(tool: String, active, txt: String) -> String:
	if not active.has_method("takes"): return route_before(tool, active, txt)
	var box: Variant = MeasureBox      # untyped: main at a8403d70 has no read()
	var r: Dictionary = box.read(txt, active.takes())
	var facts := " (waits for facts)" if r.as in ["sides", "lengths"] else ""
	match r.as:
		"degrees": return "raw %s keep" % txt
		"sides": return "sides %s%s" % [txt, facts]
		"count": return "count %s keep" % txt
		"lengths":
			return "lengths %s%s%s%s" % [JSON.stringify(Array(r.texts)), " pair" if r.pair else "", " vector" if r.vector else "",
				(" suffix " + r.suffix) if r.suffix != "" else ""] + facts
	return "nothing"


## Before (main a8403d70, which made before.txt): measure_box.gd apply()'s reading of the text, copied as it stood,
## evaluation left out. It asks methods H820 took away, so it runs only on that commit.
func route_before(tool: String, active, txt: String) -> String:
	var raw: bool = active.has_method("typed_raw") and active.typed_raw()
	var sides_idle: bool = tool == "polygon" and not active.busy() and not active.retypable()
	var side_count: bool = tool == "polygon" and ((txt.to_lower().ends_with("s") and txt.left(-1).strip_edges().is_valid_int())
		or (sides_idle and txt.is_valid_int()))
	var count: bool = tool in ["move", "guide"] and not Units.parse_array_count(txt).is_empty()
	count = count or (tool == "push" and not Units.parse_share(txt).is_empty())
	var takes_length: bool = tool in ["rect", "circle", "line", "arc", "push", "move", "guide", "fillet", "hole"] or (tool == "polygon" and not sides_idle)
	var uses_facts: bool = not raw and not count and (side_count or takes_length)
	var facts := " (waits for facts)" if uses_facts else ""
	if raw or side_count or count:
		return ("raw" if raw else "sides" if side_count else "count") + " " + txt + (" keep" if raw or count else "") + facts
	elif sides_idle:
		return "nothing" + facts
	elif takes_length:
		var suffix := ""
		if tool == "arc" and active.radius_input() and txt.to_lower().ends_with("r"):
			suffix = "r"
			txt = txt.left(-1).strip_edges()
		var wants_pair: bool = tool == "rect" and (not active.has_method("expects_pair") or active.expects_pair())
		var allow_pair: bool = wants_pair or (tool in ["rect", "hole"] and active.has_method("accepts_pair") and active.accepts_pair())
		var chamfering: bool = tool == "fillet" and active.has_method("accepts_pair") and active.accepts_pair() and txt.contains(",")
		if chamfering:
			var bits := txt.split(",")
			var tail := bits[1].strip_edges().to_lower() if bits.size() == 2 else ""
			var angle := RegEx.create_from_string("^([0-9]*\\.?[0-9]+)\\s*(°|deg|d)$").search(tail)
			if angle != null:
				suffix = ",%sd" % angle.get_string(1)
				txt = bits[0].strip_edges()
				chamfering = false
		var vector_parts := MeasureBox._split_vector(txt) if tool == "move" else PackedStringArray()
		var vector_input := vector_parts.size() == 3
		var pair_input: bool = not vector_input and (wants_pair or chamfering or (allow_pair and txt.contains(",")))
		var texts := vector_parts if vector_input else (txt.split(",") if pair_input else PackedStringArray([txt]))
		return "lengths %s%s%s%s" % [JSON.stringify(Array(texts)), " pair" if pair_input else "", " vector" if vector_input else "",
			(" suffix " + suffix) if suffix != "" else ""] + facts
	return "nothing"
