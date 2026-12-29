extends RefCounted
## Pips (spike): each level played through Napkin's own tools where a scripted pointer can do it, then the kittens
## run; a level counts when enough eat at the bowl. An untouched level is lost. Run with
## `-- --pips --pipstest --port=<a worker> --shots=<dir>` (probes/pips/freecad_web_in_node.cjs is such a worker).

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m
var p
var passed := 0
var failed := 0


func run() -> void:
	p = m.get_node_or_null("Pips")
	if p == null:
		push_error("PIPSTEST failed: Pips failed to load (in a fresh worktree, run Godot --headless --path viewport --import first)")
		harness.get_tree().quit(1)
		return
	await harness._frames(5)
	p.watch = _touching
	if OS.get_environment("PIPS_REPLAY") != "":
		await _replay(JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("PIPS_REPLAY"))))
		print("PIPSTEST replayed")
		harness.get_tree().quit(0)
		return
	var only := OS.get_environment("PIPS_MOVES_ONLY")       # "crowds", "plays", "snaps" or "h913": just those (crowds brings the plays); "no": just the levels; else the moves
	if only == "h913":
		await _h913_bugs()
		_solid_check()
		print("PIPSTEST %d passed, %d failed" % [passed, failed])
		harness.get_tree().quit(1 if failed else 0)
		return
	if only in ["", "snaps"]: await _snaps()
	if only == "snaps":
		print("PIPSTEST %d passed, %d failed" % [passed, failed])
		harness.get_tree().quit(1 if failed else 0)
		return
	if not only in ["crowds", "plays", "no"]: await _moves()
	if not only in ["no", "1"]:
		p.set_physics_process(false)      # these step the game themselves; its own clock beside that ran away on a busy computer
		if only != "plays": await _crowds()
		for q in PLAYED:
			await _replay(q[1])
			_check(p.won() and p.home == p.GOAL_KITTENS, "four kittens get to the bowl and win: %s (home %d, lost %d, ended %s)" % [q[0], p.home, p.lost, p.ended])
		p.set_physics_process(true)
	if not only in ["", "no"]:
		_solid_check()
		print("PIPSTEST %d passed, %d failed" % [passed, failed])
		harness.get_tree().quit(1 if failed else 0)
		return
	if OS.get_environment("PIPS_ONLY") == "":
		await _level(0, "untouched level keeps dropping without ending", false, func(): pass)
	await _level(0, "pull the drawn rectangle up", true, func():
		await _pull(Vector3(1400, 700, 0), Vector3(1400, 700, 80), "50"))
	await _level(1, "draw a bridge and pull it up", true, func():
		await harness._rect(Vector3(1100, 1000, 0), Vector3(1700, 1400, 0), "600,400")
		# Napkin's picking ray (inference.gd, 100 m long) misses some drawings at some pixels (seen 2026-12-27 at
		# (1400, 1200) here): try another spot on the rectangle, as a player would
		for at in [Vector3(1400, 1200, 0), Vector3(1300, 1150, 0), Vector3(1500, 1280, 0)]:
			var before := m.doc.ops.size()
			await _pull(at, at + Vector3(0, 0, 80), "50")
			if m.doc.ops.size() > before: break)
	await _level(2, "push/pull the plank's end", true, func():
		await harness._view(Vector3(1500, 750, 25), 50, -12, 1.3)
		await _pull(Vector3(1500, 700, 25), Vector3(1650, 700, 25), "300"))
	await _level(3, "move the plank across the gap", true, func():
		await _tool("move")
		await harness._drag_to(Vector3(1800, 1400, 50), 10); await harness._press()
		await harness._drag_to(Vector3(1300, 900, 50), 10)
		await harness._type("-800,-600,0\n"))
	await _level(4, "rotate the board into a ramp (as an op)", true, func():
		m.doc.add_op("rotate", {"targets": [_board()], "centre": [1600, 750, 300], "axis": [0, 1, 0], "angle": -120.0}))
	await _level(5, "copy the plank", true, func():
		await _tool("move")
		await harness._drag_to(Vector3(1000, 750, 50), 10); await harness._press()
		await harness._key(KEY_ALT)
		await harness._drag_to(Vector3(2000, 750, 50), 10)
		await harness._type("1000\n"))
	await _level(6, "array stairs: copy one step, then x5", true, func():
		await _tool("move")
		await harness._drag_to(Vector3(1100, 750, 50), 10); await harness._press()
		await harness._key(KEY_ALT)
		await harness._drag_to(Vector3(1300, 750, 100), 10)
		await harness._type("200,0,50\n")
		await harness._frames(3)
		await harness._type("x5\n"))
	# Right answers built straight from geometry, a few ways each: with a way there, every kitten must eat
	# (William, 2026-12-27: his bridge was right and the kittens shoved each other off it).
	if OS.get_environment("PIPS_TOOLS_ONLY") == "":
		solving = true
		var just := OS.get_environment("PIPS_SOLVE")         # some levels only, with repeats: "8,8,7"
		var todo: Array = SOLUTIONS if just == "" else []
		for n in just.split(",", false): todo += SOLUTIONS.filter(func(x): return x[0] == int(n) - 1)
		for sol in todo:
			await _solved(sol[0], sol[1], sol[2])
	_solid_check()
	print("PIPSTEST %d passed, %d failed" % [passed, failed])
	harness.get_tree().quit(1 if failed else 0)


# [level index, what's built, [[x0, x1, y0, y1, z0, z1] boards... or "ramp"]]
const SOLUTIONS := [
	[0, "the drawn rectangle, pulled up", [[1200, 1600, 400, 1000, 0, 50]]],
	[0, "a bridge one tile wide", [[1200, 1600, 600, 800, 0, 50]]],
	[0, "a narrow bridge off the tiles' middles", [[1180, 1620, 520, 680, 0, 50]]],
	[0, "a bridge along the yard's edge", [[1150, 1650, 0, 400, 0, 50]]],
	[0, "a bridge only 120 wide", [[1180, 1620, 640, 760, 0, 50]]],
	[1, "a narrow bridge between rows", [[1150, 1650, 730, 880, 0, 50]]],
	[1, "a wide bridge in the middle", [[1100, 1700, 1000, 1400, 0, 50]]],
	[1, "a bridge one tile wide by the drop", [[1150, 1650, 200, 400, 0, 50]]],
	[1, "a bridge along the far edge", [[1150, 1650, 1600, 1800, 0, 50]]],
	[2, "the plank pulled out to the grass", [[1500, 1800, 500, 1000, 0, 50]]],
	[2, "a narrow board beside the plank", [[1200, 1850, 300, 480, 0, 50]]],
	[3, "the plank moved across the gap", [[1000, 1800, 800, 1200, 0, 50]]],
	[3, "a plank across a corner of the gap", [[1100, 1900, 1400, 1800, 0, 50]]],
	[4, "the board turned into a ramp", ["ramp"]],
	[4, "steps up the terrace at the edge", [[1200, 1400, 0, 400, 0, 100], [1400, 1600, 0, 400, 0, 200]]],
	[5, "a copy of the plank on the second gap", [[1800, 2200, 500, 1000, 0, 50]]],
	[5, "a narrow board on the second gap away from the first", [[1750, 2250, 100, 300, 0, 50]]],
	[6, "the array of treads", [[1200, 1400, 500, 1000, 50, 100], [1400, 1600, 500, 1000, 100, 150],
		[1600, 1800, 500, 1000, 150, 200], [1800, 2000, 500, 1000, 200, 250], [2000, 2200, 500, 1000, 250, 300]]],
	[6, "solid steps 100 high at the edge", [[1600, 1800, 0, 400, 0, 100], [1800, 2000, 0, 400, 0, 200],
		[2000, 2200, 0, 400, 0, 300]]],
	[7, "a bridge, then steps", [[950, 1450, 600, 1000, 0, 50], [1600, 1800, 1000, 1400, 0, 100],
		[1800, 2000, 1000, 1400, 0, 200], [2000, 2200, 1000, 1400, 0, 300]]],
	[7, "a narrow bridge by the drop, steps by the far edge", [[950, 1450, 0, 200, 0, 50],
		[1600, 1800, 1400, 1800, 0, 100], [1800, 2000, 1400, 1800, 0, 200], [2000, 2200, 1400, 1800, 0, 300]]],
]
var _sol_n := 0


func _solved(i: int, name: String, boards: Array) -> void:
	await _level(i, "solved: " + name, true, func():
		for b in boards:
			if b is String:
				m.doc.add_op("rotate", {"targets": [_board()], "centre": [1600, 750, 300], "axis": [0, 1, 0], "angle": -120.0})
				continue
			_sol_n += 1
			var r: Dictionary = m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [b[0], b[2], b[4]]}, "size": [b[1] - b[0], b[3] - b[2]]}, false)
			m.doc.add_op("new_board", {"target": {"rect": r.id}, "distance": b[5] - b[4], "body": m.doc.next_id("b")}, false)
		m.doc.sync()
		await harness._wait_until(func(): return not m.doc.busy(), 20000, "the solution's boards are built", name), true)


func _check(ok: bool, what: String) -> void:
	if ok: passed += 1
	else: failed += 1
	print("PIPS %s moves: %s" % ["ok" if ok else "FAIL", what])


var deep := 0.0               # the most any two kittens have been inside each other (mm), and how long over 15 mm
var deep_for := 0.0
var solving := false
var longest := 0.0
var deep_what := ""


func _drawn(radius: float) -> float:
	return 78.0 if radius == p.head_r else radius


func _touching() -> void:
	"""Every step: how far inside each other any two kittens are."""
	longest = maxf(longest, p.t_run)
	for i in p.kittens.size():
		var a: Dictionary = p.kittens[i]
		if not p._solid(a): continue
		for j in range(i + 1, p.kittens.size()):
			var b: Dictionary = p.kittens[j]
			if not p._solid(b) or absf(a.z - b.z) > p.TALL: continue
			for x in p._balls(a):
				for y in p._balls(b):
					var over: float = _drawn(x[1]) + _drawn(y[1]) - x[0].distance_to(y[0])      # as big as it's drawn, not as the game takes it
					if over > 20.0: deep_for += 1.0 / 60.0
					if over > deep: deep = over; deep_what = ", ".join([a, b].map(func(k): return "%d %s %s %.2f from %s to %s z %.0f-%.0f lined %.1f" % [k.i, k.st, k.kind, k.u, Vector2(k.from.x, k.from.y).round(), Vector2(k.to.x, k.to.y).round(), k.z0, k.z1, k.lined])) + " after %.0f s" % p.t_run


func _solid_check() -> void:
	print("   the longest run after the last kitten: %.0f s" % longest)
	_check(deep < 40.0 and deep_for < 2.0, "kittens don't pass through each other: at most %.0f mm, %.1f s over 20 mm (%s)" % [deep, deep_for, deep_what])


func _yard(ground: Array, cols: int) -> void:
	"""A yard of its own for the moves and continuous-stream tests."""
	p.levels = p.levels.slice(0, 8)
	p.levels.append({"name": "Moves", "cols": cols, "rows": 3, "ent": [1, 1], "exit": [cols - 2, 1],
		"ground": ground, "wood": [], "hint": ""})
	p.load_level(8)
	for n in 600:
		if p._opening == "": break
		await harness._frames(1)
	await harness._frames(5)


func _moves() -> void:
	"""William, 2026-12-27 & 2026-12-28: they walk while the way has a gap, trot once it's whole, gallop near the bowl
	(and earlier with each kitten after the first); bound up a small height, catch the top of a bigger one and scramble
	up; at one too big they sit, look at the player and meow."""
	var cam := m.cam
	await _yard([[0, 0, 5, 3, 0], [5, 0, 8, 3, 100], [8, 0, 18, 3, 270]], 18)
	await harness._view(Vector3(1350, 300, 200), -8, -10, 1.7)
	var seen := {}
	var clips := {}
	var shot := {}
	var lean := {"bound": 0.0, "climb": 0.0}      # how far the clip lifts the hips / tips the body up
	for n in 1500:
		await harness.get_tree().physics_frame
		if p.kittens.is_empty(): continue
		var k: Dictionary = p.kittens[0]
		if k.st in ["gather", "eat"]: break
		if k.st == "move":
			seen[k.kind] = true
			var c: String = k.rig.kitten._clip
			clips[c] = maxf(clips.get(c, 0.0), k.v)
			var sk: Skeleton3D = k.rig.kitten._skel
			var hips := sk.find_bone("Hips")
			if k.kind == "bound": lean.bound = maxf(lean.bound, sk.get_bone_pose_position(hips).y - 0.66)
			if k.kind == "climb": lean.climb = maxf(lean.climb, -rad_to_deg(sk.get_bone_pose_rotation(hips).get_euler().x))
			for w in [["bound", 0.4], ["climb", 0.24], ["climb", 0.45], ["climb", 0.72]]:
				if k.kind == w[0] and k.u >= w[1] and not shot.has(w): shot[w] = true; await harness._shot("pips_%s_%d" % [w[0], w[1] * 100])
			if k.kind == "walk" and not shot.has(c) and k.v > 200.0: shot[c] = true; await harness._shot("pips_" + c.get_file())
	_check(seen.has("bound"), "a 100 mm step is bounded up")
	_check(lean.bound > 0.3, "it leaps (hips up %.2f)" % lean.bound)
	_check(lean.climb > 50.0, "it hangs from the edge (tipped up %.0f degrees)" % lean.climb)
	_check(seen.has("climb"), "a 170 mm step is caught and scrambled up")
	_check(clips.has("moves/Trot") and clips.has("moves/Gallop"), "a whole way: trots, then gallops (%s)" % [clips])
	for n in 900:
		if p.home >= 1: break
		await harness.get_tree().physics_frame
	_check(p.home >= 1, "it got to the bowl")
	await _yard([[0, 0, 6, 3, 0], [6, 0, 12, 3, 260]], 12)
	await harness._view(Vector3(1000, 300, 100), -30, -20, 1.6)
	var fastest := 0.0
	var sat := false
	for n in 900:
		await harness.get_tree().physics_frame
		if p.kittens.is_empty(): continue
		var k: Dictionary = p.kittens[0]
		if k.st == "move" and k.kind == "walk": fastest = maxf(fastest, k.v)
		if k.st == "blocked" and k.t > 1.0:
			sat = true
			break
	_check(fastest > 100.0 and fastest <= p.WALK + 1.0, "no whole way: it walks (%.0f mm/s)" % fastest)
	_check(sat, "a 260 mm wall: it sits")
	if sat:
		await harness._shot("pips_too_tall")
		var k: Dictionary = p.kittens[0]
		var skel: Skeleton3D = k.rig.kitten._skel
		var head: Transform3D = skel.global_transform * skel.get_bone_global_pose(skel.find_bone("Head"))
		var facing := head.basis.z.normalized().dot((cam.global_position - head.origin).normalized())
		_check(facing > 0.8, "it looks at the player (%.2f)" % facing)
		_check(k.said, "it meows")
	# a gap it can't get over: once it has waited, it leaps, and its meow falls away with it
	await _yard([[0, 0, 5, 3, 0], [7, 0, 12, 3, 0]], 12)
	await harness._view(Vector3(1150, 300, 0), -25, -18, 2.0)
	p.sim(14.0)
	var high := 0.0
	var out := 0.0
	var pitch: Array = []
	var shots := {}
	p.watch = func():      # on every step, playing or not: the sound runs in real time, and is over sooner than the fall on a busy computer
		_touching()
		for f in p.kittens:
			if f.i == 0 and f.leapt and f.wail != null: pitch.append([f.t, f.wail.pitch_scale / f.base, f.wail.volume_db])
	for n in 1500:
		await harness.get_tree().physics_frame
		var first_arr: Array = p.kittens.filter(func(x): return x.i == 0)
		if first_arr.is_empty(): break
		var k: Dictionary = first_arr[0]
		if k.st == "teeter" and k.t > 0.4 and not shots.has("w"): shots["w"] = true; await harness._shot("pips_leap_0")
		if k.leapt:
			high = maxf(high, k.z); out = maxf(out, k.x)
			for w in [0.12, 0.3, 0.5, 0.8]:
				if k.t >= w and not shots.has(w): shots[w] = true; await harness._shot("pips_leap_%d" % (w * 100))
	p.watch = _touching
	_check(high > 100.0 and out > 1150.0 and out < 1400.0, "it leaps at a gap and falls short (up %.0f, out to %.0f of 1400)" % [high, out])
	_check(p.lost >= 1, "it's lost")
	for i in range(0, pitch.size(), 8): print("   meow at %.2f s: pitch %.2f, %.1f dB" % pitch[i])
	_check(pitch.size() > 20 and pitch[-1][1] < 0.6 and pitch[-1][2] < -3.0, "its meow drops and fades as it falls away")
	await _continuous()
	await _h913_bugs()
	p.levels = p.levels.slice(0, 8)


func _continuous() -> void:
	"""H912: continuous drops, faster after the first arrives, galloping earlier each time, 0/4..4/4 above the dish,
	no bottom strip, 5-minute yard cap, and failure modes."""
	var doc := m.doc
	p.set_physics_process(false)
	# A finger reaches an open menu (William, 2026-12-29: Copy couldn't be tapped on a phone)
	var root := m.get_tree().root
	var embedded := root.gui_embed_subwindows
	root.gui_embed_subwindows = true                      # as a page has them
	m.ui.open_variant_menu("move")
	await harness._frames(3)
	var heard := Input.emulate_mouse_from_touch
	m.ui._variant_menu.hide()
	await harness._frames(3)
	_check(heard and not Input.emulate_mouse_from_touch, "an open menu hears a finger, and only while it's open")
	root.gui_embed_subwindows = embedded

	# 1. Count 0/4 -> 4/4, level done banner, faster drops after first arrival, second kitten gallops earlier than first
	await _yard([[0, 0, 18, 3, 0]], 18)
	await harness._view(Vector3(1800, 300, 0), -18, -32, 3.0)
	_check(p.get("ui_panel") == null, "the bottom level strip is gone")
	_check(p.bowl_label != null and p.bowl_label.text == "0/4", "bowl starts at 0/4 (%s)" % [p.bowl_label.text if p.bowl_label else "null"])
	var labels_seen: Array = [p.bowl_label.text]
	var gallop_at := {}       # kitten i -> [path.size(), x] when it first gallops
	var spawn_at := {}        # kitten i -> t_run when it spawned
	var last_spawned := 0
	var lost_one := -1
	var t := 0.0
	while t < 60.0 and not p.ended:
		p.step(1.0 / 60.0)
		t += 1.0 / 60.0
		if p.spawned > last_spawned:
			for i in range(last_spawned, p.spawned): spawn_at[i] = t
			last_spawned = p.spawned
		if p.bowl_label.text != labels_seen.back(): labels_seen.append(p.bowl_label.text)
		if p.home == 1 and lost_one < 0:                  # one of those on their way is lost: one more drops in for it
			var coming: Array = p.kittens.filter(p._will_arrive)
			if p.spawned == 4 and coming.size() == 3:
				lost_one = coming.back().i
				p._lose(coming.back(), "poof")
		for k in p.kittens:
			if k.st == "move" and k.kind == "walk" and not gallop_at.has(k.i) and p._pace(k) == p.GALLOP:
				gallop_at[k.i] = [k.path.size(), k.x]
	_check(lost_one >= 0 and p.spawned == 5, "only as many drop as are needed: four, and one for the one that was lost (%d dropped, lost %d)" % [p.spawned, lost_one])
	_check(labels_seen == ["0/4", "1/4", "2/4", "3/4", "4/4"], "bowl count goes 0/4 to 4/4 (%s)" % [labels_seen])
	_check(p.won() and p.ended and p.banner.visible and p.banner_button.text in ["Next level", "Play again"], "at 4/4 they eat and the Level done banner appears")
	_check(gallop_at.has(0) and gallop_at.has(1) and gallop_at[1][1] < gallop_at[0][1] - 300.0 and gallop_at[1][0] > gallop_at[0][0],
		"the second kitten starts to gallop earlier than the first (1st: %s, 2nd: %s)" % [gallop_at.get(0), gallop_at.get(1)])
	_check(gallop_at.has(2) and gallop_at[2][1] < gallop_at[1][1] - 200.0,
		"the third kitten starts to gallop earlier than the second (2nd: %s, 3rd: %s)" % [gallop_at.get(1), gallop_at.get(2)])
	var slow_gap: float = spawn_at.get(1, 0.0) - spawn_at.get(0, 0.0)
	var fast_gap: float = spawn_at.get(3, 0.0) - spawn_at.get(2, 0.0)
	_check(slow_gap >= p.SPAWN_SLOW - 0.5 and fast_gap <= p.SPAWN_FAST + 1.0 and fast_gap < slow_gap * 0.5,
		"dropping starts slow (%.1f s) and speeds up after first arrival (%.1f s)" % [slow_gap, fast_gap])

	# 2. 5 minutes with no way across: dropping keeps going, never ends, yard stays at/under MAX_IN_YARD
	await _yard([[0, 0, 5, 3, 0], [7, 0, 12, 3, 0]], 12)
	var max_yard := 0
	for i in 300 * 60:
		p.step(1.0 / 60.0)
		max_yard = maxi(max_yard, p.kittens.size())
	_check(not p.ended and not p.won() and not p.banner.visible, "5 minutes with no way: never ends or shows Not quite")
	_check(max_yard <= p.MAX_IN_YARD and p.kittens.size() > 0, "5 minutes with no way: yard stays within limit (%d <= %d, live %d)" % [max_yard, p.MAX_IN_YARD, p.kittens.size()])
	_check(p.spawned >= 30 and p.lost >= 25 and p.bowl_label.text == "0/4", "5 minutes with no way: kittens keep dropping (%d spawned, %d lost, label %s)" % [p.spawned, p.lost, p.bowl_label.text])

	# 3. Broken way slows dropping back down, repaired way speeds it up again
	await _yard([[0, 0, 5, 3, 0], [7, 0, 12, 3, 0]], 12)
	var br: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [1000, 100, 0]}, "size": [400, 400]}, false)
	var bb: Dictionary = doc.add_op("new_board", {"target": {"rect": br.id}, "distance": 50.0, "body": doc.next_id("b")}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 20000, "bridge built", "broken-way")
	await harness._frames(2); await harness.get_tree().physics_frame
	p.sense()
	for i in 25 * 60:
		p.step(1.0 / 60.0)
		if p.home >= 1: break
	var fast_when_open: bool = p._spawn_every() == p.SPAWN_FAST
	doc.add_op("delete", {"targets": [bb.body]})
	await harness._wait_until(func(): return not doc.busy(), 20000, "bridge deleted", "broken-way")
	await harness._frames(2); await harness.get_tree().physics_frame
	p.sense()
	var slow_when_broken: bool = p._spawn_every() == p.SPAWN_SLOW
	_check(fast_when_open and slow_when_broken, "breaking the way after a success slows dropping back down")

	# 4. Last kitten arriving while another falls, and four arriving at once
	await _yard([[0, 0, 12, 3, 0]], 12)
	p.sense()
	for i in 5: p._spawn()
	var bowl_c: Vector3 = p.centre(p.goal())
	for i in 4:
		var k: Dictionary = p.kittens[i]
		var a := i * TAU / 4.0
		k.x = bowl_c.x + cos(a) * p.BOWL_R; k.y = bowl_c.y + sin(a) * p.BOWL_R; k.z = 0.0
		k.to_bowl = true; k.st = "move"; k.kind = "walk"; k.leg = 1
	# fifth kitten is mid-fall
	var faller: Dictionary = p.kittens[4]
	faller.x = 200.0; faller.y = 300.0; faller.z = -500.0; faller.top = 0.0; faller.st = "fall"; faller.leapt = true
	for i in 4: p._arrive(p.kittens[i])
	p.step(1.0 / 60.0)
	_check(p.home == 4 and p.bowl_label.text == "4/4" and p.t_eat >= 0.0 and faller.st == "fall",
		"four arriving at once start dinner while a falling kitten keeps falling (home %d, t_eat %.2f, faller %s)" % [p.home, p.t_eat, faller.st])
	p.sim(p.EAT_FOR + 0.5)
	_check(p.won() and p.banner.visible, "banner appears after four arrive while another falls")

	# 5. Board under a kitten taken away while it eats: kitten drops down and banner still appears
	await _yard([[0, 0, 10, 3, 0]], 10)
	var pr: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [1400, 0, 0]}, "size": [600, 600]}, false)
	var pb: Dictionary = doc.add_op("new_board", {"target": {"rect": pr.id}, "distance": 160.0, "body": doc.next_id("b")}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 20000, "platform built", "eat-drop")
	await harness._frames(2); await harness.get_tree().physics_frame
	p.sense()
	for i in 4: p._spawn()
	var bc: Vector3 = p.centre(p.goal())
	for i in 4:
		var k: Dictionary = p.kittens[i]
		var a := i * TAU / 4.0
		k.x = bc.x + cos(a) * p.BOWL_R; k.y = bc.y + sin(a) * p.BOWL_R; k.z = 160.0
		k.to_bowl = true; p._arrive(k)
	p.step(1.0 / 60.0)     # starts dinner (t_eat = EAT_FOR)
	doc.add_op("delete", {"targets": [pb.body]})
	await harness._wait_until(func(): return not doc.busy(), 20000, "platform deleted", "eat-drop")
	await harness._frames(2); await harness.get_tree().physics_frame
	p.sim(0.6)
	var settled: bool = p.kittens.all(func(k): return k.z < 50.0)
	p.sim(p.EAT_FOR + 0.5)
	_check(settled and p.won() and p.banner.visible, "board removed while eating: kittens drop off it and banner still comes (settled %s, won %s)" % [settled, p.won()])

	# 6. Level switched while kittens are in the air: clears cleanly and silences wailers
	await _yard([[0, 0, 5, 3, 0], [7, 0, 12, 3, 0]], 12)
	p.sim(2.0)
	p.load_level(0)
	for n in 600:
		if p._opening == "": break
		await harness._frames(1)
	await harness._frames(5)
	var silent: bool = p.wailers.all(func(w): return not w.playing)
	_check(p.kittens.is_empty() and p.home == 0 and p.bowl_label.text == "0/4" and silent,
		"level switch mid-air clears kittens, resets bowl to 0/4 and silences wailers")
	# Check bowl label visible from four sides on level 1
	await harness._shot("pips_L1_computer")
	for yaw in [-18, 72, 162, -108]:
		await harness._view(p.centre(p.goal()), yaw, -32, 2.2)
		await harness._frames(2)
	_check(p.bowl_label.visible and p.bowl_label.billboard == BaseMaterial3D.BILLBOARD_ENABLED, "bowl count billboards to face every side")
	p.set_physics_process(true)


## William's own play, 2026-12-27, from his feedback bundles.
const PLAYED := [
	["a plank that stops 97 mm short (\"glitch for the siamese cat\")", {"level": 2, "end": 65.0, "ops": [
		[7.7, {"type": "resize_stock", "distance": 203.0, "target": {"face": {"body": "b3", "normal": [1.0, 0.0, 0.0], "point": [1500.0, 649.833, 28.135]}}}],
		[30.9, {"type": "resize_stock", "distance": -28.0, "target": {"face": {"body": "b3", "normal": [1.0, 0.0, 0.0], "point": [1703.0, 601.61, 21.072]}}}],
		[32.6, {"type": "resize_stock", "distance": 82.0, "target": {"face": {"body": "b3", "normal": [1.0, 0.0, 0.0], "point": [1675.0, 588.341, 28.037]}}}]]}],
	["stairs put up over waiting kittens, higher than the terrace (\"cats seem stuck here\")", {"level": 6, "end": 85.0, "ops": [
		[29.9, {"type": "move", "copy": true, "count": 8, "divide": false, "selection": false, "targets": ["b3"], "vector": [151.747314453125, 0.0, 51.9215698242188]}]]}]]


func _replay(r: Dictionary) -> void:
	"""What someone built in a level, at the times they built it ({level, end, ops: [[seconds, op]]}, out of a feedback
	bundle), and what each kitten did meanwhile."""
	p.load_level(int(r.level))
	for n in 600:
		if p._opening == "": break
		await harness._frames(1)
	await harness._frames(5)
	await harness._view(Vector3(p.L.cols * 100.0, p.L.rows * 100.0, 0), -12, -30, maxf(p.L.cols, p.L.rows) * 0.16 + 0.7)
	var ops: Array = r.ops.duplicate(true)
	var t := 0.0
	var said := {}
	var still := {}
	while t < r.end and not p.ended:
		while not ops.is_empty() and ops[0][0] <= t:
			var op: Dictionary = ops.pop_front()[1]
			var type: String = op.type
			for key in ["type", "id", "new_ids"]: op.erase(key)          # this window gives its own
			if type == "delete": op["targets"] = m.pres.body_tris.keys().filter(func(b): return not b in p.ground_ids)
			if m.doc.add_op(type, op).is_empty(): print("REPLAY refused: ", type); return
			print("REPLAY %.1f %s" % [t, type])
			await harness._wait_confirm()
			await harness._frames(3)
			await harness.get_tree().physics_frame
			await harness._shot("pips_replay_%d" % int(t))
		for n in 6: p.step(1.0 / 60.0)
		t += 0.1
		await harness._frames(1)
		for k in p.kittens:
			var now := "%s%s" % [k.st, " " + k.kind if k.st in ["move", "line"] else ""]
			if said.get(k.i) != now: said[k.i] = now; print("REPLAY %.1f kitten %d %s: %s at %s z %.0f tile %s" % [t, k.i, k.coat.coat, now, Vector2(k.x, k.y).round(), k.z, k.tile])
			var was: Array = still.get(k.i, [Vector2.INF, t])
			if was[0].distance_to(Vector2(k.x, k.y)) > 25.0 or k.st in ["gather", "eat"]: still[k.i] = [Vector2(k.x, k.y), t]
			elif int((t - was[1]) * 10.0) == 30:
				print("REPLAY %.1f   STILL kitten %d %s %s u %.2f stuck %.1f jam %d held %s at %s z %.0f tile %s height %.0f to %s path %s" % [t, k.i, k.st, k.kind, k.u, k.stuck, k.jam, k.held, Vector2(k.x, k.y).round(), k.z, k.tile, p.heights.get(k.tile, -1), Vector2(k.to.x, k.to.y).round(), k.path.slice(0, 5)])
				await harness._shot("pips_still_%d_%d" % [int(t), k.i])
	print("REPLAY end home %d lost %d ended %s %s" % [p.home, p.lost, p.ended, p.lost_why])


func _crowds() -> void:
	"""William, 2026-12-27: kittens don't phase through each other. Crowds watched on every step."""
	var cam := m.cam
	for yard in [["corridor", [[0, 0, 4, 3, 0], [4, 1, 8, 2, 0], [8, 0, 13, 3, 0]], 13, Vector3(1700, 300, 0)],
			["stairs", [[0, 0, 4, 3, 0], [4, 0, 6, 3, 100], [6, 0, 8, 3, 270], [8, 0, 13, 3, 270]], 13, Vector3(1500, 300, 150)],
			["gap", [[0, 0, 5, 3, 0], [7, 0, 12, 3, 0]], 12, Vector3(800, 300, 0)]]:
		await _yard(yard[1], yard[2])
		await harness._view(yard[3], -30, -38, 2.4)
		var looked := 0
		var leapt := {}
		var t := 0.0
		var shot := 0
		while t < 75.0 and not p.ended and not (yard[0] == "gap" and p.lost >= 5):
			for n in 5:
				p.step(1.0 / 60.0)
				t += 1.0 / 60.0
			await harness._frames(1)
			for k in p.kittens:
				if k.leapt and not leapt.has(k.i): leapt[k.i] = true
				if k.st == "teeter" and k.t > 1.1 and k.t < 1.45 and not leapt.has(-1 - k.i):
					leapt[-1 - k.i] = true
					var skel: Skeleton3D = k.rig.kitten._skel
					var head: Transform3D = skel.global_transform * skel.get_bone_global_pose(skel.find_bone("Head"))
					if head.basis.z.normalized().dot((cam.global_position - head.origin).normalized()) > 0.75: looked += 1
					else: print("   kitten %d didn't look: turned %.2f, wants %.2f, player at %.2f, edge %.2f, at %s, inside %.0f" % [k.i, k.vyaw, k.yaw, p._yaw_to_player(k), k.face, Vector2(k.x, k.y), p._inside(k, Vector2(k.x, k.y), k.vyaw)]); await harness._shot("pips_crowd_nolook")
					if looked == 1: await harness._shot("pips_crowd_plea")
			if t > 6.0 + shot * 5.0 and shot < 8: await harness._shot("pips_crowd_%s_%d" % [yard[0], shot]); shot += 1
		print("   %s: %.0f s, home %d lost %d; deepest %.0f mm, %.1f s over 20 mm (%s)" % [yard[0], t, p.home, p.lost, deep, deep_for, deep_what])
		if yard[0] == "gap":
			_check(p.lost >= 4 and looked >= p.lost and not p.ended and p.kittens.size() <= p.MAX_IN_YARD,
				"each looks at the player before its last leap (%d of %d, live %d)" % [looked, p.lost, p.kittens.size()])
		else: _check(p.won() and p.home == p.GOAL_KITTENS and p.lost == 0, "four kittens get to the bowl cleanly: %s" % yard[0])
	p.levels = p.levels.slice(0, 8)


func _tool(id: String) -> void:
	m.set_tool(id)
	await harness._frames(2)


func _pull(at_m: Vector3, toward_m: Vector3, dist_txt: String) -> void:
	await _tool("push")
	await harness._drag_to(at_m, 10); await harness._press()
	await harness._drag_to(toward_m, 10)
	await harness._type(dist_txt + "\n")


func _snaps() -> void:
	"""A pull that ends on the ground stays (William, 2026-12-28: "you can't pull and snap to the landforms")."""
	# [level index, the pulled end's x, the ground's x, the yaw it's aimed from, where on the ground the pointer ends]
	for c in [[2, 1500.0, 1800.0, 50, Vector3(1800, 750, 0), "the far grass's edge"],
			[2, 1500.0, 1800.0, 50, Vector3(1950, 700, 0), "the top of the far grass"],
			[6, 1200.0, 2200.0, -50, Vector3(2200, 650, 25), "the foot of a terrace"],
			[6, 1200.0, 2200.0, -50, Vector3(2200, 650, 130), "the middle of a terrace's side"],
			[6, 1200.0, 2200.0, -50, Vector3(2200, 650, 260), "a terrace's side near its top"]]:
		p.load_level(c[0])
		p.hold = true
		for n in 600:
			if p._opening == "": break
			await harness._frames(1)
		await harness._wait_until(func(): return not m.doc.busy(), 20000, "the level's boards are built", c[5])
		await harness._view(Vector3((c[1] + c[2]) * 0.5, 750, 25), 50, -35, 2.6)
		var before := m.doc.ops.size()
		await _tool("push")
		await harness._drag_to(Vector3(c[1], 700, 25), 10); await harness._press()
		await harness._view(Vector3((c[1] + c[2]) * 0.5, 750, 25), c[3], -20, 2.6)
		await harness._drag_to(c[4], 14)
		await harness._press()
		await harness._frames(6)
		await harness._wait_until(func(): return not m.doc.busy(), 20000, "the pull is built", c[5])
		await harness._shot("pips_snap_%d_%d" % [c[0] + 1, int(c[4].z)])
		var box: Array = harness._bbox(_board())
		_check(m.doc.ops.size() == before + 1 and box.size() == 6 and absf(box[3] - c[2]) < 0.1,
			"a plank pulled to %s stays there: %s" % [c[5], [m.doc.ops.size() - before, box]])
	p.hold = false


func _board() -> String:
	for op in m.doc.ops:
		if op.get("type", "") == "new_board" and op.get("body", "") not in p.ground_ids: return op.get("body", "")
	return ""


func _level(i: int, name: String, should_win: bool, build: Callable, all := false) -> void:
	if OS.get_environment("PIPS_SOLVED_ONLY") != "" and not solving: return      # the other half: PIPS_TOOLS_ONLY
	p.load_level(i)
	p.hold = true
	for n in 600:
		if p._opening == "": break
		await harness._frames(1)
	var doc := m.doc
	await harness._wait_until(func(): return not doc.busy(), 20000, "the level's starting boards are built", name)
	await harness._frames(4)
	await harness.get_tree().physics_frame
	await harness._view(Vector3(p.L.cols * 100.0, p.L.rows * 100.0, 0), -18, -40, maxf(p.L.cols, p.L.rows) * 0.22 + 0.7)
	await build.call()
	await harness._frames(8)
	await harness.get_tree().physics_frame
	p.sense()
	await harness._shot("pips_L%d_%s_built" % [i + 1, ("all%d" % _sol_n) if all else ("win" if should_win else "lose")])
	p.hold = false
	p.sim(9.0)
	await harness._frames(2)
	if not all: await harness._shot("pips_L%d_%s_walking" % [i + 1, "win" if should_win else "lose"])
	var limit := 120 if should_win else 35
	for s in limit:
		p.sim(1.0)
		if OS.get_environment("PIPS_TRACE") != "" and p.t_run > 35.0 and s % 2 == 0:
			for k in p.kittens: if not k.st in ["gather", "eat"]: print("   trace %.0f s: %d %s %s u %.2f stuck %.1f jam %d lined %.1f tile %s at %s path %s" % [p.t_run, k.i, k.st, k.kind, k.u, k.stuck, k.jam, k.lined, k.tile, Vector2(k.x, k.y).round(), k.path.slice(0, 5)])
		if p.t_eat >= 0.0 and p.t_eat < 2.5:
			await harness._frames(2)
			if not all: await harness._shot("pips_L%d_eating" % (i + 1))
			p.sim(5.0)
			break
		if p.ended: break
	var ok: bool = (p.won() and p.home == p.GOAL_KITTENS and p.lost == 0 and p.banner.visible) if should_win else \
		(not p.won() and not p.ended and p.home == 0 and p.lost >= 1 and p.kittens.size() <= p.MAX_IN_YARD)
	if ok: passed += 1
	else:
		failed += 1
		for w in p.lost_why: print("  lost: ", w)
		for k in p.kittens:
			print("  kitten %d: %s tile %s z %.0f waited %.1f blocked %.1f path %s" % [k.i, k.st, k.tile, k.z, k.waited, k.stuck, k.path])
	print("PIPS %s L%d %s: %.0f s home %d lost %d ended %s ops %d" % ["ok" if ok else "FAIL", i + 1, name, p.t_run, p.home, p.lost, p.ended, m.doc.ops.size()])


func _build_185453_stairs() -> void:
	"""The exact Level 8 stairs from William's 2026-12-28 185453/185526/185536 ops.json."""
	var doc := m.doc
	var r: Dictionary = doc.add_op("rect", {
		"corner": [0.0, -919.689819335938],
		"plane": {"on": {"body": "b1", "normal": [0.0, 0.0, 1.0], "point": [900.0, 468.970306396484, 0.0]}},
		"size": [477.353881835938, 919.689819335938],
		"x": [-0.108020670711994, 0.9941486120224, 0.0],
	}, false)
	var b: Dictionary = doc.add_op("new_board", {
		"body": doc.next_id("b"),
		"distance": 94.0,
		"support": "b1",
		"target": {"rect": r.id},
	}, false)
	doc.add_op("move", {
		"copy": true,
		"count": 4,
		"divide": false,
		"selection": false,
		"targets": [b.body],
		"vector": [232.756958007812, 0.0, 100.0],
	}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 20000, "185453 stairs built", "185453")
	await harness._frames(4)
	await harness.get_tree().physics_frame
	p.sense()


func _h913_bugs() -> void:
	"""H913: falling when a board goes in every state, popping out of overlapping solids (and edge cases),
	waiting hatch when blocked, and William's 185453 Level 8 stairs solved by 8 kittens in a row (3 runs)."""
	var doc := m.doc
	var pres = m.pres
	p.set_physics_process(false)

	# --- Bug 1 (185407): kittens in every state fall when the board beneath is deleted (incl. under an overhead board) ---
	p.levels = p.levels.slice(0, 8)
	p.levels.append({"name": "H913_1", "cols": 16, "rows": 5, "ent": [1, 2], "exit": [14, 2],
		"ground": [[0, 0, 16, 5, 0]], "wood": [], "hint": ""})
	p.load_level(8)
	for n in 600:
		if p._opening == "": break
		await harness._frames(1)
	await harness._frames(4)
	var r1: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [200, 0, 0]}, "size": [2600, 1000]}, false)
	var b1: Dictionary = doc.add_op("new_board", {"target": {"rect": r1.id}, "distance": 160.0, "body": doc.next_id("b")}, false)
	var r1_hi: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [2000, 0, 450]}, "size": [600, 1000]}, false)
	doc.add_op("new_board", {"target": {"rect": r1_hi.id}, "distance": 50.0, "body": doc.next_id("b")}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 20000, "bug1 platforms built", "bug1")
	await harness._frames(3); await harness.get_tree().physics_frame
	p.sense()
	# Space kittens >= 350 mm apart on two rows so they don't touch each other
	var test_states := [
		["wait", 400.0, 250.0], ["blocked", 800.0, 250.0], ["peek", 1200.0, 250.0],
		["teeter", 1600.0, 250.0], ["line", 2000.0, 250.0], ["land", 400.0, 750.0],
		["splat", 800.0, 750.0], ["yield", 1200.0, 750.0], ["out", 1600.0, 750.0],
		["move", 2000.0, 750.0], ["wait", 2350.0, 500.0], # last one is under the z=450..500 overhead board
	]
	for idx in test_states.size():
		p._spawn()
		var k: Dictionary = p.kittens[idx]
		k.x = test_states[idx][1]; k.y = test_states[idx][2]
		k.z = 160.0; k.top = 160.0
		k.st = test_states[idx][0]; k.t = 0.0
		k.tile = p._tile_at(k)
		k.next = k.tile + Vector2i(1, 0)
		k.from = Vector3(k.x, k.y, 0)
		k.to = Vector3(k.x + 200.0, k.y, 0)
		k.z0 = 160.0; k.z1 = 160.0; k.kind = "walk" if k.st == "move" else "bound"
		k.out = [Vector2(k.x + 200.0, k.y)]
		k.flee = Vector2(1, 0); k.flee_for = 5.0
	doc.add_op("delete", {"targets": [b1.body]})
	await harness._wait_until(func(): return not doc.busy(), 20000, "bug1 platform deleted", "bug1")
	await harness._frames(3); await harness.get_tree().physics_frame
	p.sense()
	p.sim(0.6)
	var stuck_air: Array = []
	for idx in test_states.size():
		var k: Dictionary = p.kittens[idx]
		if k.z > 40.0:
			stuck_air.append("%d(%s,z=%.0f,st=%s)" % [idx, test_states[idx][0], k.z, k.st])
	_check(stuck_air.is_empty(), "H913 #1: deleting board drops kittens in every state (stuck in air: %s)" % [stuck_air])

	# --- Bug 2 (191217): drawn solid overlapping kitten pops it up with a meow; high board leaves it ---
	await _yard([[0, 0, 12, 3, 0]], 12)
	p.sense()
	p._spawn(); p._spawn()
	var k_in: Dictionary = p.kittens[0]
	k_in.x = 700.0; k_in.y = 300.0; k_in.z = 0.0; k_in.st = "wait"; k_in.t = 0.0; k_in.tile = p._tile_at(k_in)
	var k_under: Dictionary = p.kittens[1]
	k_under.x = 1300.0; k_under.y = 300.0; k_under.z = 0.0; k_under.st = "wait"; k_under.t = 0.0; k_under.tile = p._tile_at(k_under)
	var r2a: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [500, 100, 0]}, "size": [400, 400]}, false)
	doc.add_op("new_board", {"target": {"rect": r2a.id}, "distance": 113.0, "body": doc.next_id("b")}, false)
	var r2b: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [1100, 100, 300]}, "size": [400, 400]}, false)
	doc.add_op("new_board", {"target": {"rect": r2b.id}, "distance": 50.0, "body": doc.next_id("b")}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 20000, "bug2 solids built", "bug2")
	await harness._frames(3); await harness.get_tree().physics_frame
	p.sense()
	var max_z_in := 0.0
	var meowed_in := false
	var max_z_under := 0.0
	for pl in p.players: pl.stop()
	for i in 90:
		p.step(1.0 / 60.0)
		max_z_in = maxf(max_z_in, k_in.z)
		max_z_under = maxf(max_z_under, k_under.z)
		if p.players.any(func(pl): return pl.playing): meowed_in = true
	_check(max_z_in > 160.0 and absf(k_in.z - 113.0) < 15.0 and meowed_in,
		"H913 #2: overlapping solid pops kitten into air with meow and lands on top (max_z=%.0f, end_z=%.0f, meowed=%s)" % [max_z_in, k_in.z, meowed_in])
	_check(max_z_under < 20.0 and absf(k_under.z) < 15.0,
		"H913 #2: board well above head does not pop kitten (max_z=%.0f, end_z=%.0f)" % [max_z_under, k_under.z])

	# --- Edge cases for Bug 2: under another board (high & low), into another kitten, mid-air, over bowl, row of copies ---
	await _yard([[0, 0, 14, 3, 0]], 14)
	p.sense()
	# (a) Popped under a high ceiling [340, 390] + overlapping [0, 100] -> stays below ceiling, lands on 100
	# (b) Popped under a low stacked board [0, 100] + [140, 200] -> clears both, lands on 200
	# (c) Popped into another kitten already standing on top of [0, 100] -> arcs clear with no overlap
	# (d) Board [100, 250] drawn through a kitten in the air (z=150) -> pops above 250 and lands on 250
	for i in 5: p._spawn()
	var ka: Dictionary = p.kittens[0]; ka.x = 500.0; ka.y = 300.0; ka.z = 0.0; ka.st = "wait"; ka.tile = p._tile_at(ka)
	var kb: Dictionary = p.kittens[1]; kb.x = 1100.0; kb.y = 300.0; kb.z = 0.0; kb.st = "wait"; kb.tile = p._tile_at(kb)
	var kc_bot: Dictionary = p.kittens[2]; kc_bot.x = 1700.0; kc_bot.y = 300.0; kc_bot.z = 0.0; kc_bot.st = "wait"; kc_bot.tile = p._tile_at(kc_bot)
	var kc_top: Dictionary = p.kittens[3]; kc_top.x = 1700.0; kc_top.y = 300.0; kc_top.z = 100.0; kc_top.st = "wait"; kc_top.tile = p._tile_at(kc_top)
	var kd_air: Dictionary = p.kittens[4]; kd_air.x = 2300.0; kd_air.y = 300.0; kd_air.z = 150.0; kd_air.top = 200.0; kd_air.st = "fall"; kd_air.vz = -100.0
	for spec in [
		[300, 100, 0, 400, 400, 100.0], [300, 100, 340, 400, 400, 50.0],
		[900, 100, 0, 400, 400, 100.0], [900, 100, 140, 400, 400, 60.0],
		[1500, 100, 0, 400, 400, 100.0],
		[2100, 100, 100, 400, 400, 150.0],
	]:
		var rr: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [spec[0], spec[1], spec[2]]}, "size": [spec[3], spec[4]]}, false)
		doc.add_op("new_board", {"target": {"rect": rr.id}, "distance": spec[5], "body": doc.next_id("b")}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 20000, "bug2 edge solids built", "bug2-edges")
	await harness._frames(3); await harness.get_tree().physics_frame
	p.sense()
	var max_a := 0.0; var max_b := 0.0; var max_d := 0.0
	for i in 90:
		p.step(1.0 / 60.0)
		max_a = maxf(max_a, ka.z); max_b = maxf(max_b, kb.z); max_d = maxf(max_d, kd_air.z)
	var sep_c := Vector2(kc_bot.x - kc_top.x, kc_bot.y - kc_top.y).length()
	_check(max_a > 130.0 and max_a <= 200.0 and absf(ka.z - 100.0) < 15.0,
		"H913 edge: popped under high ceiling stays under ceiling and lands on 100 (max=%.0f, end=%.0f)" % [max_a, ka.z])
	_check(max_b > 240.0 and absf(kb.z - 200.0) < 15.0,
		"H913 edge: popped under low stacked board clears both and lands on 200 (max=%.0f, end=%.0f)" % [max_b, kb.z])
	_check(absf(kc_bot.z - 100.0) < 15.0 and absf(kc_top.z - 100.0) < 15.0 and sep_c > 120.0,
		"H913 edge: popped into another kitten separates on top (z=%.0f/%.0f, sep=%.0f mm)" % [kc_bot.z, kc_top.z, sep_c])
	_check(max_d > 290.0 and absf(kd_air.z - 250.0) < 15.0,
		"H913 edge: board drawn through kitten in the air pops it on top (max=%.0f, end=%.0f)" % [max_d, kd_air.z])

	# (e) Board made over the bowl + row of copies landing on several kittens at once
	await _yard([[0, 0, 12, 3, 0]], 12)
	p.sense()
	for i in 3: p._spawn()
	for i in 3:
		var k: Dictionary = p.kittens[i]
		k.x = 700.0 + i * 400.0; k.y = 300.0; k.z = 0.0; k.st = "wait"; k.tile = p._tile_at(k)
	# Also one kitten gathering at the bowl
	p._spawn()
	var k_bowl: Dictionary = p.kittens[3]
	var bc: Vector3 = p.centre(p.goal())
	k_bowl.x = bc.x - p.BOWL_R; k_bowl.y = bc.y; k_bowl.z = 0.0; k_bowl.to_bowl = true
	p._arrive(k_bowl)
	var home_before: int = p.home
	var r_src: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [150, 150, 0]}, "size": [300, 300]}, false)
	var b_src: Dictionary = doc.add_op("new_board", {"target": {"rect": r_src.id}, "distance": 100.0, "body": doc.next_id("b")}, false)
	doc.add_op("move", {"copy": true, "count": 3, "divide": false, "selection": false, "targets": [b_src.body], "vector": [400.0, 0.0, 0.0]}, false)
	var r_bowl: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [bc.x - 350.0, bc.y - 300.0, 0]}, "size": [700, 600]}, false)
	doc.add_op("new_board", {"target": {"rect": r_bowl.id}, "distance": 100.0, "body": doc.next_id("b")}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 20000, "row copies + bowl board", "bug2-row")
	await harness._frames(3); await harness.get_tree().physics_frame
	p.sense()
	var max_row := [0.0, 0.0, 0.0, 0.0]
	var min_home: int = p.home
	for i in 90:
		p.step(1.0 / 60.0)
		min_home = mini(min_home, p.home)
		for j in 4: max_row[j] = maxf(max_row[j], p.kittens[j].z)
	var all_popped: bool = max_row.all(func(z): return z > 150.0) and p.kittens.slice(0, 4).all(func(k): return absf(k.z - 100.0) < 15.0)
	_check(all_popped and home_before == 1 and min_home == 0,
		"H913 edge: row of copies pops all 3 kittens at once and board over bowl pops gatherer (peaks=%s, home=%d->min %d)" % [max_row, home_before, min_home])

	# (f) Refused draft: kitten pops onto draft, FreeCAD refuses it, kitten falls back down and is never left in the air
	await _yard([[0, 0, 10, 3, 0]], 10)
	p.sense()
	p._spawn()
	var k_ref: Dictionary = p.kittens[0]
	k_ref.x = 700.0; k_ref.y = 300.0; k_ref.z = 0.0; k_ref.st = "wait"; k_ref.tile = p._tile_at(k_ref)
	await harness._view(Vector3(700, 300, 0), -18, -40, 2.0)
	await harness._rect(Vector3(500, 100, 0), Vector3(900, 500, 0), "400,400")
	await harness._wait_until(func(): return not doc.busy(), 20000, "refused rect", "bug2-refuse")
	await harness._frames(3)
	doc.test_delay_ms = 800
	var dl = pres.draft_layer
	dl.draft_tests.reject_next = true
	var ops_before: int = doc.ops.size()
	for at in [Vector3(580, 180, 0), Vector3(620, 220, 0), Vector3(700, 300, 0)]:
		await _pull(at, at + Vector3(0, 0, 120), "120")
		if doc.ops.size() > ops_before: break
	await harness._frames(2); await harness.get_tree().physics_frame
	var popped_on_draft := 0.0
	for i in 30:
		p.step(1.0 / 60.0)
		popped_on_draft = maxf(popped_on_draft, k_ref.z)
	doc.test_delay_ms = 0
	await harness._wait_wave()
	await harness._wait_until(func(): return not doc.busy(), 20000, "refusal settled", "bug2-refuse")
	await harness._frames(3); await harness.get_tree().physics_frame
	p.sim(0.8)
	_check(doc.ops.size() == ops_before and popped_on_draft > 140.0 and absf(k_ref.z) < 15.0,
		"H913 edge: refused draft pops kitten then drops it back to ground (ops=%d/%d, peak=%.0f, end_z=%.0f)" % [doc.ops.size(), ops_before, popped_on_draft, k_ref.z])

	# --- Bug 5 (follow-up landon): new kitten must not land on one still waiting under the hatch ---
	await _yard([[0, 0, 5, 3, 0], [7, 0, 12, 3, 0]], 12)
	p.sense()
	p._spawn()
	var k_hatch: Dictionary = p.kittens[0]
	var hc: Vector3 = p.centre(Vector2i(p.L.ent[0], p.L.ent[1]))
	k_hatch.x = hc.x; k_hatch.y = hc.y; k_hatch.z = 0.0; k_hatch.st = "wait"; k_hatch.t = 0.0; k_hatch.waited = 0.0
	p.t_spawn = 0.0
	var max_hatch_over := 0.0
	var spawned_while_blocked := 0
	for i in 600:
		k_hatch.x = hc.x; k_hatch.y = hc.y; k_hatch.waited = 0.0
		var before_sp: int = p.spawned
		p.step(1.0 / 60.0)
		if p.spawned > before_sp: spawned_while_blocked += 1
		for k in p.kittens:
			if k.i == k_hatch.i: continue
			if absf(k.z - k_hatch.z) < p.TALL:
				for a in p._balls(k_hatch):
					for b in p._balls(k):
						max_hatch_over = maxf(max_hatch_over, _drawn(a[1]) + _drawn(b[1]) - a[0].distance_to(b[0]))
	_check(spawned_while_blocked == 0 and max_hatch_over < 20.0,
		"H913 #5: hatch waits while a kitten sits under it (spawned=%d, max_overlap=%.0f mm)" % [spawned_while_blocked, max_hatch_over])

	# --- Bugs 3 & 4 (185453, 185526, 185536): William's Level 8 stairs solved by 8 kittens in a row, three runs ---
	p.levels = p.levels.slice(0, 8)
	var sense_ms := 0.0
	for run_idx in 3:
		p.load_level(7)
		p.hold = true
		for n in 600:
			if p._opening == "": break
			await harness._frames(1)
		await harness._wait_until(func(): return not doc.busy(), 20000, "L8 loaded", "185453")
		await harness._frames(4); await harness.get_tree().physics_frame
		if run_idx == 2:
			# Run 3: let kittens start walking first before building the stairs, as in William's session
			p.hold = false
			p.sim(14.0)
			p.hold = true
		await _build_185453_stairs()
		if run_idx == 0:
			var t0 := Time.get_ticks_usec()
			for _s in 10: p.sense()
			sense_ms = float(Time.get_ticks_usec() - t0) / 10000.0
			print("   185453 sense() timing: %.2f ms per call" % sense_ms)
		p.hold = false
		var arrived := 0
		var seen_arrived := {}
		var t := 0.0
		while t < 110.0 and arrived < 8:
			p.step(1.0 / 60.0)
			t += 1.0 / 60.0
			if p.t_eat >= 0.0:                      # four are home: count afresh, or the hatch would stop at them
				p.t_eat = -1.0
				p.home = 0
			for k in p.kittens:
				if k.st in ["gather", "eat"] and not seen_arrived.has(k.i):
					seen_arrived[k.i] = true
					arrived += 1
			# Once the bowl holds 4+ kittens and yard is at MAX_IN_YARD, let the oldest eater finish so kittens 7 & 8 spawn
			if p.kittens.size() >= p.MAX_IN_YARD and arrived < 8:
				var eaters: Array = p.kittens.filter(func(k): return k.st in ["gather", "eat"] and k.t > 2.0)
				if not eaters.is_empty():
					var done_k: Dictionary = eaters[0]
					done_k.rig.root.queue_free()
					done_k.dots.queue_free()
					p.kittens.erase(done_k)
		_check(arrived == 8 and p.lost == 0,
			"H913 #3/#4: 185453 stairs solved by 8 kittens in a row (run %d/3: arrived=%d, lost=%d, %.1f s, why=%s)" % [run_idx + 1, arrived, p.lost, t, p.lost_why])
	p.set_physics_process(true)
