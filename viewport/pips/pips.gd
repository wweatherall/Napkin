extends Node3D
## Pips (spike, branch claude/project-thread-8wb81e, William 2026-12-27): a kitten game on top of Napkin. Kittens drop
## into a 3D yard as soon as a level opens and look for a way home; the player builds with Napkin's own tools to give
## them one. `--pips` starts it (main.gd); the web page passes it when its address has "pips" or "tutorial" in it.
## Desktop Napkin without the flag is untouched.
##
## The yard is a grid of TILE squares (pips/levels.gd). Twice a second the game feels each tile's top by casting rays
## down at it: Napkin's boards (the instant draft as much as FreeCAD's mesh: both carry physics shapes on layer 1) and
## the ground. Each kitten plans its way home on those heights (Dijkstra, after kitten-paths: a step 1, a scramble 2.5,
## a hop down 2, a fall 60; too tall can't be done) and plans again when the heights change, so it reacts to a plank the
## moment it's drawn. With no way home it sits and waits; after PATIENCE it gives up and jumps (a sad meow).
## The ground is also a Napkin board per block, so tools snap to the grass; those boards are drawn see-through and any
## action that would change them is taken back. The stone and grass you see are the game's own.
## Entry points: load_level, go, sim, won (tests and the page's hooks).

const Geo := preload("res://tool_geometry.gd")
const Levels := preload("res://pips/levels.gd")
const SelectionView := preload("res://selection_view.gd")

const TILE := Levels.TILE
const GROUND_LAYER := 16
const STEP := 60.0          # mm a kitten walks up
const SCRAMBLE := 130.0     # mm a kitten scrambles up; higher can't be done
const HOP := 400.0          # mm a kitten hops down; further is a fall
const FALLMAX := 1000.0     # mm a kitten survives
const SPEED := 260.0        # mm/s
const GRAV := 5200.0        # mm/s²
const SPAWN_EVERY := 1.4    # s
const FIRST_DROP := 1.0     # s after a level opens
const PATIENCE := 12.0      # s a kitten waits for a way home before it jumps
const TIME_LIMIT := 50.0    # s after the last kitten drops in
const SENSE_EVERY := 0.5    # s between feeling the yard's heights
const KS := 0.2             # metres per kitten-model unit (about 160 mm tall)
const HIP := 0.24
const VOID := -100000.0

const COATS := [
	{"fur": "f4a259", "stripe": "d77a2c", "belly": "fff4e2", "voice": 1.0},
	{"fur": "aab2bf", "stripe": "808998", "belly": "f7f7f7", "voice": 1.2},
	{"fur": "f5e6cc", "belly": "fffaf2", "ear": "a8754d", "tip": "a8754d", "voice": 0.88},
	{"fur": "3a3335", "belly": "f4f4f4", "voice": 1.08},
	{"fur": "fbfbfb", "belly": "ffffff", "ear": "9aa3ad", "tip": "9aa3ad", "voice": 1.28},
]
# after the kitten spike's meows: duration, pitch contour, two formant contours, level, vibrato, trill
const MEOWS := {
	"cute": {"d": 0.42, "f": [600, 950, 640], "F1": [350, 900, 450], "F2": [2300, 1500, 900], "v": 0.5},
	"happy": {"d": 0.3, "f": [720, 1120, 900], "F1": [400, 950, 700], "F2": [2400, 1700, 1300], "v": 0.5},
	"effort": {"d": 0.17, "f": [860, 1020, 760], "F1": [420, 700, 480], "F2": [2300, 1900, 1500], "v": 0.42},
	"confused": {"d": 0.62, "f": [470, 460, 860], "F1": [350, 600, 520], "F2": [1500, 1100, 2100], "v": 0.5, "trill": true},
	"sad": {"d": 1.7, "f": [640, 780, 290], "F1": [350, 820, 330], "F2": [2100, 1200, 650], "v": 0.6, "vib": true},
}

var m                       # Main
var levels: Array = Levels.all()
var li := 0
var L: Dictionary
var ground_ids: Array = []
var heights := {}           # Vector2i tile -> mm (VOID for a hole)
var heights_rev := 0
var kittens: Array = []
var running := false
var ended := false
var hold := false           # tests: the kittens wait while a test builds
var fast := false
var spawned := 0
var t_spawn := 0.0
var t_run := 0.0
var t_sense := 0.0
var home := 0
var lost := 0
var ready_to_play := false
var level_floor := 0        # ops the level starts with: undo stops there
var _load_seq := 0
var _opening := ""          # the model file a level is waiting to open
var _open_wait := 0.0

var scenery: Node3D
var kitten_root: Node3D
var ui_title: Label
var ui_hint: Label
var ui_status: Label
var ui_go: Button
var ui_fast: Button
var banner: PanelContainer
var banner_title: Label
var banner_text: Label
var banner_button: Button
var sounds := {}
var players: Array = []
var rng := RandomNumberGenerator.new()


func _init(main) -> void:
	m = main
	name = "Pips"


func _ready() -> void:
	scenery = Node3D.new(); scenery.name = "Scenery"; add_child(scenery)
	kitten_root = Node3D.new(); kitten_root.name = "Kittens"; add_child(kitten_root)
	_make_ui()
	m.camera_rig.fit_on_open = false          # each level sets its own view
	m.doc.op_added.connect(_on_op_added)
	m.doc.undo_floor_reached.connect(func(): m.status.quiet.call_deferred("That's how the level starts: Reset level starts it again."))
	_web_hooks()
	for i in 6:
		var p := AudioStreamPlayer.new()
		p.volume_db = -6.0
		add_child(p)
		players.append(p)
	for kind in MEOWS: sounds[kind] = _render_meow(MEOWS[kind])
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
	li = posmod(i, levels.size())
	L = levels[li]
	_reset_run()
	banner.visible = false
	for c in scenery.get_children(): c.queue_free()
	for g in L.ground: _block(g)
	_hatch(); _door()
	# each start is a fresh model file: FreeCAD writes every board anew, and nothing of the last level lingers
	_load_seq += 1
	_opening = m.doc.model_path.get_base_dir().path_join("pips-%d.FCStd" % _load_seq)
	_open_wait = 0.0
	running = false
	m.files.switch_model(_opening, true)
	var w: float = L.cols * TILE
	var d: float = L.rows * TILE
	m.camera_rig.target = Geo.m2g(Vector3(w * 0.5, d * 0.5, 0))
	m.camera_rig.yaw = deg_to_rad(-18.0)
	m.camera_rig.pitch = deg_to_rad(-40.0)
	m.camera_rig.dist = maxf(w, d) * 0.0011 + 0.7
	m.camera_rig.update_camera()
	ui_title.text = "Level %d of %d: %s" % [li + 1, levels.size(), L.name]
	ui_hint.text = L.hint
	heights.clear()
	t_sense = 0.0
	_status()


func _fill_level() -> void:
	"""The fresh model is open: put the level's boards in it and send the kittens at once (William, 2026-12-27)."""
	_opening = ""
	var made := Levels.model_ops(L)
	ground_ids = made.ground_ids
	m.measure.set_units("mm:1")             # bare typed numbers are millimetres, as every hint says
	m.doc.ops.append_array(made.ops)
	m.doc.restore_counters()
	m.doc.undo_floor = m.doc.ops.size()     # the level's own boards can't be undone away
	m.pres.board_view.rebuild_history_drawings()     # a drawn rectangle shows (and Push/Pull finds it) at once
	level_floor = m.doc.ops.size()
	m.doc.sync()
	m.set_tool("push" if L.wood.size() == 1 else "rect")
	running = true
	t_spawn = FIRST_DROP
	_status()


func _on_op_added(op: Dictionary) -> void:
	"""The ground isn't wood: an action that would change one of its boards is taken back."""
	if not ready_to_play or op.get("type", "") in ["rect", "circle", "polygon", "line", "arc", "curve", "new_board", "guide", "delete_guides"]:
		return
	if _mentions(op, ground_ids):
		(func():
			m.undo()
			m.status.quiet("That's the ground: build with wood instead.")).call_deferred()


func _mentions(v, ids: Array) -> bool:
	if v is String: return v in ids
	if v is Dictionary:
		for k in v: if _mentions(v[k], ids): return true
	if v is Array:
		for x in v: if _mentions(x, ids): return true
	return false


func _process(dt: float) -> void:
	if _opening != "":
		_open_wait += dt
		if (m.doc.opened and m.doc.model_path == _opening and not m.prompts.leaving()) or _open_wait > 30.0: _fill_level()
	# the ground's own boards are only there to snap to: drawn see-through, the stone and grass show instead
	for root in [m.bodies_root, m.drafts_root]:
		if root == null: continue
		for n in root.get_children():
			if n is MeshInstance3D and SelectionView.board_of(n) in ground_ids:
				n.layers = 0                     # no camera draws it; picking and snapping still find it
				var edges = n.get_meta("edges", null)
				if edges is VisualInstance3D: edges.layers = 0
				for c in n.get_children():
					if c is VisualInstance3D: c.layers = 0


# ---------------- scenery ----------------
func _mat(c: Color) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = c
	mat.roughness = 0.9
	return mat


func _box(lo: Vector3, hi: Vector3, mat: Material, solid := false, parent: Node3D = null) -> MeshInstance3D:
	"""A box between two model corners (mm)."""
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	var size_m := hi - lo
	bm.size = Vector3(size_m.x, size_m.z, size_m.y) * 0.001
	mi.mesh = bm
	mi.material_override = mat
	mi.position = Geo.m2g((lo + hi) * 0.5)
	(parent if parent != null else scenery).add_child(mi)
	if solid:
		var body := StaticBody3D.new()
		body.collision_layer = GROUND_LAYER
		body.collision_mask = 0
		var cs := CollisionShape3D.new()
		var shape := BoxShape3D.new()
		shape.size = bm.size
		cs.shape = shape
		body.add_child(cs)
		mi.add_child(body)
	return mi


func _block(g: Array) -> void:
	var lo := Vector3(g[0] * TILE, g[1] * TILE, -600)
	var hi := Vector3(g[2] * TILE, g[3] * TILE, g[4])
	_box(lo, Vector3(hi.x, hi.y, hi.z - 9), _mat(Color("8f9aa6")), true)
	_box(Vector3(lo.x, lo.y, hi.z - 9), Vector3(hi.x, hi.y, hi.z - 1), _mat(Color("79b957")), true)


func centre(t: Vector2i) -> Vector3:
	return Vector3((t.x + 0.5) * TILE, (t.y + 0.5) * TILE, 0)


func _ground_at(t: Vector2i) -> float:
	for g in L.ground:
		if t.x >= g[0] and t.x < g[2] and t.y >= g[1] and t.y < g[3]: return float(g[4])
	return VOID


func _hatch() -> void:
	var c := centre(Vector2i(L.ent[0], L.ent[1]))
	var z := _ground_at(Vector2i(L.ent[0], L.ent[1]))
	_box(Vector3(c.x - 90, c.y - 90, z + 380), Vector3(c.x + 90, c.y + 90, z + 480), _mat(Color("3d5566")))
	_box(Vector3(c.x - 90, c.y - 90, z + 376), Vector3(c.x + 90, c.y + 90, z + 382), _mat(Color("ffd23f")))
	_box(Vector3(c.x - 4, c.y - 4, z + 480), Vector3(c.x + 4, c.y + 4, z + 1000), _mat(Color("3d5566")))


func _door() -> void:
	var c := centre(Vector2i(L.exit[0], L.exit[1]))
	var z := _ground_at(Vector2i(L.exit[0], L.exit[1]))
	_box(Vector3(c.x + 60, c.y - 85, z), Vector3(c.x + 100, c.y + 85, z + 290), _mat(Color("5a3b1c")))
	_box(Vector3(c.x + 52, c.y - 65, z), Vector3(c.x + 60, c.y + 65, z + 260), _mat(Color("2b1a0d")))
	_box(Vector3(c.x + 76, c.y + 80, z + 290), Vector3(c.x + 84, c.y + 88, z + 520), _mat(Color("3a2a1a")))
	_box(Vector3(c.x + 78, c.y + 88, z + 430), Vector3(c.x + 82, c.y + 190, z + 510), _mat(Color("ff6b4a")))
	var lab := Label3D.new()
	lab.text = "home"
	lab.font_size = 64
	lab.pixel_size = 0.0012
	lab.outline_size = 12
	lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lab.position = Geo.m2g(Vector3(c.x + 80, c.y, z + 340))
	scenery.add_child(lab)


# ---------------- feeling the yard ----------------
func _ray(a: Vector3, b: Vector3) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(Geo.m2g(a), Geo.m2g(b), 1 | GROUND_LAYER)
	var r := get_world_3d().direct_space_state.intersect_ray(q)
	if not r.is_empty(): r["p"] = Geo.g2m(r.position)
	return r


func surface(x: float, y: float, below := 4000.0) -> float:
	"""The highest top at (x, y) under `below` mm, or VOID."""
	var r := _ray(Vector3(x, y, below), Vector3(x, y, -900))
	return r.p.z if not r.is_empty() else VOID


func sense() -> void:
	"""Each tile's height: the highest top under its centre and four points around it, so a narrow board counts."""
	var changed := false
	for c in L.cols:
		for r in L.rows:
			var t := Vector2i(c, r)
			var o := centre(t)
			var h := VOID
			for d in [Vector2.ZERO, Vector2(55, 55), Vector2(-55, 55), Vector2(55, -55), Vector2(-55, -55)]:
				h = maxf(h, surface(o.x + d.x, o.y + d.y))
			if h > VOID and h < -500.0: h = VOID          # the bottom of a hole
			if absf(heights.get(t, 1e9) - h) > 2.0:
				heights[t] = h
				changed = true
	if changed: heights_rev += 1


func _move_cost(a: Vector2i, b: Vector2i, desperate: bool) -> float:
	"""What going from tile a to tile b costs a kitten (INF: it can't), after kitten-paths."""
	if not heights.has(b): return INF
	var hb: float = heights[b]
	var ha: float = heights.get(a, 0.0)
	if ha <= VOID: ha = hb                   # a kitten that gave up goes on through a hole as if it were flat
	if hb <= VOID: return 1000.0 if desperate else INF
	var dh := hb - ha
	if dh > SCRAMBLE: return INF
	if dh > STEP: return 2.5
	if dh >= -60.0: return 1.0
	if dh >= -HOP: return 2.0
	if -dh > FALLMAX: return 1000.0 if desperate else INF
	return 60.0


func plan(from: Vector2i, desperate := false) -> Array:
	"""The cheapest tiles from `from` to the door (not counting `from`), or [] when there's no way."""
	var goal := Vector2i(L.exit[0], L.exit[1])
	var dist := {from: 0.0}
	var prev := {}
	var open: Array = [from]
	var done := {}
	while not open.is_empty():
		var best := 0
		for i in open.size():
			if dist[open[i]] < dist[open[best]]: best = i
		var t: Vector2i = open[best]
		open.remove_at(best)
		if done.has(t): continue
		done[t] = true
		if t == goal: break
		if heights.get(t, VOID) <= VOID and t != from and not desperate: continue      # a hole ends the way
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var n: Vector2i = t + d
			if n.x < 0 or n.y < 0 or n.x >= L.cols or n.y >= L.rows or done.has(n): continue
			var c := _move_cost(t, n, desperate)
			if c == INF: continue
			var nd: float = dist[t] + c
			if nd < dist.get(n, INF):
				dist[n] = nd
				prev[n] = t
				open.append(n)
	if not prev.has(goal): return []
	var path: Array = []
	var t2 := goal
	while t2 != from:
		path.push_front(t2)
		t2 = prev[t2]
	return path


# ---------------- kittens ----------------
func _spawn() -> void:
	var coat: Dictionary = COATS[spawned % COATS.size()]
	var ent := Vector2i(L.ent[0], L.ent[1])
	var c := centre(ent)
	var k := {"tile": ent, "x": c.x, "y": c.y, "z": _ground_at(ent) + 380.0, "vz": 0.0, "st": "drop", "t": 0.0,
		"top": _ground_at(ent) + 380.0, "yaw": 0.0, "ph": rng.randf() * TAU, "from": c, "to": c, "kind": "", "dur": 0.0,
		"waited": 0.0, "rev": -1, "path": [], "meow_t": 3.0 + rng.randf() * 5.0, "voice": coat.voice, "z0": 0.0, "z1": 0.0,
		"rig": _kitten(coat)}
	kittens.append(k)
	spawned += 1


func _say(k: Dictionary, kind: String) -> void:
	for p in players:
		if not p.playing:
			p.stream = sounds[kind]
			p.pitch_scale = k.voice * (1.0 if kind == "sad" else rng.randf_range(0.95, 1.06))
			p.play()
			return


func step(dt: float) -> void:
	if not ready_to_play or L.is_empty(): return
	t_sense -= dt
	if t_sense <= 0.0:
		sense()
		t_sense = SENSE_EVERY
	if hold: return
	if running and spawned < L.count:
		t_spawn -= dt
		if t_spawn <= 0.0:
			_spawn()
			t_spawn = SPAWN_EVERY
	for k in kittens: _kitten_step(k, dt)
	for k in kittens.filter(func(k): return k.st == "lost" or (k.st in ["home", "ouch"] and k.t > 1.4)):
		k.rig.root.queue_free()
		kittens.erase(k)
	if running and spawned == L.count: t_run += dt
	if running and not ended and spawned == L.count and (t_run > TIME_LIMIT or kittens.is_empty()):
		ended = true
		running = false
		_finish_run()
	if running: _status()


func _go(k: Dictionary, st: String) -> void:
	k.st = st
	k.t = 0.0


func _kitten_step(k: Dictionary, dt: float) -> void:
	k.t += dt
	match k.st:
		"drop", "fall":
			k.vz -= GRAV * dt
			var nz: float = k.z + k.vz * dt
			var land := surface(k.x, k.y, k.z + 1.0)
			if land > VOID and land >= nz:
				k.z = land
				k.tile = Vector2i(floori(k.x / TILE), floori(k.y / TILE))
				var was_drop: bool = k.st == "drop"
				if k.top - land > FALLMAX:
					_go(k, "ouch"); lost += 1; _say(k, "sad")
				else:
					_go(k, "land"); _say(k, "happy" if was_drop else "confused")
			else:
				k.z = nz
				if k.z < -800.0:
					_go(k, "lost"); lost += 1
		"land":
			if k.t > 0.35: _choose(k)
		"wait":
			k.waited += dt
			if k.rev != heights_rev or k.t > 1.0: _choose(k)
		"move":
			var u := clampf(k.t / k.dur, 0.0, 1.0)
			var at: Vector3 = k.from.lerp(k.to, u)
			k.x = at.x; k.y = at.y
			k.ph += dt * TAU * (1.25 if k.kind != "scramble" else 2.4)
			match k.kind:
				"scramble": k.z = lerpf(k.z0, k.z1, smoothstep(0.35, 0.85, u))
				"hop": k.z = lerpf(k.z0, k.z1, smoothstep(0.45, 0.95, u)) + sin(PI * u) * 40.0
				_: k.z = lerpf(k.z0, k.z1, smoothstep(0.2, 0.8, u))
			if k.kind == "fall" and u >= 0.5:
				k.vz = 0.0; k.top = k.z0; _go(k, "fall"); return
			if u >= 1.0:
				k.tile = Vector2i(floori(k.x / TILE), floori(k.y / TILE))
				var under := surface(k.x, k.y, k.z + STEP)
				if under <= VOID or under < k.z - 20.0:          # the plank went away under it
					k.vz = 0.0; k.top = k.z; _go(k, "fall"); return
				k.z = under
				_choose(k)
	k.meow_t -= dt
	if k.meow_t <= 0.0 and k.st in ["move", "wait"]:
		_say(k, "cute")
		k.meow_t = 6.0 + rng.randf() * 8.0
	_pose(k)


func _choose(k: Dictionary) -> void:
	"""At a tile's centre: home, or the next tile of the cheapest way, or sit and wait."""
	if k.tile == Vector2i(L.exit[0], L.exit[1]):
		_go(k, "home"); home += 1; _say(k, "happy")
		return
	k.rev = heights_rev
	var desperate: bool = k.waited > PATIENCE
	var path := plan(k.tile, desperate)
	if path.is_empty():
		if k.st != "wait":
			_say(k, "confused")
			_go(k, "wait")
		else: k.t = 0.0
		return
	k.path = path
	var n: Vector2i = path[0]
	var hb: float = heights.get(n, VOID)
	var dh: float = hb - k.z
	k.from = Vector3(k.x, k.y, 0)
	k.to = centre(n)
	k.z0 = k.z
	k.yaw = atan2(k.to.y - k.from.y, k.to.x - k.from.x)
	if hb <= VOID or -dh > HOP:
		k.kind = "fall"; k.z1 = k.z; k.dur = TILE / SPEED
		_say(k, "sad")
	elif dh > STEP:
		k.kind = "scramble"; k.z1 = hb; k.dur = 1.6
		_say(k, "effort")
	elif dh < -60.0:
		k.kind = "hop"; k.z1 = hb; k.dur = 0.7
	else:
		k.kind = "walk"; k.z1 = hb; k.dur = TILE / SPEED
	k.waited = 0.0 if not desperate else k.waited
	_go(k, "move")


# ---------------- a kitten's look (after the kitten spike's smooth kitten) ----------------
func _ellipsoid(parent: Node3D, mat: Material, scale_v: Vector3, pos: Vector3) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 1.0; s.height = 2.0; s.radial_segments = 16; s.rings = 8
	mi.mesh = s
	mi.material_override = mat
	mi.scale = scale_v
	mi.position = pos
	parent.add_child(mi)
	return mi


func _kitten(coat: Dictionary) -> Dictionary:
	var fur := _mat(Color(coat.fur))
	var belly := _mat(Color(coat.belly))
	var pink := _mat(Color("ff9fb0"))
	var dark := _mat(Color("2a2024"))
	var root := Node3D.new()
	root.scale = Vector3.ONE * KS
	kitten_root.add_child(root)
	var squash := Node3D.new(); root.add_child(squash)
	var pivot := Node3D.new(); pivot.position.y = HIP; squash.add_child(pivot)
	var r := {"root": root, "squash": squash, "pivot": pivot, "legs": [], "ears": [], "tail": [], "eyes": []}
	_ellipsoid(pivot, fur, Vector3(0.3, 0.17, 0.16), Vector3(0.2, 0.05, 0))
	if coat.has("stripe"):
		for x in [0.12, 0.2, 0.28]: _ellipsoid(pivot, _mat(Color(coat.stripe)), Vector3(0.025, 0.172, 0.162), Vector3(x, 0.055, 0))
	_ellipsoid(pivot, belly, Vector3(0.24, 0.12, 0.13), Vector3(0.24, 0.0, 0))
	var head := Node3D.new(); head.position = Vector3(0.52, 0.27, 0); pivot.add_child(head); r["head"] = head
	_ellipsoid(head, fur, Vector3(0.19, 0.175, 0.21), Vector3.ZERO)
	_ellipsoid(head, belly, Vector3(0.07, 0.055, 0.1), Vector3(0.15, -0.065, 0))
	_ellipsoid(head, pink, Vector3.ONE * 0.022, Vector3(0.215, -0.03, 0))
	r["mouth"] = _ellipsoid(head, _mat(Color("c0394e")), Vector3(0.012, 0.03, 0.03), Vector3(0.212, -0.09, 0))
	for s in [-1, 1]:
		var eye := Node3D.new(); eye.position = Vector3(0.16, 0.035, s * 0.088); head.add_child(eye)
		_ellipsoid(eye, dark, Vector3(0.028, 0.048, 0.04), Vector3.ZERO)
		_ellipsoid(eye, _mat(Color.WHITE), Vector3.ONE * 0.012, Vector3(0.024, 0.018, -s * 0.008))
		r.eyes.append(eye)
		var ear := Node3D.new(); ear.position = Vector3(0, 0.14, s * 0.1); ear.rotation.x = s * 0.3; ear.set_meta("side", s); head.add_child(ear)
		for part in [[0.075, 0.14, Color(coat.get("ear", coat.fur)), Vector3(0, 0.05, 0)], [0.042, 0.09, Color("ff9fb0"), Vector3(0.03, 0.04, 0)]]:
			var mi := MeshInstance3D.new()
			var cone := CylinderMesh.new()
			cone.top_radius = 0.0; cone.bottom_radius = part[0]; cone.height = part[1]; cone.radial_segments = 4
			mi.mesh = cone
			mi.material_override = _mat(part[2])
			mi.position = part[3]
			mi.rotation.y = PI / 4
			ear.add_child(mi)
		r.ears.append(ear)
	for spot in [[0.4, 1], [0.4, -1], [0.0, 1], [0.0, -1]]:
		var g := Node3D.new(); g.position = Vector3(spot[0], 0, spot[1] * 0.09); g.set_meta("side", spot[1]); pivot.add_child(g)
		var leg := MeshInstance3D.new()
		var cap := CapsuleMesh.new(); cap.radius = 0.042; cap.height = 0.234
		leg.mesh = cap; leg.material_override = fur; leg.position.y = -0.1
		g.add_child(leg)
		_ellipsoid(g, belly, Vector3(0.058, 0.04, 0.05), Vector3(0.015, -0.2, 0))
		r.legs.append(g)
	var parent: Node3D = pivot
	var at := Vector3(-0.08, 0.08, 0)
	for i in 7:
		var g := Node3D.new(); g.position = at; parent.add_child(g)
		var tip: bool = coat.has("tip") and i >= 5
		var mat: Material = _mat(Color(coat.tip)) if tip else (_mat(Color(coat.stripe)) if coat.has("stripe") and i % 2 == 1 else fur)
		_ellipsoid(g, mat, Vector3.ONE * (0.045 - i * 0.003), Vector3(-0.03, 0, 0))
		r.tail.append(g)
		parent = g
		at = Vector3(-0.06, 0, 0)
	return r


func _pose(k: Dictionary) -> void:
	var r: Dictionary = k.rig
	var p := {"pitch": 0.0, "lift": 0.0, "fl": 0.0, "fr": 0.0, "bl": 0.0, "br": 0.0, "hp": 0.0, "ear": 0.0,
		"tail": 0.8, "curl": 0.18, "wag": 0.0, "sq": 1.0, "scale": 1.0, "eye": 1.0, "mouth": false}
	var t: float = k.t
	match k.st:
		"drop", "fall":
			p.fl = 0.6; p.fr = 0.6; p.bl = -0.5; p.br = -0.5; p.tail = 1.3; p.ear = 0.3; p.mouth = k.st == "fall"
			p.scale = smoothstep(0.0, 0.25, t) if k.st == "drop" else 1.0
		"land":
			p.sq = 1.0 - 0.22 * sin(PI * clampf(t / 0.35, 0, 1))
		"wait":
			p.pitch = 0.5; p.lift = -0.17; p.bl = 0.9; p.br = 0.9; p.fl = -0.5; p.fr = -0.5
			p.hp = sin(t * 1.7) * 0.25; p.wag = sin(t * 3.0) * 0.6; p.ear = 0.2 + 0.2 * sin(t * 2.3)
		"move":
			var a := sin(k.ph) * 0.5
			p.fl = a; p.br = a; p.fr = -a; p.bl = -a
			p.lift += absf(cos(k.ph)) * 0.014
			p.hp += sin(k.ph * 2.0) * 0.03
			p.wag += sin(k.ph * 0.5) * 0.35
			if k.kind == "scramble":
				var u: float = clampf(k.t / k.dur, 0, 1)
				p.pitch = 0.9 * sin(PI * smoothstep(0.1, 0.9, u))
				p.bl = -0.3 + sin(k.ph * 3.0) * 0.4; p.br = -0.3 - sin(k.ph * 3.0) * 0.4
				p.eye = 0.5; p.ear = 0.35
		"home":
			p.scale = maxf(0.001, 1.0 - t / 1.2)
		"ouch":
			p.sq = 0.35; p.eye = 0.08; p.ear = 0.9; p.tail = 0.1; p.scale = maxf(0.001, 1.0 - maxf(0.0, t - 0.6) / 0.8)
	var root: Node3D = r.root
	root.position = Geo.m2g(Vector3(k.x, k.y, k.z))
	root.rotation.y = k.yaw
	root.scale = Vector3.ONE * KS * p.scale
	r.squash.scale = Vector3(1.0 / sqrt(p.sq), p.sq, 1.0 / sqrt(p.sq))
	r.pivot.position.y = HIP + p.lift
	r.pivot.rotation.z = p.pitch
	var angles := [p.fl, p.fr, p.bl, p.br]
	for i in 4: r.legs[i].rotation.z = angles[i] - (p.pitch if k.st == "move" else 0.0)
	r.head.rotation.z = p.hp
	for e in r.ears:
		e.rotation.z = p.ear * 0.9
		e.rotation.x = e.get_meta("side") * (0.3 + p.ear * 0.45)
	r.tail[0].rotation.z = -p.tail
	r.tail[0].rotation.y = p.wag * 0.3
	for i in range(1, r.tail.size()):
		r.tail[i].rotation.z = -p.curl
		r.tail[i].rotation.y = p.wag * 0.22
	for e in r.eyes: e.scale.y = maxf(0.08, p.eye)
	r.mouth.visible = p.mouth


# ---------------- meows (the kitten spike's, made once as sounds) ----------------
func _render_meow(mw: Dictionary) -> AudioStreamWAV:
	var sr := 22050
	var d: float = mw.d
	var n := int((d + 0.04) * sr)
	var out := PackedFloat32Array(); out.resize(n)
	var phase := 0.0
	var bq := [[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]]       # x1 x2 y1 y2 per formant
	var co := [[0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0, 0.0]]
	var peak := 0.0
	for i in n:
		var t := float(i) / sr
		var u := clampf(t / d, 0.0, 1.0)
		var f: float = lerpf(mw.f[0], mw.f[1], u / 0.3) if u < 0.3 else mw.f[1] * pow(float(mw.f[2]) / mw.f[1], (u - 0.3) / 0.7)
		if mw.get("vib", false): f += sin(TAU * 5.5 * t) * 22.0 * minf(1.0, t / (d * 0.5))
		phase = fmod(phase + f / sr, 1.0)
		var saw := 2.0 * phase - 1.0
		if i % 32 == 0:
			for j in 2:
				var F: Array = mw.F1 if j == 0 else mw.F2
				var fc: float = lerpf(F[0], F[1], u / 0.35) if u < 0.35 else lerpf(F[1], F[2], (u - 0.35) / 0.65)
				var q := 5.0 if j == 0 else 9.0
				var w0 := TAU * fc / sr
				var alpha := sin(w0) / (2.0 * q)
				var a0 := 1.0 + alpha
				co[j] = [alpha / a0, 0.0, -alpha / a0, -2.0 * cos(w0) / a0, (1.0 - alpha) / a0]
		var y := 0.0
		for j in 2:
			var c: Array = co[j]
			var s: Array = bq[j]
			var yj: float = c[0] * saw + c[1] * s[0] + c[2] * s[1] - c[3] * s[2] - c[4] * s[3]
			s[1] = s[0]; s[0] = saw; s[3] = s[2]; s[2] = yj
			y += yj * (2.6 if j == 0 else 1.6)
		var env := 0.0
		if t < 0.035: env = t / 0.035
		elif t < d * 0.62: env = 1.0
		elif t < d: env = pow(0.0001, (t - d * 0.62) / (d * 0.38))
		if mw.get("trill", false) and t < 0.24: env *= 0.55 + 0.45 * (1.0 if fmod(t * 27.0, 1.0) < 0.5 else 0.0)
		out[i] = y * env * mw.v
		peak = maxf(peak, absf(out[i]))
	var data := PackedByteArray(); data.resize(n * 2)
	var gain := 0.7 / maxf(peak, 0.0001)
	for i in n: data.encode_s16(i * 2, int(clampf(out[i] * gain, -1.0, 1.0) * 32000.0))
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = sr
	wav.stereo = false
	wav.data = data
	return wav


# ---------------- runs ----------------
func _physics_process(dt: float) -> void:
	for i in (3 if fast else 1): step(dt)


func go() -> void:
	"""Go / Again: the kittens start over (the build stays)."""
	banner.visible = false
	_reset_run()
	running = true
	t_spawn = FIRST_DROP
	_status()


func _reset_run() -> void:
	for k in kittens: k.rig.root.queue_free()
	kittens.clear()
	running = false; ended = false; spawned = 0; t_spawn = 0.0; t_run = 0.0; home = 0; lost = 0
	_status()


func _finish_run() -> void:
	var won_now := home >= int(L.need)
	banner.visible = true
	if won_now:
		banner_title.text = "You built it all!" if li == levels.size() - 1 else "Level done"
		banner_text.text = "%d of %d kittens got home." % [home, L.count]
		banner_button.text = "Next level" if li < levels.size() - 1 else "Play again"
	else:
		banner_title.text = "Not quite"
		banner_text.text = "%d got home%s, and %d need to. Your build is still there: change it and send the kittens again." % [
			home, " before time ran out" if t_run > TIME_LIMIT else "", L.need]
		banner_button.text = "Send them again"
	_status()


func _banner_pressed() -> void:
	banner.visible = false
	if ended and home >= int(L.need): load_level(li + 1)
	else: go()


func sim(seconds: float) -> void:
	"""Tests: run the kittens this long at once."""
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
		win.pipsOut = JSON.stringify({"level": li + 1, "home": home, "lost": lost, "ended": ended, "won": won(), "ops": m.doc.ops.size(),
			"kittens": kittens.size(), "spawned": spawned}))
	var level := JavaScriptBridge.create_callback(func(args): load_level(int(args[0]) - 1))
	var start := JavaScriptBridge.create_callback(func(_args): go())
	var pause := JavaScriptBridge.create_callback(func(args): hold = bool(args[0]))
	_js_callbacks = [screen, state, level, start, pause]
	win.pipsScreen = screen
	win.pipsState = state
	win.pipsLevel = level
	win.pipsGo = start
	win.pipsHold = pause


# ---------------- interface ----------------
func _status() -> void:
	if ui_status == null or L.is_empty(): return
	ui_status.text = "Home %d of %d   Need %d   Lost %d" % [home, L.count, L.need, lost]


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
	var layer := CanvasLayer.new()
	layer.layer = 5
	add_child(layer)
	var panel := PanelContainer.new()
	panel.anchor_left = 0.0; panel.anchor_top = 1.0; panel.anchor_bottom = 1.0
	panel.offset_left = 12; panel.offset_bottom = -44; panel.offset_top = -200; panel.offset_right = 560
	panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color("1d2b36e6"); sb.set_corner_radius_all(12); sb.set_content_margin_all(12)
	panel.add_theme_stylebox_override("panel", sb)
	layer.add_child(panel)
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
	ui_go = _button("Again", go)
	ui_go.tooltip_text = "Send the kittens again (your build stays)"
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
	layer.add_child(banner)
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
