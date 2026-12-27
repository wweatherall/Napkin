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
	p = m.get_node("Pips")
	await harness._frames(5)
	if OS.get_environment("PIPS_ONLY") == "":
		await _level(0, "untouched level is lost", false, func(): pass)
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
		for sol in SOLUTIONS:
			await _solved(sol[0], sol[1], sol[2])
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


func _tool(id: String) -> void:
	m.set_tool(id)
	await harness._frames(2)


func _pull(at_m: Vector3, toward_m: Vector3, dist_txt: String) -> void:
	await _tool("push")
	await harness._drag_to(at_m, 10); await harness._press()
	await harness._drag_to(toward_m, 10)
	await harness._type(dist_txt + "\n")


func _board() -> String:
	for op in m.doc.ops:
		if op.get("type", "") == "new_board" and op.get("body", "") not in p.ground_ids: return op.get("body", "")
	return ""


func _level(i: int, name: String, should_win: bool, build: Callable, all := false) -> void:
	p.load_level(i)
	p.hold = true
	for n in 600:
		if p._opening == "": break
		await harness._frames(1)
	await harness._frames(10)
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
	for s in 200:
		p.sim(1.0)
		if p.t_eat >= 0.0 and p.t_eat < 2.5:
			await harness._frames(2)
			if not all: await harness._shot("pips_L%d_eating" % (i + 1))
			p.sim(5.0)
			break
	var ok: bool = p.won() == should_win and (not should_win or p.home == int(p.L.count))     # a way there: every kitten eats
	if ok: passed += 1
	else:
		failed += 1
		for w in p.lost_why: print("  lost: ", w)
		for k in p.kittens:
			print("  kitten %d: %s tile %s z %.0f waited %.1f blocked %.1f path %s" % [k.i, k.st, k.tile, k.z, k.waited, k.blocked, k.path])
	print("PIPS %s L%d %s: home %d lost %d ended %s ops %d" % ["ok" if ok else "FAIL", i + 1, name, p.home, p.lost, p.ended, m.doc.ops.size()])
