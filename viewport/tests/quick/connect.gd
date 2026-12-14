extends RefCounted
## Connect (Loft) Push/Pull variant (H373, T295): two sections, three sections with Tab Smooth/Ruled,
## loft from a board's top face, coplanar refusal, and light/dark shots (`--section connect --appearance=light|dark`).

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _last_loft() -> Dictionary:
	for i in range(m.doc.ops.size() - 1, -1, -1):
		if m.doc.ops[i].type == "loft": return m.doc.ops[i]
	return {}


func _seed(name: String, ops: Array) -> void:
	await harness._fresh(name, ops)
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())
	await harness.get_tree().physics_frame


func run() -> void:
	# 1. Two sections: rect on ground -> circle above; amber loft draft shows on 2nd click, Return commits
	var seed_two := [
		{"id": harness.id("r1"), "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [80, 60]},
		{"id": harness.id("r2"), "type": "circle", "plane": {"origin": [40, 30, 90], "normal": [0, 0, 1]}, "radius": 24},
	]
	await _seed("connect_two", seed_two)
	await harness._view(Vector3(40, 30, 45), -35, -35, 0.55)
	var menus = m.menus
	var tools = m.tools
	menus.pick_variant("push", "connect")
	var push = tools["push"]
	harness._ok("Connect variant sets connect_mode and toolbar hint mentions Tab smooth / ruled",
		push.connect_mode and push.variant() == "connect" and "Tab" in push.toolbar_hint(), push.toolbar_hint())

	await harness._click_at(Vector3(10, 10, 0))
	harness._ok("first click records first section", push.busy() and push.state.get("sections", []).size() == 1, push.state)
	await harness._click_at(Vector3(40, 30, 90))
	harness._ok("second click adds second section and shows amber loft draft at once",
		push.state.get("sections", []).size() == 2 and not push.connect_ruled, push.state.get("sections", []).size())
	await harness._shot("connect_draft")
	await harness._key(KEY_ENTER)
	await harness._wait_wave()
	var op := _last_loft()
	var bid: String = op.get("body", "")
	harness._ok("Return commits loft op with two sections and creates a solid body",
		op.get("type") == "loft" and op.get("sections", []).size() == 2 and bid != "" and not harness._bbox(bid).is_empty(),
		[op, harness._bbox(bid)])
	await harness._shot("connect_two")

	# 2. Three sections + Tab toggles Ruled + double-click finishes
	var seed_three := [
		{"id": harness.id("r10"), "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [60, 50]},
		{"id": harness.id("r11"), "type": "rect", "plane": {"origin": [50, 0, 60], "normal": [0, 0, 1]}, "size": [50, 45]},
		{"id": harness.id("r12"), "type": "rect", "plane": {"origin": [0, 0, 120], "normal": [0, 0, 1]}, "size": [60, 50]},
	]
	await _seed("connect_three", seed_three)
	await harness._view(Vector3(45, 25, 60), -35, -30, 0.7)
	menus.pick_variant("push", "connect")
	push = m.tools["push"]
	push.connect_ruled = false
	await harness._click_at(Vector3(30, 25, 0))
	await harness._click_at(Vector3(75, 22, 60))
	await harness._click_at(Vector3(30, 25, 120))
	harness._ok("third click adds third section", push.state.get("sections", []).size() == 3, push.state.get("sections", []).size())
	await harness._key(KEY_TAB)
	harness._ok("Tab toggles Connect to Ruled and updates tip", push.connect_ruled and "Ruled" in push.tip(), push.tip())
	await harness._double_click_at(Vector3(30, 25, 120))
	await harness._wait_wave()
	var op3 := _last_loft()
	var b3: String = op3.get("body", "")
	harness._ok("double-click finishes three-section ruled loft",
		op3.get("type") == "loft" and op3.get("sections", []).size() == 3 and op3.get("ruled", false) == true
		and b3 != "" and not harness._bbox(b3).is_empty(), [op3, harness._bbox(b3)])
	await harness._shot("connect_three_ruled")

	# 3. Loft from a board's top face to a floating circle -> joins into the board's Body
	var seed_face := harness._plank(1, Vector3.ZERO, Vector3(100, 80, 20)) + [
		{"id": harness.id("r15"), "type": "circle", "plane": {"origin": [50, 40, 80], "normal": [0, 0, 1]}, "radius": 20},
	]
	await _seed("connect_face", seed_face)
	await harness._view(Vector3(50, 40, 40), -35, -35, 0.65)
	menus.pick_variant("push", "connect")
	push = m.tools["push"]
	push.connect_ruled = false
	var b1 := harness.id("b1")
	await harness._click_at(Vector3(15, 15, 20))
	await harness._click_at(Vector3(50, 40, 80))
	await harness._key(KEY_ENTER)
	await harness._wait_wave()
	var opf := _last_loft()
	var bb := harness._bbox(b1)
	harness._ok("loft from a board's top face joins into the board's Body",
		opf.get("type") == "loft" and opf.get("sections", [])[0].has("face") and not opf.has("body")
		and bb.size() == 6 and float(bb[5]) > 79.0, [opf, bb])

	# 4. Coplanar refusal leaves nothing behind
	var seed_bad := [
		{"id": harness.id("r20"), "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [50, 50]},
		{"id": harness.id("r21"), "type": "rect", "plane": {"origin": [80, 0, 0], "normal": [0, 0, 1]}, "size": [50, 50]},
	]
	await _seed("connect_coplanar", seed_bad)
	await harness._view(Vector3(65, 25, 0), -25, -45, 0.7)
	menus.pick_variant("push", "connect")
	push = m.tools["push"]
	var before_ops := m.doc.ops.size()
	await harness._click_at(Vector3(25, 25, 0))
	await harness._click_at(Vector3(105, 25, 0))
	harness._ok("coplanar second section is refused and not added",
		push.state.get("sections", []).size() == 1 and m.doc.ops.size() == before_ops,
		[push.state.get("sections", []).size(), m.doc.ops.size()])
	menus.pick_variant("push", "join")

	# 5. Sweep along a path: rect swept along line + arc, plus off-plane refusal
	var seed_sweep := [
		{"id": harness.id("sw_r1"), "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
		{"id": harness.id("sw_l1"), "type": "line", "plane": {"origin": [10, 10, 0], "normal": [0, 1, 0]}, "end": [10, 10, 50]},
		{"id": harness.id("sw_a1"), "type": "arc", "plane": {"origin": [10, 10, 50], "normal": [0, 1, 0]},
		 "mid": [27.573593, 10, 92.426407], "end": [70, 10, 110]},
	]
	await _seed("sweep_line_arc", seed_sweep)
	await harness._view(Vector3(35, 10, 55), -35, -30, 0.55)
	menus.pick_variant("push", "sweep")
	push = m.tools["push"]
	harness._ok("Sweep variant sets sweep_mode", push.sweep_mode and push.variant() == "sweep", push.variant())
	await harness._click_at(Vector3(10, 10, 0))
	harness._ok("first click records profile for sweep", push.busy() and push.state.get("sweep", false), push.state)
	await harness._click_at(Vector3(10, 10, 25))
	await harness._click_at(Vector3(27.57, 10, 92.43))
	harness._ok("clicking line and arc builds 2-segment sweep path",
		push.state.get("path", []).size() == 2, push.state.get("path", []))
	await harness._shot("sweep_draft")
	await harness._key(KEY_ENTER)
	await harness._wait_wave()
	var sw_op := {}
	for i in range(m.doc.ops.size() - 1, -1, -1):
		if m.doc.ops[i].type == "sweep":
			sw_op = m.doc.ops[i]
			break
	var sw_bid: String = sw_op.get("body", "")
	harness._ok("Return commits sweep op with profile and path",
		sw_op.get("type") == "sweep" and sw_op.get("path", []).size() == 2 and sw_bid != "" and not harness._bbox(sw_bid).is_empty(),
		[sw_op, harness._bbox(sw_bid)])
	await harness._shot("sweep_done")
	menus.pick_variant("push", "join")

	# 6. To a point (H375, T294): locked vertex snap, typed height on normal, free apex, dimple cut, and refusals
	var seed_pt := harness._plank(1, Vector3(120, 0, 0), Vector3(40, 40, 60)) + [
		{"id": harness.id("pt_r1"), "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [60, 60]},
	]
	await _seed("to_point_locked", seed_pt)
	await harness._view(Vector3(60, 20, 30), -35, -30, 0.55)
	menus.pick_variant("push", "to_point")
	push = m.tools["push"]
	harness._ok("To a point variant sets to_point_mode", push.to_point_mode and push.variant() == "to_point", push.variant())

	# 6a. Locked snap to a vertex on b1 (120, 0, 60)
	await harness._click_at(Vector3(30, 30, 0))
	harness._ok("first click records drawing for To a point", push.busy() and push.state.get("to_point", false), push.state)
	await harness._drag_to(Vector3(120, 0, 60), 4)
	harness._ok("To a point snaps apex to vertex and shows draft",
		push.state.get("apex", Vector3.ZERO).distance_to(Vector3(120, 0, 60)) < 1.0, push.state.get("apex"))
	await harness._shot("to_point_draft")
	await harness._click_at(Vector3(120, 0, 60))
	await harness._wait_wave()
	var pt_op := _last_loft()
	var pt_bid: String = pt_op.get("body", "")
	harness._ok("locked vertex click commits loft with apex",
		pt_op.get("type") == "loft" and pt_op.has("apex") and pt_bid != "" and not harness._bbox(pt_bid).is_empty(),
		[pt_op, harness._bbox(pt_bid)])

	# 6b. Typed height on normal line
	await _seed("to_point_typed", [{"id": harness.id("pt_r2"), "type": "circle", "plane": {"origin": [40, 40, 0], "normal": [0, 0, 1]}, "radius": 25}])
	await harness._view(Vector3(40, 40, 25), -35, -30, 0.55)
	menus.pick_variant("push", "to_point")
	await harness._click_at(Vector3(40, 40, 0))
	await harness._type("70")
	await harness._key(KEY_ENTER)
	await harness._wait_wave()
	var pt_op2 := _last_loft()
	var pt_b2: String = pt_op2.get("body", "")
	harness._ok("typing height sets apex along normal through centre",
		pt_op2.get("type") == "loft" and pt_op2.get("apex", [0, 0, 0])[2] > 69.0 and not harness._bbox(pt_b2).is_empty(),
		[pt_op2, harness._bbox(pt_b2)])
	await harness._shot("to_point_done")

	# 6c. Free apex with arrow axis lock + dimple cut into board + refusals
	var seed_cut := harness._plank(1, Vector3.ZERO, Vector3(100, 100, 20)) + [
		{"id": "pt_cr", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [30, 30, 20]}}, "size": [40, 40]},
	]
	await _seed("to_point_cut", seed_cut)
	await harness._view(Vector3(50, 50, 10), -35, -35, 0.65)
	menus.pick_variant("push", "to_point")
	push = m.tools["push"]
	await harness._click_at(Vector3(50, 50, 20))
	# Refusal: apex on the drawing's plane (height 0)
	var before_cut := m.doc.ops.size()
	await harness._type("0")
	await harness._key(KEY_ENTER)
	harness._ok("To a point refuses apex on the drawing's plane", m.doc.ops.size() == before_cut and push.busy(), m.doc.ops.size())
	# Refusal: cut through the board (-30 on a 20mm board)
	await harness._type("-30")
	await harness._key(KEY_ENTER)
	harness._ok("To a point refuses cut going through the board", m.doc.ops.size() == before_cut and push.busy(), m.doc.ops.size())
	# Down arrow locks perpendicular to the face in To a point; Right arrow locks red axis.
	await harness._key(KEY_DOWN)
	harness._ok("Down arrow locks perpendicular in To a point",
		push.state.get("lock_mode", "") == "perp", push.state)
	await harness._key(KEY_DOWN)
	harness._ok("Down arrow again frees To a point perpendicular lock",
		push.state.get("lock_mode", "") == "free", push.state)
	# Arrow key locks axis, then typed -12 makes dimple cut
	await harness._key(KEY_RIGHT)
	harness._ok("Right arrow locks red axis in To a point", push.state.get("lock", -1) == 0 and push.state.get("lock_mode", "") == "axis", push.state)
	await harness._type("-12")
	await harness._key(KEY_ENTER)
	await harness._wait_wave()
	var pt_cut_op := _last_loft()
	harness._ok("negative height into board commits cut:true loft",
		pt_cut_op.get("type") == "loft" and pt_cut_op.get("cut", false) == true and not pt_cut_op.has("body"),
		pt_cut_op)
	menus.pick_variant("push", "join")
