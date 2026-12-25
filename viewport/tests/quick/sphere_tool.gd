extends RefCounted
## H845 (T605), H848: Sphere tool in the window — click-click, typed diameter (and 30r), a typed 0 refused,
## the hint after the first click, Esc cancel, sphere_on_surface preference, P21 draft vs FreeCAD's mesh, no seam
## line, centre snapping, a retyped size keeps it sitting, and Push/Pull on the ball refused at the click.
## Shot: sphere_beside_board.

const Main := preload("res://main.gd")
const SphereTool := preload("res://tools/sphere_tool.gd")
const Inference := preload("res://inference.gd")
const Tool := preload("res://tools/tool.gd")
const Geo := preload("res://tool_geometry.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var plank := harness._plank(1, Vector3(120, -40, 0), Vector3(160, 80, 18))
	await harness._fresh("sphere_tool", plank)
	await harness._view(Vector3(60, 0, 30), -30, -30, 0.7)
	var orig_on_surface := Tool.sphere_on_surface
	Tool.sphere_on_surface = true

	# Toolbar button exists right beside Circle
	harness._ok("sphere toolbar button exists", m.ui.tool_buttons.has("sphere"))
	m.set_tool("sphere")
	harness._ok("sphere tool activates", m.tool == "sphere")

	# 1. Click-click gesture with typed diameter (sitting on ground)
	var idle_hint := m.ui_hint.text
	await harness._click(Vector3(0, 0, 0))
	harness._ok("sphere gesture starts on first click", m.tools[m.tool].in_gesture())
	harness._ok("the hint says what to do next after the first click (H848)",
		m.ui_hint.text != idle_hint and m.ui_hint.text.contains("move out"), [idle_hint, m.ui_hint.text])
	await harness._type("0")
	await harness._key(KEY_ENTER)
	harness._ok("a typed 0 is refused, saying why, and the gesture goes on (H848)",
		m.tools[m.tool].in_gesture() and m.ui_sync.text.contains("more than 0")
		and m.doc.ops.filter(func(o): return o.get("type") == "revolve").is_empty(), m.ui_sync.text)
	await harness._type("100mm")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._frames(4)
	var rv_ops := m.doc.ops.filter(func(o): return o.get("type") == "revolve")
	harness._ok("typed diameter creates revolve op", rv_ops.size() == 1, rv_ops)
	if rv_ops.size() == 1:
		var op: Dictionary = rv_ops[0]
		harness._ok("sphere diameter is 100 mm", absf(float(op.get("diameter", 0.0)) - 100.0) < 0.01, op)
		harness._ok("sphere sits on ground (z = 50), saying on what (normal)",
			absf(float(op["center"][2]) - 50.0) < 0.01 and op.get("normal", []) == [0.0, 0.0, 1.0], op)
		var bid: String = op["body"]
		# P21: the draft is FreeCAD's ball: the same box, and a volume short of it only by its facets
		var draft := SphereTool.sphere_tris(Vector3(0, 0, 50), 50.0)
		var made: PackedVector3Array = m.pres.body_tris.get(bid, PackedVector3Array())
		var box_of := func(t: PackedVector3Array) -> AABB:
			var b := AABB(t[0], Vector3.ZERO)
			for q in t: b = b.expand(q)
			return b
		var vol_of := func(t: PackedVector3Array) -> float:
			var v := 0.0
			for i in range(0, t.size(), 3): v += t[i].dot(t[i + 1].cross(t[i + 2])) / 6.0
			return absf(v)
		harness._ok("P21: the draft ball's box is FreeCAD's",
			not made.is_empty() and box_of.call(draft).position.distance_to(box_of.call(made).position) < 0.2
			and box_of.call(draft).size.distance_to(box_of.call(made).size) < 0.4, [box_of.call(draft), made.size()])
		harness._ok("P21: the draft ball's volume is within 3% of FreeCAD's",
			not made.is_empty() and absf(vol_of.call(draft) / vol_of.call(made) - 1.0) < 0.03,
			[vol_of.call(draft), vol_of.call(made) if not made.is_empty() else 0.0])
		harness._ok("no seam line on the ball (H848)", m.pres.body_edges.get(bid, PackedVector3Array()).is_empty(),
			m.pres.body_edges.get(bid, PackedVector3Array()).size())
		# Centre snapping finds the confirmed sphere's centre (model mm)
		var found_c: Variant = Inference._sphere_centre_of(m.pres.body_tris.get(bid, PackedVector3Array()))
		harness._ok("centre snap finds confirmed sphere centre",
			found_c != null and (found_c as Vector3).distance_to(Vector3(0, 0, 50)) < 0.05,
			found_c)

	await harness._shot("sphere_beside_board")

	# A size typed right after keeps it sitting where it was put (H848)
	await harness._type("60")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	rv_ops = m.doc.ops.filter(func(o): return o.get("type") == "revolve")
	harness._ok("a retyped diameter keeps the ball on the ground (z = 30)", rv_ops.size() == 1
		and absf(float(rv_ops[0]["diameter"]) - 60.0) < 0.01 and absf(float(rv_ops[0]["center"][2]) - 30.0) < 0.01, rv_ops)

	# Push/Pull on the ball says at once that it's curved, and sends nothing (H848)
	if rv_ops.size() == 1:
		m.set_tool("push")
		var n_ops := m.doc.ops.size()
		await harness._click(Vector3(0, -21.2, 51.2))
		harness._ok("push/pull on a ball is refused at the click: it's curved",
			m.doc.ops.size() == n_ops and not m.tools.push.busy() and m.ui_sync.text.contains("curved"), m.ui_sync.text)
		m.set_tool("sphere")

	# 2. sphere_on_surface = false centres on the click
	Tool.sphere_on_surface = false
	await harness._click(Vector3(0, 160, 0))
	await harness._type("40r")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	rv_ops = m.doc.ops.filter(func(o): return o.get("type") == "revolve")
	harness._ok("second sphere created", rv_ops.size() == 2, rv_ops.size())
	if rv_ops.size() == 2:
		harness._ok("sphere centred on click (z = 0), 40r a radius", absf(float(rv_ops[1]["center"][2])) < 0.01
			and absf(float(rv_ops[1]["diameter"]) - 80.0) < 0.01 and not rv_ops[1].has("normal"), rv_ops[1])

	# 3. Cancelled gesture (Esc) leaves no op
	await harness._click(Vector3(-180, 0, 0))
	harness._ok("gesture active before Esc", m.tools[m.tool].in_gesture())
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc cancels sphere gesture", not m.tools[m.tool].in_gesture())
	rv_ops = m.doc.ops.filter(func(o): return o.get("type") == "revolve")
	harness._ok("Esc leaves no new op", rv_ops.size() == 2, rv_ops.size())

	Tool.sphere_on_surface = orig_on_surface
	m.set_tool("select")
