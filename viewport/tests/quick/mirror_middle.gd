extends RefCounted
## H743 (T524): two boards side by side and both selected, a third mirrored across the middle of the pair. Where two
## middle planes cross, Tab takes the other one and the tip says which.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# The pair spans x 0..200, y 0..50: its x middle (100) and y middle (25) cross on the longer board's top.
	await harness._fresh("pair_middle", harness._plank(1, Vector3.ZERO, Vector3(150, 50, 18))
		+ harness._plank(2, Vector3(150, 0, 0), Vector3(50, 50, 18)) + harness._plank(3, Vector3(20, 0, 18), Vector3(30, 30, 18)))
	await harness._view(Vector3(100, 25, 18), -25, -50, 1.2)
	await harness.get_tree().physics_frame
	await harness._key(KEY_SPACE)
	await harness._click_at(Vector3(120, 25, 18))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(175, 25, 18))
	await harness._key_state(KEY_SHIFT, false)
	m.set_tool("move")
	await harness._grab(Vector3(35, 15, 36))
	await harness._key(KEY_ALT)
	await harness._key(KEY_M)
	await harness._drag_to(Vector3(100, 25, 18), 6)
	var move: RefCounted = m.tools["move"]
	var first: int = move.state.get("mir_middle_ax", -1)
	harness._ok("where the pair's two middles cross, the snap takes one and offers the other",
		move.state.get("mir_middles", []) == [0, 1] and first in [0, 1] and m.ui_tip.text.contains("middle of the selection")
		and m.ui_tip.text.contains("Tab = the other middle"), [move.state.get("mir_middles", []), first, m.ui_tip.text])
	await harness._key(KEY_TAB)
	var second: int = move.state.get("mir_middle_ax", -1)
	harness._ok("Tab takes the other middle and the tip names it", second == 1 - first
		and m.ui_tip.text.contains(["red", "green"][second] + " plane"), [first, second, m.ui_tip.text])
	var seen := [[first, "mirror_plane"], [second, move.mirror_snap]]
	for shifted in [false, true, true]:       # once round both middles, Tab goes on to the hold points, and back
		if shifted: await _shift_tab()
		else: await harness._key(KEY_TAB)
		seen.append([move.state.get("mir_middle_ax", -1), move.mirror_snap])
	harness._ok("past the last middle Tab goes on to the next hold point, and Shift Tab comes back",
		seen[1] == [1 - first, "mirror_plane"] and seen[2][0] == first and seen[2][1] != "mirror_plane"
		and seen[4] == [first, "mirror_plane"], seen)
	if first != 0:
		await harness._key(KEY_TAB)
	harness._ok("the x middle is taken", move.state.get("mir_middle_ax", -1) == 0 and move.mirror_snap == "mirror_plane",
		[move.state.get("mir_middle_ax", -1), move.mirror_snap])
	await harness._press()
	await harness._wait_wave()
	var ids: Array = harness._shown_ids()
	var made: String = ids.back() if ids.size() == 4 else ""
	var box: Array = harness._bbox(made) if made != "" else []
	harness._ok("the copy lands symmetric across the middle of both: x 150..180",
		box.size() == 6 and absf(box[0] - 150.0) < 0.01 and absf(box[3] - 180.0) < 0.01, [ids, box])


func _shift_tab() -> void:
	await harness._key_state(KEY_SHIFT, true)
	await harness._key(KEY_TAB)
	await harness._key_state(KEY_SHIFT, false)
