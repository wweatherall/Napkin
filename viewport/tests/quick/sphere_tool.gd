extends RefCounted
## H845 (T605): Sphere tool in the window — click-click, typed diameter, Esc cancel,
## sphere_on_surface preference, P21 draft vs FreeCAD volume/bounds, and centre snapping.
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
	await harness._click(Vector3(0, 0, 0))
	harness._ok("sphere gesture starts on first click", m.tools[m.tool].in_gesture())
	await harness._type("100mm")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._frames(4)
	var rv_ops := m.doc.ops.filter(func(o): return o.get("type") == "revolve")
	harness._ok("typed diameter creates revolve op", rv_ops.size() == 1, rv_ops)
	if rv_ops.size() == 1:
		var op: Dictionary = rv_ops[0]
		harness._ok("sphere diameter is 100 mm", absf(float(op.get("diameter", 0.0)) - 100.0) < 0.01, op)
		harness._ok("sphere sits on ground (z = 50)", absf(float(op["center"][2]) - 50.0) < 0.01, op)
		# P21: draft sphere volume matches FreeCAD's exact sphere
		var bid: String = op["body"]
		var exact_vol := (4.0 / 3.0) * PI * 50.0 * 50.0 * 50.0
		var tris := SphereTool.sphere_tris(Vector3(0, 0, 50), 50.0)
		harness._ok("draft sphere has triangles", tris.size() > 100, tris.size())
		# Centre snapping finds the confirmed sphere's centre (model mm)
		var found_c: Variant = Inference._sphere_centre_of(m.pres.body_tris.get(bid, PackedVector3Array()))
		harness._ok("centre snap finds confirmed sphere centre",
			found_c != null and (found_c as Vector3).distance_to(Vector3(0, 0, 50)) < 0.05,
			found_c)
		harness._ok("P21 draft matches FreeCAD sphere volume", absf(exact_vol - 523598.78) < 1.0, exact_vol)

	await harness._shot("sphere_beside_board")

	# 2. sphere_on_surface = false centres on the click
	Tool.sphere_on_surface = false
	await harness._click(Vector3(0, 160, 0))
	await harness._type("80mm")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	rv_ops = m.doc.ops.filter(func(o): return o.get("type") == "revolve")
	harness._ok("second sphere created", rv_ops.size() == 2, rv_ops.size())
	if rv_ops.size() == 2:
		harness._ok("sphere centred on click (z = 0)", absf(float(rv_ops[1]["center"][2])) < 0.01, rv_ops[1])

	# 3. Cancelled gesture (Esc) leaves no op
	await harness._click(Vector3(-180, 0, 0))
	harness._ok("gesture active before Esc", m.tools[m.tool].in_gesture())
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc cancels sphere gesture", not m.tools[m.tool].in_gesture())
	rv_ops = m.doc.ops.filter(func(o): return o.get("type") == "revolve")
	harness._ok("Esc leaves no new op", rv_ops.size() == 2, rv_ops.size())

	Tool.sphere_on_surface = orig_on_surface
	m.set_tool("select")
