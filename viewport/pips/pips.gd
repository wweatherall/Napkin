extends Node3D
## Pips (spike, branch claude/project-thread-8wb81e, William 2026-12-27): a kitten game on top of Napkin. Kittens drop
## into a 3D yard as soon as a level opens and look for a way to the food bowl; the player builds with Napkin's own
## tools to give them one. `--pips` starts it (main.gd); the web page passes it when its address has "pips" or
## "tutorial" in it. Desktop Napkin without the flag is untouched.
##
## The yard is a grid of TILE squares (pips/levels.gd). Twice a second the game feels each tile's top by casting rays
## down at it: Napkin's boards (the instant draft as much as FreeCAD's mesh: both carry physics shapes on layer 1) and
## the ground. Each kitten plans on what it knows, after kitten-paths: it sees drops and anything it could climb within
## SIGHT, hopes an unknown tile is fine (so it walks an edge looking for a way down), and only learns a tall wall by
## bumping into it. Costs: a step 1, a scramble 2.5, a hop down 2, a fall 60. It plans again at each tile and when the
## yard changes, so it reacts to a plank the moment it's drawn. With no way it sits and waits; after PATIENCE it gives
## up and jumps; with no way at all it's out. Kittens don't walk through each other: they stop, step round, squeeze.
## At the bowl they sit and wait until every kitten still in the level is there, then all eat, and the level is done.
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
const TIME_LIMIT := 180.0   # s after the last kitten drops in, a backstop: whoever isn't at the bowl by then is out
const GIVE_UP := 8.0        # s a kitten that gave up waiting looks for any way at all before it's out
const SIGHT := 3            # tiles a kitten sees round it
const EAT_FOR := 3.0        # s everyone eats before the level is done
const BOWL_R := 215.0       # mm from the bowl to a kitten's back legs as it eats
const BOWL_SLOTS := 8
const COST := {"step": 1.0, "scramble": 2.5, "hop": 2.0, "fall": 60.0}
const SAMPLES := [Vector2.ZERO, Vector2(60, 0), Vector2(-60, 0), Vector2(0, 60), Vector2(0, -60), Vector2(60, 60),
	Vector2(-60, 60), Vector2(60, -60), Vector2(-60, -60)]
const SITTING := ["wait", "land", "splat", "blocked", "peek", "gather", "eat"]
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
var spots := {}             # Vector2i tile -> where on it a kitten stands, from its middle (mm)
var kittens: Array = []
var running := false
var ended := false
var hold := false           # tests: the kittens wait while a test builds
var fast := false
var spawned := 0
var t_spawn := 0.0
var t_run := 0.0
var t_sense := 0.0
var home := 0               # kittens at the bowl
var t_eat := -1.0           # s of dinner left, or -1 before it
var show_paths := true
var lost_why: Array = []     # tests: how each kitten was lost
var ui_paths: Button
var ui_panel: PanelContainer
var touch                   # pips/touch.gd: fingers, a narrow screen's toolbar, the number pad
var lost := 0
var ready_to_play := false
var level_floor := 0        # ops the level starts with: undo stops there
var _load_seq := 0
var _opening := ""          # the model file a level is waiting to open
var _open_wait := 0.0
var _home_model := ""       # the model Napkin had open before Pips: the one it should reopen next time
var _level_dir := ""        # where the levels' scratch model files go
var _kept_home := false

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
	_hatch(); _bowl()
	# each start is a fresh model file: FreeCAD writes every board anew, and nothing of the last level lingers
	_load_seq += 1
	if _level_dir == "":
		if not m.doc.model_path.get_file().begins_with("pips-"): _home_model = m.doc.model_path
		_level_dir = m.doc.model_path.get_base_dir()        # a page's own scratch folder
		if not OS.has_feature("web"):                       # on a desktop: the first model's outputs, not beside the
			_level_dir = m.doc.out_dir.path_join("pips")    # user's own models (a test run: its own --out folder)
			DirAccess.make_dir_recursive_absolute(_level_dir)
	_opening = _level_dir.path_join("pips-%d.FCStd" % _load_seq)
	_kept_home = false
	_open_wait = 0.0
	running = false
	m.files.switch_model(_opening, true)
	_keep_home()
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
	_keep_home()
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


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST: _keep_home()


func _keep_home() -> void:
	"""Napkin opens the user's own model next time, never a level's scratch file (opening a level remembers it)."""
	if not m.test_mode and not OS.has_feature("web") and _home_model != "":
		m.files._remember_model(_home_model)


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
		for k in v:
			var key := String(k)
			if key in ["tie", "ties", "link", "links"] or key.ends_with("_ties") or key.ends_with("_link"): continue     # snapping to the grass is fine
			if _mentions(v[k], ids): return true
	if v is Array:
		for x in v: if _mentions(x, ids): return true
	return false


func _process(dt: float) -> void:
	if _opening != "":
		_open_wait += dt
		if m.doc.model_path == _opening and not _kept_home:
			_kept_home = true
			_keep_home()                                # the switch has happened (it waits for the last level's save)
		if m.doc.opened and m.doc.model_path == _opening and not m.prompts.leaving(): _fill_level()
		elif _open_wait > 30.0 and not m.prompts.leaving():     # not while a save is asked about; never fill the last level's model
			_opening = ""
			_keep_home()
			ui_title.text = "Level %d didn't open. Reset level tries again." % (li + 1)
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


func _bowl() -> void:
	"""The food bowl on the goal tile: kittens gather round it and eat once every kitten that can make it is there."""
	var c := centre(goal())
	var z := _ground_at(goal())
	var mi := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.07; cyl.bottom_radius = 0.05; cyl.height = 0.04
	mi.mesh = cyl
	mi.material_override = _mat(Color("d64545"))
	mi.position = Geo.m2g(Vector3(c.x, c.y, z + 20))
	scenery.add_child(mi)
	for i in 9:
		var a := i * TAU / 9.0
		var kib := MeshInstance3D.new()
		var s := SphereMesh.new(); s.radius = 0.012; s.height = 0.02
		kib.mesh = s
		kib.material_override = _mat(Color("9a5b2c"))
		kib.position = Geo.m2g(Vector3(c.x + cos(a) * 30.0 * (i % 3) / 2.0, c.y + sin(a) * 30.0 * (i % 3) / 2.0, z + 42))
		scenery.add_child(kib)
	var lab := Label3D.new()
	lab.text = "food"
	lab.font_size = 64
	lab.pixel_size = 0.0011
	lab.outline_size = 12
	lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lab.position = Geo.m2g(Vector3(c.x, c.y, z + 170))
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
	"""Each tile's height: the highest top under nine points across it, so a narrow board counts; and its spot, the
	point nearest its middle that's on that top, which is where a kitten stands on it (a bridge narrower than a tile,
	off its middle, still carries kittens)."""
	var changed := false
	for c in L.cols:
		for r in L.rows:
			var t := Vector2i(c, r)
			var o := centre(t)
			var h := VOID
			var found: Array = []
			for d in SAMPLES:
				var at := surface(o.x + d.x, o.y + d.y)
				found.append(at)
				h = maxf(h, at)
			if h > VOID and h < -500.0: h = VOID          # the bottom of a hole
			var spot := Vector2.ZERO
			if h > VOID:
				for i in SAMPLES.size():                  # SAMPLES go out from the middle
					if found[i] >= h - 45.0: spot = SAMPLES[i]; break
			spots[t] = spot
			if absf(heights.get(t, 1e9) - h) > 2.0:
				heights[t] = h
				changed = true
	if changed: heights_rev += 1


# ---------------- what a kitten knows, and its way (after kitten-paths) ----------------
func classify(dh: float) -> String:
	"""What a height change is to a kitten."""
	if dh > SCRAMBLE: return "tall"
	if dh > STEP: return "scramble"
	if dh >= -60.0: return "step"
	if dh >= -HOP: return "hop"
	return "fall"


func reveal(k: Dictionary, rad: int, all := false) -> void:
	"""A kitten sees drops and anything it could climb within `rad` tiles, and keeps up with tiles it already knows.
	A wall too tall to climb it can't judge until it bumps into it; then it has a good look round (all)."""
	for dc in range(-rad, rad + 1):
		for dr in range(-rad, rad + 1):
			if dc * dc + dr * dr > rad * rad: continue
			var t: Vector2i = k.tile + Vector2i(dc, dr)
			if not heights.has(t): continue
			var h: float = heights[t]
			if all or h <= _here(k) + SCRAMBLE or k.known.has(t): k.known[t] = h


func _here(k: Dictionary) -> float:
	"""The height of the tile a kitten is on, as the yard is felt: what it plans from. (Its own height is where it
	stands, lower on a ramp's tile than the tile's top: planning from that sent kittens back and forth across a ramp.)"""
	var h: float = heights.get(k.tile, k.z)
	return k.z if h <= VOID else h


func plan(k: Dictionary, desperate := false) -> Array:
	"""The cheapest tiles to the bowl on what this kitten knows (not counting where it is), or [] when it sees no way.
	An unknown tile could be anything, so it hopes (cost 1.5): that's how it walks the edge looking for a way down and
	finds the stairs. Costs: a step 1, a scramble 2.5, a hop down 2, a fall it survives 60. A hole, or a drop it
	wouldn't survive, only once it has given up waiting (desperate), and then it goes on through as if flat."""
	var from: Vector2i = k.tile
	var g := goal()
	var dist := {from: 0.0}
	var est := {from: _here(k)}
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
		if t == g: break
		var hu = est.get(t)
		if hu != null and hu <= VOID:
			if not desperate: continue                     # a hole ends the way
			hu = null
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var n: Vector2i = t + d
			if n.x < 0 or n.y < 0 or n.x >= L.cols or n.y >= L.rows or done.has(n): continue
			var hv = k.known.get(n)
			var c := 1.5
			if hv != null and hu != null:
				if hv <= VOID or hu - hv > FALLMAX:
					if not desperate: continue
					c = 1000.0
				else:
					var type := classify(hv - hu)
					if type == "tall": continue
					c = COST[type]
			elif hv != null and hv <= VOID:
				if not desperate: continue
				c = 1000.0
			var nd: float = dist[t] + c
			if nd < dist.get(n, INF):
				dist[n] = nd
				est[n] = hv
				prev[n] = t
				open.append(n)
	if not prev.has(g): return []
	var path: Array = []
	var t2 := g
	while t2 != from:
		path.push_front(t2)
		t2 = prev[t2]
	return path


# ---------------- kittens ----------------
func _spawn() -> void:
	var coat: Dictionary = COATS[spawned % COATS.size()]
	var ent := Vector2i(L.ent[0], L.ent[1])
	var c := centre(ent)
	var top := _ground_at(ent) + 380.0
	var k := {"i": spawned, "tile": ent, "x": c.x, "y": c.y, "z": top, "vz": 0.0, "st": "drop", "t": 0.0, "top": top,
		"yaw": 0.0, "ph": rng.randf() * TAU, "from": c, "to": c, "kind": "", "dur": 1.0, "u": 0.0, "z0": 0.0, "z1": 0.0,
		"waited": 0.0, "gaveup": 0.0, "rev": -1, "path": [], "known": {}, "next": ent, "aim": ent,
		"off": (1.0 if spawned % 2 == 0 else -1.0) * rng.randf_range(12.0, 40.0), "blocked": 0.0, "squeeze": 0.0,
		"bump": 0.0, "slot": -1, "to_bowl": false, "sidestepped": false, "dot_t": 0.0, "meow_t": 3.0 + rng.randf() * 5.0, "voice": coat.voice, "coat": coat,
		"rig": _kitten(coat), "dots": _dots(coat)}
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
	_nudge(dt)
	for k in kittens.filter(func(k): return k.st == "lost" or (k.st in ["ouch", "poof"] and k.t > 1.4)):
		k.rig.root.queue_free()
		k.dots.queue_free()
		kittens.erase(k)
	if running and spawned == L.count: t_run += dt
	if running and not ended and spawned == L.count:
		if t_eat < 0.0 and t_run > TIME_LIMIT:
			for k in kittens:
				if not k.st in ["gather", "lost", "ouch", "poof"]: _poof(k)            # out of time: whoever isn't at the bowl won't make it now
		if t_eat < 0.0 and kittens.all(func(k): return k.st == "gather"):
			if home == 0:
				ended = true; running = false; _finish_run()
			else:
				t_eat = EAT_FOR                           # everyone who can make it is here: dinner
				for k in kittens: _go(k, "eat")
				_say(kittens[0], "happy")
		elif t_eat >= 0.0:
			t_eat -= dt
			if t_eat < 0.0:
				ended = true; running = false; _finish_run()
	if running: _status()


func _go(k: Dictionary, st: String) -> void:
	k.st = st
	k.t = 0.0


func _lose(k: Dictionary, st: String) -> void:
	lost_why.append("kitten %d %s while %s (%s u %.2f blocked %.1f) on tile %s at %s z %.0f (fell from %.0f) after %.0f s, path %s" % [
		k.i, st, k.st, k.kind, k.u, k.blocked, k.tile, Vector2(k.x, k.y).round(), k.z, k.top, t_run, k.path.slice(0, 4)])
	_go(k, st)
	lost += 1
	k.path = []
	_draw_path(k)


func _poof(k: Dictionary) -> void:
	"""A kitten that can't find any way at all goes home the long way: it's out of the level."""
	_lose(k, "poof")
	_say(k, "sad")


func _kitten_step(k: Dictionary, dt: float) -> void:
	k.t += dt
	k.bump = maxf(0.0, k.bump - dt * 3.0)
	match k.st:
		"drop", "fall":
			k.vz -= GRAV * dt
			var nz: float = k.z + k.vz * dt
			var land := surface(k.x, k.y, k.z + 1.0)
			if land > VOID and land >= nz:
				var drop: float = k.top - land
				var was_drop: bool = k.st == "drop"
				k.z = land
				k.tile = Vector2i(floori(k.x / TILE), floori(k.y / TILE))
				if drop > FALLMAX:
					_lose(k, "ouch"); _say(k, "sad")
				elif not was_drop and drop > HOP:
					_go(k, "splat"); _say(k, "sad")            # dazed, then it shakes it off
				else:
					_go(k, "land"); _say(k, "happy" if was_drop else "confused")
			else:
				k.z = nz
				if k.z < -800.0: _lose(k, "lost")
		"land":
			if k.t > 0.35: _choose(k)
		"splat":
			if k.t > 1.5: _choose(k)
		"blocked":                                   # bumped a wall: looks up at it, sits, paws it, has a good look round
			if k.t > 1.7:
				reveal(k, SIGHT, true)
				for o in kittens:                      # the others watched: they know that wall now too
					if o != k:
						for t in k.known:
							if absi(t.x - k.tile.x) <= SIGHT and absi(t.y - k.tile.y) <= SIGHT: o.known[t] = k.known[t]
				_choose(k)
		"peek":                                      # a drop it didn't expect: looks down, shakes its head, thinks again
			if k.t > 1.2: _choose(k)
		"teeter":                                    # a fall it means to take: wobbles at the edge, then slips off
			if k.t > 0.9: _start_move(k)
		"wait":
			k.waited += dt
			if k.waited > PATIENCE: k.gaveup += dt
			if k.gaveup > GIVE_UP: _poof(k)
			elif k.rev != heights_rev or k.t > 1.5: _choose(k)
		"move":
			_walk(k, dt)
		"gather":                                    # at the bowl, waiting for everyone who can still come
			k.yaw = lerp_angle(k.yaw, _face_bowl(k), minf(1.0, dt * 6.0))
		"eat":
			k.yaw = _face_bowl(k)
	k.meow_t -= dt
	if k.meow_t <= 0.0 and k.st in ["move", "wait", "gather", "eat"]:
		_say(k, "happy" if k.st == "eat" else ("confused" if k.st == "wait" else "cute"))
		k.meow_t = (2.0 if k.st == "eat" else 6.0) + rng.randf() * 6.0
	_pose(k)


func _walk(k: Dictionary, dt: float) -> void:
	"""One frame of a move between tiles. Another kitten close ahead stops it (a little bump); stuck behind one a while,
	it steps round to the other side; still stuck, it squeezes past."""
	var du: float = dt / k.dur
	var nu: float = minf(1.0, k.u + du)
	var now: Vector3 = k.from.lerp(k.to, k.u)
	var nxt: Vector3 = k.from.lerp(k.to, nu)
	var o = null if k.kind in ["fall", "scramble"] or k.squeeze > 0.0 else _in_the_way(k, now, nxt)
	k.squeeze = maxf(0.0, k.squeeze - dt)
	if o != null:
		if k.blocked == 0.0: k.bump = 1.0
		k.blocked += dt
		if k.blocked > 2.6:
			k.squeeze = 1.0; k.blocked = 0.0
		elif k.blocked > 0.6 and k.kind == "walk" and not k.sidestepped and not k.to_bowl:
			_sidestep(k, o, now)
		return
	k.blocked = 0.0
	k.u = nu
	k.dot_t -= dt
	if k.dot_t <= 0.0 and show_paths:
		k.dot_t = 0.25
		_draw_path(k)
	var u: float = k.u
	k.x = nxt.x; k.y = nxt.y
	k.ph += dt * TAU * (1.25 if k.kind != "scramble" else 2.4)
	match k.kind:
		"scramble": k.z = lerpf(k.z0, k.z1, smoothstep(0.35, 0.85, u))
		"hop": k.z = lerpf(k.z0, k.z1, smoothstep(0.45, 0.95, u)) + sin(PI * u) * 40.0
		_: k.z = lerpf(k.z0, k.z1, smoothstep(0.2, 0.8, u))
	if k.kind == "fall" and u >= 0.5:
		k.vz = 0.0; k.top = k.z0; _go(k, "fall"); return
	if u >= 1.0:
		if k.get("to_bowl", false):
			_go(k, "gather")
			home += 1
			_say(k, "happy")
			k.path = []
			_draw_path(k)
			return
		k.tile = Vector2i(floori(k.x / TILE), floori(k.y / TILE))
		var under := surface(k.x, k.y, k.z + STEP)
		if under <= VOID or under < k.z - SCRAMBLE:      # the plank went away under it (a smaller drop: down a ramp)
			k.vz = 0.0; k.top = k.z; _go(k, "fall"); return
		k.z = under
		_choose(k)


func _body(k: Dictionary, at: Vector3, yaw: float) -> Vector2:
	"""Where a kitten's middle is (its origin is at its back legs)."""
	return Vector2(at.x, at.y) + Vector2(cos(yaw), sin(yaw)) * 55.0


func _in_the_way(k: Dictionary, now: Vector3, nxt: Vector3):
	"""The kitten this step would walk into, or null."""
	var a := _body(k, now, k.yaw)
	var b := _body(k, nxt, k.yaw)
	for o in kittens:
		if o == k or o.st in ["drop", "fall", "lost", "ouch", "poof"]: continue
		if k.get("to_bowl", false) and o.st in ["gather", "eat"]: continue     # they shuffle up (_nudge)
		if absf(o.z - k.z) > 90.0: continue
		var c := _body(o, Vector3(o.x, o.y, 0), o.yaw)
		var dn := b.distance_to(c)
		if dn < 115.0 and dn < a.distance_to(c) - 0.01: return o
	return null


func _sidestep(k: Dictionary, o: Dictionary, now: Vector3) -> void:
	"""Go round the kitten in the way: aim for the other side of the same tile."""
	k.sidestepped = true
	var dir: Vector3 = (k.to - k.from).normalized()
	var side := Vector3(-dir.y, dir.x, 0)
	var rel: float = side.dot(Vector3(o.x, o.y, 0) - now)
	var off := -signf(rel if absf(rel) > 1.0 else 1.0) * 70.0
	var target := stand(k.next) + side * off
	if not supported(target, k.z1): return            # no room beside it: wait in line (then squeeze past)
	k.off = off
	k.from = now
	k.to = target
	k.z0 = k.z
	k.dur = maxf(0.2, k.from.distance_to(k.to) / SPEED)
	k.u = 0.0
	k.yaw = atan2(k.to.y - k.from.y, k.to.x - k.from.x)


func _nudge(dt: float) -> void:
	"""Sitting kittens shuffle apart so none sits inside another."""
	for i in kittens.size():
		var a: Dictionary = kittens[i]
		if not a.st in SITTING: continue
		for j in range(i + 1, kittens.size()):
			var b: Dictionary = kittens[j]
			if not b.st in SITTING or absf(a.z - b.z) > 90.0: continue
			var d := Vector2(b.x - a.x, b.y - a.y)
			var len := d.length()
			if len > 110.0: continue
			if len < 1.0: d = Vector2(1, 0).rotated(rng.randf() * TAU); len = 1.0
			var push := d / len * minf(110.0 - len, 80.0 * dt)
			for pair in [[a, -1.0], [b, 1.0]]:
				var kk: Dictionary = pair[0]
				if kk.st in ["gather", "eat"]: continue      # its place at the bowl stays put
				var tc := centre(kk.tile)
				var nx := clampf(kk.x + push.x * pair[1], tc.x - 80.0, tc.x + 80.0)
				var ny := clampf(kk.y + push.y * pair[1], tc.y - 80.0, tc.y + 80.0)
				if supported(Vector3(nx, ny, 0), kk.z, 15.0):        # never shuffled off an edge
					kk.x = nx; kk.y = ny


func _choose(k: Dictionary) -> void:
	"""At a tile: what it can see now, then the next tile of the cheapest way it knows, or sit and wait."""
	if k.tile == goal():                              # landed by the bowl
		k.next = k.tile
		_start_move(k)
		return
	reveal(k, SIGHT)
	k.rev = heights_rev
	var desperate: bool = k.waited > PATIENCE
	var path := plan(k, desperate)
	k.path = path
	if path.is_empty():
		_draw_path(k)
		if k.st != "wait":
			_say(k, "confused")
			_go(k, "wait")
		else: k.t = 0.0
		return
	var n: Vector2i = path[0]
	var hb: float = heights.get(n, VOID)
	var knew: bool = k.known.has(n) and absf(k.known[n] - hb) < 2.0
	var here := _here(k)
	if hb <= here + SCRAMBLE: k.known[n] = hb         # the next tile it sees, unless it's a wall it can't judge
	k.next = n
	k.yaw = atan2(n.y - k.tile.y, n.x - k.tile.x)
	_draw_path(k)
	var type := classify(hb - here) if hb > VOID else "fall"
	match type:
		"tall":
			_go(k, "blocked"); _say(k, "confused")         # it hoped it was lower
			return
		"fall":
			if not knew:
				_go(k, "peek")                             # a drop it didn't see coming
				return
			_go(k, "teeter")
			if hb <= VOID or here - hb > FALLMAX: _say(k, "sad")
			return
	_start_move(k)


func stand(t: Vector2i) -> Vector3:
	"""Where a kitten stands on a tile."""
	var s: Vector2 = spots.get(t, Vector2.ZERO)
	return centre(t) + Vector3(s.x, s.y, 0)


func supported(p: Vector3, h: float, tol := 40.0) -> bool:
	"""Whether a kitten standing at p would be on a top at about height h (not off an edge)."""
	return absf(surface(p.x, p.y, h + SCRAMBLE) - h) <= tol


func _start_move(k: Dictionary) -> void:
	var n: Vector2i = k.next
	var hb: float = heights.get(n, VOID)
	var dh: float = hb - _here(k)
	var d := Vector2(n - k.tile)
	var side := Vector3(-d.y, d.x, 0)
	k.from = Vector3(k.x, k.y, 0)
	k.to = stand(n)
	if hb > VOID and supported(k.to + side * k.off, hb): k.to += side * k.off      # its own lane, where there's room
	k.to_bowl = n == goal()
	k.sidestepped = false
	if k.to_bowl:
		k.slot = _free_slot(k)
		k.to = _slot_at(k.slot)
	k.z0 = k.z
	k.u = 0.0
	k.blocked = 0.0
	k.yaw = atan2(k.to.y - k.from.y, k.to.x - k.from.x)
	var len := Vector2(k.to.x - k.from.x, k.to.y - k.from.y).length()
	var top := surface(k.to.x, k.to.y, hb + SCRAMBLE) if hb > VOID else VOID
	if top > VOID and absf(top - hb) <= 45.0: hb = top         # the height right where it will stand (a ramp)
	if hb <= VOID or -dh > HOP:
		k.kind = "fall"; k.z1 = k.z; k.dur = maxf(0.3, len / SPEED)
	elif dh > STEP:
		k.kind = "scramble"; k.z1 = hb; k.dur = 1.6
		_say(k, "effort")
	elif dh < -60.0:
		k.kind = "hop"; k.z1 = hb; k.dur = 0.7
	else:
		k.kind = "walk"; k.z1 = hb; k.dur = maxf(0.3, len / SPEED)
	if k.waited <= PATIENCE: k.waited = 0.0
	k.gaveup = 0.0
	_go(k, "move")


# ---------------- the food bowl ----------------
func goal() -> Vector2i:
	return Vector2i(L.exit[0], L.exit[1])


func _slot_at(s: int) -> Vector3:
	"""Places round the bowl: BOWL_SLOTS at BOWL_R, then as many closer in (for a bowl near an edge); -1 (none free or
	none on solid ground): beside the bowl."""
	if s < 0: return stand(goal()) + Vector3(rng.randf_range(-60, 60), rng.randf_range(-60, 60), 0)
	var c := centre(goal())
	var a := (s % BOWL_SLOTS) * TAU / BOWL_SLOTS + (0.0 if s < BOWL_SLOTS else PI / BOWL_SLOTS)
	var r := BOWL_R if s < BOWL_SLOTS else 150.0
	return Vector3(c.x + cos(a) * r, c.y + sin(a) * r, 0)


func _free_slot(k: Dictionary) -> int:
	"""The free place round the bowl nearest the side it comes from."""
	var taken := {}
	for o in kittens:
		if o != k and o.slot >= 0 and not o.st in ["lost", "ouch", "poof"]: taken[o.slot] = true
	var c := centre(goal())
	var from_a := atan2(k.y - c.y, k.x - c.x)
	var h: float = heights.get(goal(), 0.0)
	var best := -1
	var best_d := INF
	for s in BOWL_SLOTS * 2:
		if taken.has(s) or not supported(_slot_at(s), h, 15.0): continue
		var p := _slot_at(s)
		var dd := absf(angle_difference(from_a, atan2(p.y - c.y, p.x - c.x))) + (0.0 if s < BOWL_SLOTS else 10.0)
		if dd < best_d: best_d = dd; best = s
	return best


func _face_bowl(k: Dictionary) -> float:
	var c := centre(goal())
	return atan2(c.y - k.y, c.x - k.x)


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
	r["heart"] = _heart(root)
	return r


func _pose(k: Dictionary) -> void:
	var r: Dictionary = k.rig
	var p := {"pitch": 0.0, "lift": 0.0, "fl": 0.0, "fr": 0.0, "bl": 0.0, "br": 0.0, "hp": 0.0, "hy": 0.0, "roll": 0.0,
		"ear": 0.0, "tail": 0.8, "curl": 0.18, "wag": 0.0, "sq": 1.0, "scale": 1.0, "eye": 1.0, "mouth": false, "spin": 0.0}
	var t: float = k.t
	var sit := func():
		p.pitch = 0.5; p.lift = -0.17; p.bl = 0.9; p.br = 0.9; p.fl = -0.5; p.fr = -0.5
	match k.st:
		"drop", "fall":
			p.fl = 0.6; p.fr = 0.6; p.bl = -0.5; p.br = -0.5; p.tail = 1.3; p.ear = 0.3; p.mouth = k.st == "fall"
			p.scale = smoothstep(0.0, 0.25, t) if k.st == "drop" else 1.0
		"land":
			p.sq = 1.0 - 0.22 * sin(PI * clampf(t / 0.35, 0, 1))
		"wait":                                      # sits, confused, looking about for a way
			sit.call()
			p.hp = sin(t * 1.7) * 0.25; p.hy = sin(t * 1.1) * 0.5; p.wag = sin(t * 3.0) * 0.6
			p.ear = 0.2 + 0.2 * sin(t * 2.3) + (0.4 if k.gaveup > 0.0 else 0.0)
		"blocked":                                   # bonk, sit, look up at the wall, paw at it
			if t < 0.3:
				p.sq = 1.0 - 0.25 * sin(PI * t / 0.3); p.ear = 0.8; p.eye = 0.3
			else:
				sit.call()
				p.hp = 0.8 * smoothstep(0.3, 0.6, t); p.ear = 0.5; p.tail = 0.4
				if t > 0.9 and t < 1.5: p.fl = -1.3 + sin(t * 11.0) * 0.45
		"peek":                                      # looks down over the edge, shakes its head
			p.pitch = -0.25; p.hp = -0.7; p.ear = 0.45; p.tail = 0.5
			if t > 0.7: p.hy = sin(t * 28.0) * 0.5
		"teeter":                                    # wobbles at the edge, then slips off
			p.pitch = -0.2; p.roll = sin(t * 16.0) * 0.28; p.ear = 0.7; p.eye = 1.3; p.tail = 1.4
			p.wag = sin(t * 12.0) * 0.8; p.fl = 0.4 * sin(t * 16.0); p.fr = -0.4 * sin(t * 16.0)
		"splat":                                     # flat and dazed, then it gets up and shakes it off
			if t < 0.6: p.sq = 0.45; p.eye = 0.08; p.ear = 0.9; p.tail = 0.1
			elif t < 1.0: p.sq = lerpf(0.45, 1.0, (t - 0.6) / 0.4); p.eye = 0.5; p.ear = 0.5
			else: p.hy = sin(t * 35.0) * 0.6; p.roll = sin(t * 35.0) * 0.2; p.ear = 0.3
		"move":
			var a := sin(k.ph) * 0.5
			if k.blocked > 0.0: a = 0.0
			p.fl = a; p.br = a; p.fr = -a; p.bl = -a
			p.lift += absf(cos(k.ph)) * 0.014
			p.hp += sin(k.ph * 2.0) * 0.03
			p.wag += sin(k.ph * 0.5) * 0.35
			p.sq = 1.0 - 0.15 * k.bump; p.ear = 0.6 * k.bump
			if k.kind == "scramble":
				var u: float = clampf(k.u, 0, 1)
				p.pitch = 0.9 * sin(PI * smoothstep(0.1, 0.9, u))
				p.bl = -0.3 + sin(k.ph * 3.0) * 0.4; p.br = -0.3 - sin(k.ph * 3.0) * 0.4
				p.eye = 0.5; p.ear = 0.35
		"gather":                                    # sits by the bowl, waits for the others
			sit.call()
			p.hp = -0.25 + sin(t * 0.9) * 0.08; p.hy = sin(t * 0.7 + k.ph) * 0.25; p.wag = sin(t * 2.0) * 0.4; p.tail = 1.0
		"eat":
			p.pitch = -0.35; p.hp = -0.6 + sin(t * 9.0) * 0.12; p.mouth = fmod(t * 4.5, 1.0) < 0.5; p.eye = 0.35
			p.tail = 1.3; p.wag = sin(t * 6.0) * 0.6; p.curl = 0.3
		"ouch":
			p.sq = 0.35; p.eye = 0.08; p.ear = 0.9; p.tail = 0.1; p.scale = maxf(0.001, 1.0 - maxf(0.0, t - 0.6) / 0.8)
		"poof":
			sit.call()
			p.ear = 0.8; p.spin = t * t * 14.0; p.scale = maxf(0.001, 1.0 - t / 1.2); p.lift = t * 0.6
	var root: Node3D = r.root
	root.position = Geo.m2g(Vector3(k.x, k.y, k.z))
	root.rotation.y = k.yaw + p.spin
	root.scale = Vector3.ONE * KS * p.scale
	r.squash.scale = Vector3(1.0 / sqrt(p.sq), p.sq, 1.0 / sqrt(p.sq))
	r.pivot.position.y = HIP + p.lift
	r.pivot.rotation.z = p.pitch
	r.pivot.rotation.x = p.roll
	var angles := [p.fl, p.fr, p.bl, p.br]
	for i in 4: r.legs[i].rotation.z = angles[i] - (p.pitch if k.st in ["move", "peek", "teeter", "eat"] else 0.0)
	r.head.rotation.z = p.hp
	r.head.rotation.y = p.hy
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
	var heart: Node3D = r.heart
	heart.visible = k.st == "eat"
	if heart.visible:
		var c := fmod(t + k.ph * 0.2, 1.3) / 1.3
		heart.position = Vector3(0.45, 0.8 + c * 0.9, 0)
		heart.scale = Vector3.ONE * (0.6 + 0.6 * sin(PI * c))


func _heart(parent: Node3D) -> Node3D:
	"""A little heart over an eating kitten (shapes, so it needs no font)."""
	var h := Node3D.new()
	parent.add_child(h)
	var pink := _mat(Color("ff5c8a"))
	pink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	for s in [-1, 1]: _ellipsoid(h, pink, Vector3.ONE * 0.06, Vector3(0, 0.03, s * 0.045))
	var mi := MeshInstance3D.new()
	var cone := CylinderMesh.new()
	cone.top_radius = 0.0; cone.bottom_radius = 0.095; cone.height = 0.11; cone.radial_segments = 4
	mi.mesh = cone
	mi.material_override = pink
	mi.rotation = Vector3(PI, PI / 4, 0)
	mi.position.y = -0.04
	h.add_child(mi)
	h.rotation.y = PI / 2
	h.visible = false
	return h


# ---------------- the Paths view (kitten-paths' dotted routes) ----------------
func _dots(coat: Dictionary) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	var s := SphereMesh.new()
	s.radius = 0.009; s.height = 0.018; s.radial_segments = 8; s.rings = 4
	var mat := _mat(Color(coat.fur).darkened(0.15))
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	s.material = mat
	mm.mesh = s
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.visible = show_paths
	kitten_root.add_child(mmi)
	return mmi


func _draw_path(k: Dictionary) -> void:
	"""Dots along the way the kitten means to go, on the heights it believes."""
	var mm: MultiMesh = k.dots.multimesh
	var pts: Array = []
	if not k.path.is_empty():
		pts.append(Vector3(k.x, k.y, k.z))
		var z: float = k.z
		for t in k.path:
			var h = k.known.get(t)
			if h != null:
				if h <= VOID: break
				z = h
			var c := stand(t)
			pts.append(Vector3(c.x, c.y, z))
	var at: Array = []
	for i in range(1, pts.size()):
		var a: Vector3 = pts[i - 1]
		var b: Vector3 = pts[i]
		var n := int(Vector2(b.x - a.x, b.y - a.y).length() / 45.0)
		for j in n: at.append(a.lerp(b, float(j) / maxf(1.0, n)))
		if at.size() > 300: break
	mm.instance_count = at.size()
	for i in at.size():
		mm.set_instance_transform(i, Transform3D(Basis(), Geo.m2g(at[i] + Vector3(0, 0, 12))))


func _toggle_paths() -> void:
	show_paths = not show_paths
	ui_paths.text = "Paths: on" if show_paths else "Paths: off"
	for k in kittens: k.dots.visible = show_paths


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
	for k in kittens:
		k.rig.root.queue_free()
		k.dots.queue_free()
	kittens.clear()
	running = false; ended = false; spawned = 0; t_spawn = 0.0; t_run = 0.0; home = 0; lost = 0; t_eat = -1.0; lost_why = []
	_status()


func _finish_run() -> void:
	var won_now := home >= int(L.need)
	banner.visible = true
	if won_now:
		banner_title.text = "You built it all!" if li == levels.size() - 1 else "Level done"
		banner_text.text = "%d of %d kittens made it to the bowl and ate." % [home, L.count]
		banner_button.text = "Next level" if li < levels.size() - 1 else "Play again"
	else:
		banner_title.text = "Not quite"
		banner_text.text = ("No kitten could reach the bowl" if home == 0 else "%d made it to the bowl" % home) + \
			", and %d need to. Your build is still there: change it and send the kittens again." % L.need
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
			"kittens": kittens.size(), "spawned": spawned, "eating": t_eat >= 0.0,
			"cam": [m.camera_rig.dist, m.camera_rig.yaw, m.camera_rig.pitch, m.camera_rig.target.x, m.camera_rig.target.z],
			"tool": m.tool, "phone": touch.touched, "flowed": touch.flowed, "toolbar_h": m.ui._bar.size.y,
			"view": get_viewport().get_visible_rect().size}))
	var level := JavaScriptBridge.create_callback(func(args): load_level(int(args[0]) - 1))
	var start := JavaScriptBridge.create_callback(func(_args): go())
	var pause := JavaScriptBridge.create_callback(func(args): hold = bool(args[0]))
	var rect := JavaScriptBridge.create_callback(func(args):
		var c: Control = null
		var what := String(args[0])
		if what == "keys": c = touch.pad_button
		elif what.begins_with("pad:"):
			for b in touch.pad.get_child(0).get_children(): if b.text == what.substr(4): c = b
		elif what.begins_with("tool:"): c = m.ui.tool_buttons.get(what.substr(5))
		var r := c.get_global_rect() if c != null and c.is_visible_in_tree() else Rect2()
		win.pipsOut = JSON.stringify([r.position.x, r.position.y, r.size.x, r.size.y]))
	_js_callbacks = [screen, state, level, start, pause, rect]
	win.pipsRect = rect
	win.pipsScreen = screen
	win.pipsState = state
	win.pipsLevel = level
	win.pipsGo = start
	win.pipsHold = pause


# ---------------- interface ----------------
func _status() -> void:
	if ui_status == null or L.is_empty(): return
	ui_status.text = "At the bowl %d of %d   Need %d   Lost %d" % [home, L.count, L.need, lost]


func _toggle_fast() -> void:
	fast = not fast
	ui_fast.text = "Fast: on" if fast else "Fast"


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
	ui_panel = panel
	panel.anchor_left = 0.0; panel.anchor_top = 1.0; panel.anchor_bottom = 1.0
	panel.offset_left = 12; panel.offset_bottom = -44; panel.offset_top = -200; panel.offset_right = 660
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
	ui_hint.custom_minimum_size = Vector2(620, 0)
	ui_hint.add_theme_color_override("font_color", Color("eaf2f7"))
	box.add_child(ui_hint)
	var row := HFlowContainer.new()             # wraps on a narrow screen
	row.add_theme_constant_override("h_separation", 8)
	row.add_theme_constant_override("v_separation", 6)
	box.add_child(row)
	row.add_child(_button("Back", func(): load_level(li - 1)))
	ui_go = _button("Again", go)
	ui_go.tooltip_text = "Send the kittens again (your build stays)"
	row.add_child(ui_go)
	ui_fast = _button("Fast", _toggle_fast)
	row.add_child(ui_fast)
	ui_paths = _button("Paths: on", _toggle_paths)
	ui_paths.tooltip_text = "Show the way each kitten means to go"
	row.add_child(ui_paths)
	row.add_child(_button("Reset level", func(): load_level(li)))
	row.add_child(_button("Next", func(): load_level(li + 1)))
	ui_status = Label.new()
	ui_status.add_theme_color_override("font_color", Color("eaf2f7"))
	row.add_child(ui_status)
	touch = load("res://pips/touch.gd").new(m, self)
	add_child(touch)
	touch.make_pad(layer, row)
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
