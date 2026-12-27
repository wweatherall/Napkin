extends Node3D
## Pips (spike, branch claude/pips-3d, William 2026-12-27): a walker game on top of Napkin. Little walkers march along
## +X on the line y = 0; the player builds boards with Napkin's own tools to get them to the door. `--pips` starts it
## (main.gd); the web page passes it when its address has "pips" in it (page.html). Desktop Napkin without the flag
## is untouched.
##
## The walkers stand on whatever Napkin shows as a board: drafts and FreeCAD's confirmed meshes both carry physics
## shapes on layer 1 (presenter.add_collision), so a plank holds them the moment it is drawn. The scenery (stone
## ground, gaps, ledges, the hatch and the door) is the game's own, on its own physics layer, so no tool picks it.
## Levels: pips/levels.gd. Entry points: load_level, go, sim (tests).

const Geo := preload("res://tool_geometry.gd")
const Levels := preload("res://pips/levels.gd")

const TERRAIN_LAYER := 16
const LANE_Y := 0.0
const STEP := 60.0          # mm a Pip steps up (a 50 mm plank or tread is fine)
const BODY := 150.0         # mm tall
const PROBE := 12.0         # mm ahead a Pip looks for a wall
const SPEED := 260.0        # mm/s
const GRAV := 5200.0        # mm/s²
const FALLMAX := 1000.0     # mm a Pip can drop and walk on
const SPAWN_EVERY := 1.1    # s
const TIME_LIMIT := 40.0    # s after the last Pip drops in

var m                       # Main
var levels: Array = Levels.all()
var li := 0
var L: Dictionary
var walkers: Array = []
var running := false
var ended := false
var fast := false
var spawned := 0
var t_spawn := 0.0
var t_run := 0.0
var home := 0
var lost := 0
var done := {}
var ready_to_play := false

var scenery: Node3D
var walker_root: Node3D
var ui_layer: CanvasLayer
var ui_title: Label
var ui_hint: Label
var ui_status: Label
var ui_go: Button
var ui_fast: Button
var banner: PanelContainer
var banner_title: Label
var banner_text: Label
var banner_button: Button
var mat_stone: StandardMaterial3D
var mat_grass: StandardMaterial3D


func _init(main) -> void:
	m = main
	name = "Pips"


func _ready() -> void:
	scenery = Node3D.new(); scenery.name = "Scenery"; add_child(scenery)
	walker_root = Node3D.new(); walker_root.name = "Walkers"; add_child(walker_root)
	mat_stone = _mat(Color("8f9aa6"))
	mat_grass = _mat(Color("79b957"))
	_make_ui()
	m.camera_rig.fit_on_open = false          # each level sets its own view
	_web_hooks()
	if m.test_mode:
		_start()
	else:
		ui_title.text = "Pips: getting the workshop ready…"
		m.doc.model_opened.connect(func(_resp, _adopt): if not ready_to_play: _start.call_deferred(), CONNECT_ONE_SHOT)
		get_tree().create_timer(45.0).timeout.connect(func(): if not ready_to_play: _start())


func _start() -> void:
	ready_to_play = true
	load_level(li)


# ---------------- levels ----------------
func load_level(i: int) -> void:
	li = clampi(i, 0, levels.size() - 1)
	L = levels[li]
	_reset_run()
	banner.visible = false
	for c in scenery.get_children(): c.queue_free()
	for t in L.terrain: _block(t[0], t[1], t[2], t[3])
	_hatch(); _door()
	m.files.reset_model_state()
	m.measure.set_units("mm:1")             # bare typed numbers are millimetres, as every hint says
	m.doc.ops.append_array(L.wood.duplicate(true))
	m.doc.restore_counters()
	m.doc.sync()
	var w: float = _width()
	m.camera_rig.target = Geo.m2g(Vector3(w * 0.5, 0, 250))
	m.camera_rig.yaw = deg_to_rad(-14.0)
	m.camera_rig.pitch = deg_to_rad(-20.0)
	m.camera_rig.dist = w * 0.00125 + 0.6
	m.camera_rig.update_camera()
	m.set_tool(L.tools[0])
	_filter_toolbar()
	ui_title.text = "Level %d of %d: %s" % [li + 1, levels.size(), L.name]
	ui_hint.text = L.hint
	_status()


func _width() -> float:
	var w := 0.0
	for t in L.terrain: w = maxf(w, t[1])
	return w


func _filter_toolbar() -> void:
	for id in m.ui.tool_buttons:
		var b: Control = m.ui.tool_buttons[id]
		b.visible = id in L.tools or id == "select"


func _process(_dt: float) -> void:
	if ready_to_play and m.tool not in L.tools and m.tool != "select":     # keys pick tools too
		m.set_tool(L.tools[0])


# ---------------- scenery ----------------
func _mat(c: Color) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = c
	mat.roughness = 0.9
	return mat


func _box(lo: Vector3, hi: Vector3, mat: Material, solid := false) -> MeshInstance3D:
	"""A box between two model corners (mm)."""
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	var size_m := hi - lo
	bm.size = Vector3(size_m.x, size_m.z, size_m.y) * 0.001
	mi.mesh = bm
	mi.material_override = mat
	mi.position = Geo.m2g((lo + hi) * 0.5)
	scenery.add_child(mi)
	if solid:
		var body := StaticBody3D.new()
		body.collision_layer = TERRAIN_LAYER
		body.collision_mask = 0
		var cs := CollisionShape3D.new()
		var shape := BoxShape3D.new()
		shape.size = bm.size
		cs.shape = shape
		body.add_child(cs)
		mi.add_child(body)
	return mi


func _block(x0: float, x1: float, z0: float, z1: float) -> void:
	var d := Levels.DEPTH
	_box(Vector3(x0, -d, z0), Vector3(x1, d, z1 - 8), mat_stone, true)
	_box(Vector3(x0, -d, z1 - 8), Vector3(x1, d, z1), mat_grass, true)


func _hatch() -> void:
	var e: Array = L.ent
	_box(Vector3(e[0] - 90, -120, e[1] + 300), Vector3(e[0] + 90, 120, e[1] + 420), _mat(Color("3d5566")))
	_box(Vector3(e[0] - 90, -120, e[1] + 296), Vector3(e[0] + 90, 120, e[1] + 302), _mat(Color("ffd23f")))
	_box(Vector3(e[0] - 4, -4, e[1] + 420), Vector3(e[0] + 4, 4, e[1] + 900), _mat(Color("3d5566")))


func _door() -> void:
	var x: float = L.exit[0]
	var z: float = L.exit[1]
	_box(Vector3(x - 85, 180, z), Vector3(x + 85, 230, z + 290), _mat(Color("5a3b1c")))
	_box(Vector3(x - 65, 170, z), Vector3(x + 65, 180, z + 260), _mat(Color("2b1a0d")))
	_box(Vector3(x + 80, 200, z + 290), Vector3(x + 88, 208, z + 520), _mat(Color("3a2a1a")))
	_box(Vector3(x + 88, 202, z + 430), Vector3(x + 190, 206, z + 510), _mat(Color("ff6b4a")))
	var lab := Label3D.new()
	lab.text = "home"
	lab.font_size = 64
	lab.pixel_size = 0.0012
	lab.outline_size = 12
	lab.position = Geo.m2g(Vector3(x, 160, z + 340))
	scenery.add_child(lab)


# ---------------- walkers ----------------
func _walker_node() -> Node3D:
	var n := Node3D.new()
	var parts := [
		[CapsuleMesh.new(), Color("2f6fde"), Vector3(0, 0.075, 0)],
		[SphereMesh.new(), Color("f2c79a"), Vector3(0, 0.128, 0)],
		[SphereMesh.new(), Color("ffd23f"), Vector3(0, 0.136, 0)],
		[BoxMesh.new(), Color("ffd23f"), Vector3(0.012, 0.134, 0)],
	]
	var cap: CapsuleMesh = parts[0][0]; cap.radius = 0.028; cap.height = 0.1
	var head: SphereMesh = parts[1][0]; head.radius = 0.024; head.height = 0.048
	var hat: SphereMesh = parts[2][0]; hat.radius = 0.027; hat.height = 0.027; hat.is_hemisphere = true
	var brim: BoxMesh = parts[3][0]; brim.size = Vector3(0.05, 0.004, 0.05)
	for p in parts:
		var mi := MeshInstance3D.new()
		mi.mesh = p[0]
		mi.material_override = _mat(p[1])
		mi.position = p[2]
		n.add_child(mi)
	walker_root.add_child(n)
	return n


func _spawn() -> void:
	var w := {"x": float(L.ent[0]), "z": float(L.ent[1]) + 300.0, "dir": 1.0, "vz": 0.0, "st": "fall",
		"top": float(L.ent[1]) + 300.0, "t": 0.0, "ph": randf() * TAU, "node": _walker_node()}
	walkers.append(w)
	spawned += 1


func _ray(a: Vector3, b: Vector3) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(Geo.m2g(a), Geo.m2g(b), 1 | TERRAIN_LAYER)
	q.hit_back_faces = false
	var r := get_world_3d().direct_space_state.intersect_ray(q)
	if not r.is_empty(): r["p"] = Geo.g2m(r.position)
	return r


func _blocked(x: float, px: float, f: float) -> bool:
	for h in [f + STEP + 5.0, f + BODY * 0.5, f + BODY - 10.0]:
		if not _ray(Vector3(x, LANE_Y, h), Vector3(px, LANE_Y, h)).is_empty(): return true
	return false


func _ground(x: float, f: float) -> float:
	var r := _ray(Vector3(x, LANE_Y, f + STEP), Vector3(x, LANE_Y, f - 3000.0))
	return r.p.z if not r.is_empty() else -INF


func _physics_process(dt: float) -> void:
	if not ready_to_play: return
	for i in (3 if fast else 1): step(dt)


func step(dt: float) -> void:
	if running and spawned < L.count:
		t_spawn -= dt
		if t_spawn <= 0.0:
			_spawn()
			t_spawn = SPAWN_EVERY
	var w_max := _width()
	for w in walkers:
		w.t += dt
		if w.st == "walk":
			var px: float = w.x + w.dir * PROBE
			if px < 10.0 or px > w_max - 10.0 or _blocked(w.x, px, w.z):
				w.dir = -w.dir
				continue
			var nx: float = w.x + w.dir * SPEED * dt
			var g := _ground(nx, w.z)
			w.x = nx
			w.ph += dt * 11.0
			if g >= w.z - 4.0: w.z = g
			else:
				w.st = "fall"; w.vz = 0.0; w.top = w.z
			if absf(w.x - L.exit[0]) < 40.0 and absf(w.z - L.exit[1]) < 60.0:
				w.st = "home"; w.t = 0.0; home += 1
		elif w.st == "fall":
			w.vz -= GRAV * dt
			var nz: float = w.z + w.vz * dt
			var r := _ray(Vector3(w.x, LANE_Y, w.z + 1.0), Vector3(w.x, LANE_Y, nz))
			if not r.is_empty():
				w.z = r.p.z
				if w.top - w.z > FALLMAX:
					w.st = "ouch"; w.t = 0.0; lost += 1
				else: w.st = "walk"
			else: w.z = nz
			if w.z < -800.0:
				w.st = "gone"; lost += 1
	for w in walkers: _pose(w)
	for w in walkers.filter(func(w): return w.st == "gone" or (w.st in ["home", "ouch"] and w.t > 1.2)):
		w.node.queue_free()
		walkers.erase(w)
	if running and spawned == L.count: t_run += dt
	if running and not ended and spawned == L.count and (t_run > TIME_LIMIT or not walkers.any(func(w): return w.st in ["walk", "fall"])):
		ended = true
		running = false
		_finish_run()
	if running: _status()


func _pose(w: Dictionary) -> void:
	var n: Node3D = w.node
	var bob := absf(sin(w.ph)) * 6.0 if w.st == "walk" else 0.0
	n.position = Geo.m2g(Vector3(w.x, LANE_Y, w.z + bob))
	n.rotation.y = 0.0 if w.dir > 0 else PI
	n.rotation.z = -sin(w.ph) * 0.12 if w.st == "walk" else 0.0
	var fade := 1.0 - clampf(w.t / 1.2, 0.0, 1.0) if w.st in ["home", "ouch"] else 1.0
	n.scale = Vector3.ONE * maxf(0.05, fade) if w.st == "home" else (Vector3(1.3, 0.25, 1.3) if w.st == "ouch" else Vector3.ONE)


# ---------------- runs ----------------
func go() -> void:
	if running:
		_reset_run()
		return
	banner.visible = false
	_reset_run()
	running = true
	_status()


func _reset_run() -> void:
	for w in walkers: w.node.queue_free()
	walkers.clear()
	running = false; ended = false; spawned = 0; t_spawn = 0.0; t_run = 0.0; home = 0; lost = 0
	_status()


func _finish_run() -> void:
	var won := home >= int(L.need)
	banner.visible = true
	if won:
		done[li] = true
		banner_title.text = "You built it all!" if li == levels.size() - 1 else "Level done"
		banner_text.text = "%d of %d Pips got home." % [home, L.count]
		banner_button.text = "Next level" if li < levels.size() - 1 else "Play again"
	else:
		banner_title.text = "Not quite"
		banner_text.text = "%d got home%s, and %d need to. Your build is still there: change it and press Go again." % [
			home, " before time ran out" if t_run > TIME_LIMIT else "", L.need]
		banner_button.text = "Back to building"
	_status()


func _banner_pressed() -> void:
	banner.visible = false
	if ended and home >= int(L.need): load_level((li + 1) % levels.size())
	else: _reset_run()


func sim(seconds: float) -> void:
	"""Tests: run the walkers this long at once (physics queries stay valid between frames)."""
	for i in int(seconds * 60.0): step(1.0 / 60.0)


func won() -> bool:
	return ended and home >= int(L.need)


# ---------------- the page's test hooks ----------------
var _js_callbacks: Array = []     # held, or the page's functions stop working


func _web_hooks() -> void:
	"""In a page: window.pipsScreen(x, y, z) puts a model point's place on the canvas in window.pipsOut as JSON;
	window.pipsState() puts the level, home, lost and whether the run ended there. For trying the page from a script."""
	if not OS.has_feature("web"): return
	var win = JavaScriptBridge.get_interface("window")
	var screen := JavaScriptBridge.create_callback(func(args):
		var at: Vector2 = m.cam.unproject_position(Geo.m2g(Vector3(float(args[0]), float(args[1]), float(args[2]))))
		win.pipsOut = JSON.stringify([at.x, at.y]))
	var state := JavaScriptBridge.create_callback(func(_args):
		win.pipsOut = JSON.stringify({"level": li + 1, "home": home, "lost": lost, "ended": ended, "won": won(), "ops": m.doc.ops.size()}))
	var level := JavaScriptBridge.create_callback(func(args): load_level(int(args[0]) - 1))
	var start := JavaScriptBridge.create_callback(func(_args): go())
	_js_callbacks = [screen, state, level, start]
	win.pipsScreen = screen
	win.pipsState = state
	win.pipsLevel = level
	win.pipsGo = start


# ---------------- interface ----------------
func _status() -> void:
	if ui_status == null or L.is_empty(): return
	ui_status.text = "Home %d of %d   Need %d   Lost %d" % [home, L.count, L.need, lost]
	ui_go.text = "Stop" if running else "Go"


func _toggle_fast() -> void:
	fast = not fast
	ui_fast.text = "Fast ✓" if fast else "Fast"


func _button(text: String, on_press: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(44, 40)
	b.pressed.connect(on_press)
	b.focus_mode = Control.FOCUS_NONE           # keys stay with Napkin's tools
	return b


func _make_ui() -> void:
	ui_layer = CanvasLayer.new()
	ui_layer.layer = 5
	add_child(ui_layer)
	var panel := PanelContainer.new()
	panel.anchor_left = 0.0; panel.anchor_top = 1.0; panel.anchor_bottom = 1.0
	panel.offset_left = 12; panel.offset_bottom = -44; panel.offset_top = -200; panel.offset_right = 560
	panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color("1d2b36e6"); sb.set_corner_radius_all(12); sb.set_content_margin_all(12)
	panel.add_theme_stylebox_override("panel", sb)
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	ui_layer.add_child(panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 6)
	panel.add_child(box)
	ui_title = Label.new()
	ui_title.add_theme_font_size_override("font_size", 20)
	ui_title.add_theme_color_override("font_color", Color("ffd23f"))
	box.add_child(ui_title)
	ui_hint = Label.new()
	ui_hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	ui_hint.custom_minimum_size = Vector2(520, 0)
	ui_hint.add_theme_color_override("font_color", Color("eaf2f7"))
	box.add_child(ui_hint)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	box.add_child(row)
	row.add_child(_button("Back", func(): load_level(li - 1)))
	ui_go = _button("Go", go)
	ui_go.custom_minimum_size = Vector2(90, 40)
	row.add_child(ui_go)
	ui_fast = _button("Fast", _toggle_fast)
	row.add_child(ui_fast)
	row.add_child(_button("Reset level", func(): load_level(li)))
	row.add_child(_button("Next", func(): load_level(li + 1)))
	ui_status = Label.new()
	ui_status.add_theme_color_override("font_color", Color("eaf2f7"))
	row.add_child(ui_status)
	banner = PanelContainer.new()
	banner.set_anchors_preset(Control.PRESET_CENTER)
	banner.grow_horizontal = Control.GROW_DIRECTION_BOTH; banner.grow_vertical = Control.GROW_DIRECTION_BOTH
	var bs := StyleBoxFlat.new()
	bs.bg_color = Color("ffffff"); bs.set_corner_radius_all(16); bs.set_content_margin_all(20)
	banner.add_theme_stylebox_override("panel", bs)
	ui_layer.add_child(banner)
	var bb := VBoxContainer.new()
	bb.alignment = BoxContainer.ALIGNMENT_CENTER
	bb.add_theme_constant_override("separation", 10)
	banner.add_child(bb)
	banner_title = Label.new(); banner_title.add_theme_font_size_override("font_size", 28)
	banner_title.add_theme_color_override("font_color", Color("14232d")); banner_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	bb.add_child(banner_title)
	banner_text = Label.new(); banner_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	banner_text.custom_minimum_size = Vector2(340, 0); banner_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner_text.add_theme_color_override("font_color", Color("14232d"))
	bb.add_child(banner_text)
	banner_button = _button("Next level", _banner_pressed)
	bb.add_child(banner_button)
	banner.visible = false
