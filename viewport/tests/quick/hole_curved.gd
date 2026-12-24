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
	_round_rules()
	await _round_grid()


## H805: a circle's frame as the worker sends it, about the z axis.
func _circle_frame(r: float, corners := 720) -> Dictionary:
	var profile := PackedVector3Array()
	var cum := PackedFloat64Array()
	for i in corners + 1:
		var a := TAU * i / corners
		profile.append(Vector3(r * cos(a), r * sin(a), 0))
		cum.append(r * a)
	return {"profile": profile, "cum": cum, "t_dir": Vector3(0, 0, 1), "length_s": TAU * r, "length_t": 80.0, "closed": true, "round": true}


## The lines round a whole cylinder: pi*r in as many steps as d has on the ground grid, mm and inches, no short step.
func _round_rules() -> void:
	var Inf = load("res://inference.gd")
	var bad := []
	for r in [0.8, 3.0, 12.5, 30.0, 50.0, 217.0]:
		var frame := _circle_frame(r)
		for ground in [1.0, 5.0, 10.0, 25.4 / 16.0, 25.4, 304.8]:
			var rule: Dictionary = Inf.curved_rule(frame, ground, ground)
			var n := maxi(1, roundi(2.0 * r / ground))
			var steps: float = frame.length_s / rule.step
			var half: Dictionary = Inf.curved_line(frame, rule, PI * r + rule.step * 0.1)
			var start: Dictionary = Inf.curved_line(frame, rule, frame.length_s - rule.step * 0.1)
			if absf(steps - 2 * n) > 1e-6 or absf(half.s - PI * r) > 1e-6 or (start.s > 1e-6 and frame.length_s - start.s > 1e-6):
				bad.append([r, ground, steps, n, half.s, start.s])
	harness._ok("round a whole cylinder: 2n equal steps, n the diameter in ground steps (at least 1), lines at both ends of the X axis", bad.is_empty(), bad)

	var frame := _circle_frame(30.0)
	Inf.cylinder_even = false
	var plain: Dictionary = Inf.curved_rule(frame, 10.0, 10.0)
	var back: Dictionary = Inf.curved_line(frame, plain, PI * 30.0 - 1.0)    # just short of half way (94.25 mm each way)
	var other: Dictionary = Inf.curved_line(frame, plain, frame.length_s - 21.0)
	Inf.cylinder_even = true
	harness._ok("on Normal units the step is the grid's, counted both ways from +X",
		plain.step == 10.0 and not plain.wraps and absf(back.s - 90.0) < 1e-6 and absf(other.s - (frame.length_s - 20.0)) < 1e-6, [plain, back, other])

	var arc := _circle_frame(30.0)
	arc.closed = false; arc.round = false; arc.length_s = 100.0
	var open_rule: Dictionary = Inf.curved_rule(arc, 10.0, 25.4)
	var mid: Dictionary = Inf.curved_line(arc, open_rule, 50.4)
	var off_mid: Dictionary = Inf.curved_line(arc, open_rule, 17.0)
	harness._ok("an open curve counts in normal steps from its middle, which is on a line",
		absf(mid.s - 50.0) < 1e-6 and absf(off_mid.s - 20.0) < 1e-6 and open_rule.step == 10.0, [open_rule, mid, off_mid])


## H805: a 60 mm dowel seen from above: the hover's grid and the hole FreeCAD drills.
func _round_grid() -> void:
	var Inf = load("res://inference.gd")
	await harness._fresh("hole_round_grid", [
		{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "radius": 30},
		{"id": "nb1", "type": "new_board", "target": {"rect": "c1"}, "distance": 80, "body": "b1"}])
	await harness._view(Vector3(0, 0, 40), -20, -50, 0.3)
	var tool = m.tools["hole"]
	var pres = m.pres
	tool.size = "Custom"; tool.custom_d = 4.4; tool.cut = "plain"; tool.depth_mode = "blind"; tool.blind_depth = 10.0
	m.set_tool("hole")
	await harness._frames(2)
	var on_side := func(deg: float, z: float) -> Vector3: return Vector3(30 * cos(deg_to_rad(deg)), 30 * sin(deg_to_rad(deg)), z)
	await harness._drag_to(on_side.call(-80.0, 50.0), 2)
	await harness.until(func(): return pres._face_grids.size() > 0, 15000)
	var frame: Dictionary = pres._face_grids[0] if not pres._face_grids.is_empty() else {}
	harness._ok("a whole cylinder's side has a frame: closed, round, starting at +X",
		not frame.is_empty() and frame.closed and frame.round and frame.profile[0].distance_to(Vector3(30, 0, frame.profile[0].z)) < 1e-6, frame.get("profile", [null])[0])
	if frame.is_empty(): return
	await harness._frames(3)
	var rule: Dictionary = Inf.curved_rule(frame, Inf.grid, Inf.grid)
	var k := roundi(30.0 * deg_to_rad(280.0) / rule.step)
	var depth := (Main.m2g(on_side.call(-80.0, 50.0)) - m.cam.global_position).dot(-m.cam.global_transform.basis.z)
	var step: float = pres.grid.surface_step(depth, Inf.grid)
	var z := snappedf(50.0, step)
	await harness._drag_to(Inf.curved_point(frame, k * rule.step + rule.step * 0.05, z + step * 0.05), 3)
	var h: Dictionary = tool.hover
	var at: Vector3 = h.get("center", Vector3.ZERO)
	var want: Vector3 = on_side.call(rad_to_deg(k * rule.step / 30.0), at.z)
	harness._ok("the hover snaps to a whole step of pi*r/n round from +X", at.distance_to(want) < 0.02, [at, want, rule])
	harness._ok("the grid is drawn", pres.curved_grid_shown())
	await harness._shot("h805_cylinder")
	await harness._press()
	await harness._wait_wave()
	await harness._wait_confirm()
	var holes := _holes()
	var op: Dictionary = holes.back() if not holes.is_empty() else {}
	var placed := Vector3(op.face.point[0], op.face.point[1], op.face.point[2]) if op.has("face") else Vector3.INF
	harness._ok("FreeCAD takes the hole where the window showed it", placed.distance_to(at) < 2e-3 and m.rejections.reject_note == "", [placed, at, m.rejections.reject_note])
	tool.size = ""; tool.custom_d = 0.0; tool.depth_mode = "through"; tool.blind_depth = 0.0
	m.set_tool("select")


func _holes() -> Array:
	return m.doc.ops.filter(func(o): return o.type == "hole")
