extends RefCounted
## H748 (T528): a hole refused on a curved face is drawn first (its draft), then undone with the red rejection wave
## (G10, W01-W09), however the pick was made: blind, through, or through where the axis meets nothing.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


## Commit `t` as the hole tool does; watch every frame until the refusal lands. Returns what was seen.
func _refused(tool, t: Dictionary) -> Dictionary:
	var rej = m.rejections
	rej.reject_note = ""
	var before: int = m.doc.ops.size()
	var op: Dictionary = tool.commit(t)
	var seen := {"draft": m.pres.draft_layer.drafts.has(op.id), "wave": m.pres.waves.has_wave(op.id), "red": false}
	var t0 := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 20000 and (rej.reject_note == "" or m.doc.ops.size() > before or not m.pres.waves.op_waves.is_empty()):
		if m.pres.waves.op_waves.has(op.id) and m.pres.waves.op_waves[op.id].state == "rejected": seen.red = true
		await harness._frames(1)
	seen["note"] = rej.reject_note
	seen["ops"] = m.doc.ops.size() - before
	return seen


func run() -> void:
	var cyl := [
		{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "radius": 30},
		{"id": "nb1", "type": "new_board", "target": {"rect": "c1"}, "distance": 80, "body": "b1"},
	]
	await harness._fresh("hole_curved", cyl)
	var tool = m.tools["hole"]
	var body := harness.id("b1")
	tool.size = "Custom"
	tool.custom_d = 6.0
	tool.cut = "plain"
	m.set_tool("hole")
	await harness._frames(2)
	var off := {"body": body, "n": Vector3(1, 0, 0), "center": Vector3(10, 0, 40)}   # a point inside the dowel, not on its side

	tool.depth_mode = "blind"
	tool.blind_depth = 10.0
	var blind: Dictionary = await _refused(tool, off.merged({"depth": 10.0}))
	harness._ok("a refused blind hole on a round side: its draft shows, its wave goes red, nothing is left",
		blind.draft and blind.wave and blind.red and blind.note != "" and blind.ops == 0, blind)

	tool.depth_mode = "through"
	var through: Dictionary = await _refused(tool, off.merged({"depth": 20.0}))
	harness._ok("a refused through hole on a round side: its draft shows, its wave goes red, nothing is left",
		through.draft and through.wave and through.red and through.note != "" and through.ops == 0, through)

	var none: Dictionary = await _refused(tool, off.merged({"depth": 0.0}))
	harness._ok("a refused through hole whose axis meets nothing still draws a draft and waves red",
		none.draft and none.wave and none.red and none.note != "" and none.ops == 0, none)
	m.set_tool("select")
