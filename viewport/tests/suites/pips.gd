extends RefCounted
## Pips (spike): each level played through Napkin's own tools where a scripted pointer can do it, then the walkers
## run; a level counts when enough Pips get home. Also: an untouched level is lost. Run with
## `-- --pips --pipstest --shots=<dir>` (no FreeCAD needed: the walkers stand on drafts).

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
	await _level(0, "untouched level is lost", false, func(): pass)
	await _level(0, "plank: rectangle then push/pull", true, func():
		await harness._rect(Vector3(1400, -200, 0), Vector3(2200, 200, 0), "800,400")
		await _pull(Vector3(1800, 0, 0), Vector3(1800, 0, 80), "50"))
	await _level(1, "push/pull the plank's end", true, func():
		await harness._view(Vector3(1800, 0, 25), 50, -12, 1.3)
		await _pull(Vector3(1800, -60, 25), Vector3(1950, -60, 25), "500"))
	await _level(2, "move the plank", true, func():
		await _tool("move")
		await harness._drag_to(Vector3(2400, 0, 25), 10); await harness._press()
		await harness._drag_to(Vector3(2000, 0, 25), 10)
		await harness._type("1100\n"))
	await _level(3, "rotate the board into a ramp (as an op)", true, func():
		m.doc.add_op("rotate", {"targets": [_board()], "centre": [2200, 0, 600], "axis": [0, 1, 0], "angle": -120.0}))
	await _level(4, "copy the plank", true, func():
		await _tool("move")
		await harness._drag_to(Vector3(1000, 0, 25), 10); await harness._press()
		await harness._key(KEY_ALT)
		await harness._drag_to(Vector3(1600, 0, 25), 10)
		await harness._type("1400\n"))
	await _level(5, "array stairs: copy one step, then x5", true, func():
		await _tool("move")
		await harness._drag_to(Vector3(1650, 0, 25), 10); await harness._press()
		await harness._key(KEY_ALT)
		await harness._drag_to(Vector3(1800, 0, 75), 10)
		await harness._type("150,0,50\n")
		await harness._frames(3)
		await harness._type("x5\n"))
	print("PIPSTEST %d passed, %d failed" % [passed, failed])
	harness.get_tree().quit(1 if failed else 0)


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
		if op.get("type", "") == "new_board": return op.get("body", "")
	return ""


func _level(i: int, name: String, should_win: bool, build: Callable) -> void:
	p.load_level(i)
	await harness._frames(4)
	await harness._view(Vector3(p._width() * 0.5, 0, 250), -14, -20, p._width() * 0.00125 + 0.6)
	await build.call()
	await harness._frames(6)
	await harness.get_tree().physics_frame
	await harness._shot("pips_L%d_%s_built" % [i + 1, "win" if should_win else "lose"])
	p.go()
	p.sim(5.0)
	await harness._frames(2)
	await harness._shot("pips_L%d_%s_walking" % [i + 1, "win" if should_win else "lose"])
	p.sim(60.0)
	var ok: bool = p.won() == should_win
	if ok: passed += 1
	else: failed += 1
	print("PIPS %s L%d %s: home %d lost %d ended %s ops %d" % ["ok" if ok else "FAIL", i + 1, name, p.home, p.lost, p.ended, m.doc.ops.size()])
