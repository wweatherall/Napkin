extends RefCounted
## H741: a click that finishes a shape uses its own position, not the last mouse move's (H593).
## Rectangle, Circle, Polygon, Line and Arc: click-move-click, with and without a final move, must agree.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _tool_ready(name: String, key: Key) -> Variant:
	await harness._fresh("click_finish_" + name)
	await harness._view(Vector3(200, 100, 0), -30, -50, 1.2)
	m.set_tool(name)
	if name == "rect": m.tools[name].set_variant("")   # the plain rectangle, not the rotated one
	return m.tools[name]


func _scr(p: Vector3) -> Vector2:
	return harness._screen_of(p, Vector2.ZERO)


## One shape: start click, a move partway, then the end click, with or without a move onto the end first.
func _shape(name: String, key: Key, a: Vector3, mid: Vector3, b: Vector3, final_move: bool) -> Dictionary:
	var t = await _tool_ready(name, key)
	t.click(_scr(a)); t.release(_scr(a))
	t.mouse_moved(_scr(mid))
	if final_move: t.mouse_moved(_scr(b))
	t.click(_scr(b)); t.release(_scr(b))
	var out := {"count": m.doc.ops.size()}
	if name == "arc": out["second"] = t.state.get("second", Vector3.ZERO)
	elif not m.doc.ops.is_empty():
		var op: Dictionary = m.doc.ops.back().duplicate(true)
		op.erase("id")
		out["op"] = op
	return out


func _same(name: String, a: Dictionary, b: Dictionary) -> bool:
	if a.get("count", -1) != b.get("count", -2): return false
	if name == "arc": return (a["second"] as Vector3).distance_to(b["second"]) < 0.01
	return str(a.get("op")) == str(b.get("op"))


func run() -> void:
	var cases := [
		["rect", KEY_R, Vector3(100, 0, 0), Vector3(150, 30, 0), Vector3(200, 80, 0)],
		["circle", KEY_C, Vector3(100, 0, 0), Vector3(120, 0, 0), Vector3(150, 0, 0)],
		["polygon", KEY_P, Vector3(100, 0, 0), Vector3(120, 0, 0), Vector3(150, 0, 0)],
		["line", KEY_L, Vector3(100, 0, 0), Vector3(130, 20, 0), Vector3(200, 60, 0)],
		["arc", KEY_A, Vector3(100, 0, 0), Vector3(130, 20, 0), Vector3(200, 60, 0)],
	]
	for c in cases:
		var with_move: Dictionary = await _shape(c[0], c[1], c[2], c[3], c[4], true)
		var without: Dictionary = await _shape(c[0], c[1], c[2], c[3], c[4], false)
		harness._ok("%s: the finishing click lands where it was clicked, with no move first" % c[0],
			_same(c[0], with_move, without) and (c[0] == "arc" or with_move.get("count", 0) >= 1), [with_move, without])
