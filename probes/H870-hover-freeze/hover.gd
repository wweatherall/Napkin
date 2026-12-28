extends RefCounted
## H870: William's 26 s Push/Pull hover (bundle 2026-12-25 211406): where does the time go?
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m

func run() -> void:
	m = harness.m
	await harness._fresh("h870", JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H870-hover-freeze/ops.json")))
	await harness._wait_wave()
	m.set_tool("push"); await harness._frames(2)
	var moves: Array = JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H870-hover-freeze/moves.json"))
	var rig = m.camera_rig
	var tool = m.tools["push"]
	var seen := 0
	for yaw in [90.0, -90.0, 56.0, 20.0]:        # find a view that picks the circle, and start the pull on it
		rig.target = Vector3(0.0, -0.640779, -0.3048); rig.yaw = deg_to_rad(yaw); rig.pitch = deg_to_rad(-10.0); rig.dist = 2.0
		rig.update_camera(); await harness._frames(2)
		var at: Vector2 = tool.ctx.pick.project(Vector3(0.0, -640.779, -304.8)).screen
		tool.mouse_moved(at); tool.click(at); tool.release(at)
		print("H870 yaw %d click at %s hover %s active %s" % [int(yaw), at, tool.hover.get("rect", "-").left(4), tool.state.get("active", false)])
		if tool.state.get("active", false): break
	for e in moves:
		var c: Array = e.cam
		rig.target = Vector3(c[0], c[1], c[2]); rig.yaw = deg_to_rad(c[3]); rig.pitch = deg_to_rad(c[4]); rig.dist = c[5]
		rig.update_camera()
		var screen := Vector2(e.pos[0], e.pos[1])
		var t := Time.get_ticks_usec()
		var p: Dictionary = tool.ctx.pick.hit(screen)
		var pick_ms := (Time.get_ticks_usec() - t) / 1000.0
		t = Time.get_ticks_usec()
		tool.mouse_moved(screen)
		var all_ms := (Time.get_ticks_usec() - t) / 1000.0
		if all_ms > 50.0 and (seen < 2 or e.t > -62000) and seen < 12:
			seen += 1
			var parts := {}
			if p.get("hit", false) and p.body != "":
				t = Time.get_ticks_usec(); var tris: PackedVector3Array = tool.ctx.model.triangles(p.body); parts.triangles = (Time.get_ticks_usec() - t) / 1000.0
				t = Time.get_ticks_usec(); var lines: Array = tool.ctx.model.lines_on(p.body, p.normal, p.point); parts.lines_on = (Time.get_ticks_usec() - t) / 1000.0
				t = Time.get_ticks_usec(); var reg: PackedVector3Array = tool.coplanar_region(p.body, p.normal, p.point); parts.coplanar = (Time.get_ticks_usec() - t) / 1000.0
				t = Time.get_ticks_usec(); tool.ctx.model.drawn_region(reg, p.body, p.normal, p.point); parts.drawn = (Time.get_ticks_usec() - t) / 1000.0
				parts.n_tris = tris.size() / 3; parts.n_lines = lines.size(); parts.n_region = reg.size() / 3
				var d: float = tool.state.dist
				t = Time.get_ticks_usec(); var pt: Dictionary = tool.ctx.pick.point(screen, "", {}, false, {"n": tool.state.n, "p": tool.state.anchor}); parts.point = (Time.get_ticks_usec() - t) / 1000.0
				t = Time.get_ticks_usec(); tool._edge_inference(pt, screen); parts.edge = (Time.get_ticks_usec() - t) / 1000.0
				t = Time.get_ticks_usec(); tool._reveal_targets(pt, screen); parts.reveal = (Time.get_ticks_usec() - t) / 1000.0
				t = Time.get_ticks_usec(); tool._preview_push(d); parts.preview = (Time.get_ticks_usec() - t) / 1000.0
				parts.d = d; parts.snap = tool.state.get("snap", "")
			print("H870 t=%d %s body=%s rect=%s pick %.1f all %.1f %s" % [int(e.t), screen, p.get("body", "").left(4), p.get("rect", "").left(4), pick_ms, all_ms, parts])
		elif seen < 8:
			pass
	print("H870 done %d moves, %d slow" % [moves.size(), seen])
	harness._ok("H870 probe ran", true)
