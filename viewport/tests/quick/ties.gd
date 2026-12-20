extends RefCounted
## H343 / T63: tied faces show a teal chain at the joint (drafts first, G01; visible only when
## selected or hovered; lock-click on new tie; red crumble when broken; preference tunables).

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Preferences := preload("res://preferences.gd")
const Ties := preload("res://ties.gd")
const Followers := preload("res://followers.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("ties",
		harness._plank(1, Vector3(0, 0, 0), Vector3(100, 60, 20))
		+ harness._plank(2, Vector3(200, -40, 0), Vector3(20, 140, 100)))
	await harness._view(Vector3(140, 30, 30), 35, -28, 0.9)

	var b1 := harness.id("b1")
	var b2 := harness.id("b2")

	# 1. Make a fit with Push/Pull (with artificial worker delay to test draft-first G01)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 30, 10), 8)
	await harness._press()
	await harness._drag_to(Vector3(200, 30, 20), 10)
	m.doc.test_delay_ms = int(1000 * harness._test_slack)   # under load two frames can outlast a short delay
	await harness._press()
	await harness._frames(2)
	harness._ok("drafts first: fitting b1 to b2 shows a draft tie chain before FreeCAD answers (G01)",
		m.doc.ops.back().type == "fit" and m.pres.ties.draft_count() == 1 and m.pres.ties.visible_count() == 1,
		[m.doc.ops.back(), m.pres.ties.draft_count(), m.pres.ties.visible_count()])
	m.doc.test_delay_ms = 0
	await harness._wait_wave()
	harness._ok("confirmed fit promotes the draft tie to a live tie",
		m.pres.ties.live_count() == 1 and m.pres.ties.draft_count() == 0,
		[m.pres.ties.live_count(), m.pres.ties.draft_count()])

	# 2. After lock-click finishes, chain is hidden when nothing is selected or hovered,
	#    and shown when either the tied board or its target is selected or hovered.
	m.sel.set_selection([])
	m.sel.hover_body = ""
	m.pres.step_waves(float(Ties.lock_ms) / 1000.0 + 0.1)
	harness._ok("chain hides after lock-click when neither board is selected or hovered",
		m.pres.ties.visible_count() == 0, [m.pres.ties.visible_count()])

	m.sel.set_selection([b1])
	m.pres.step_waves(0.02)
	var shots_dir := OS.get_environment("TIE_SHOTS_DIR")
	if not shots_dir.is_empty():
		await harness._key(KEY_SPACE)
		await harness._view(Vector3(165, 30, 28), 35, -28, 0.55)
		await harness._mouse_to(Vector3(0, -120, 0))
		await harness._frames(2)
		DirAccess.make_dir_recursive_absolute(shots_dir)
		await RenderingServer.frame_post_draw
		m.get_viewport().get_texture().get_image().save_png(shots_dir.path_join("tie_chain_selected.png"))
	harness._ok("chain shows when the tied board is selected",
		m.pres.ties.visible_count() == 1, [m.pres.ties.visible_count()])

	m.sel.set_selection([])
	m.sel.hover_body = b2
	m.pres.step_waves(0.02)
	harness._ok("chain shows when the target board is hovered",
		m.pres.ties.visible_count() == 1, [m.pres.ties.visible_count()])

	# 3. Preferences tunables TIE_LOCK_MS and TIE_CRUMBLE_MS apply live.
	m._apply_preferences({"tuning": {"TIE_LOCK_MS": 200, "TIE_CRUMBLE_MS": 2000}})
	harness._ok("TIE_LOCK_MS and TIE_CRUMBLE_MS update live from preferences",
		Ties.lock_ms == 200 and Ties.crumble_ms == 2000, [Ties.lock_ms, Ties.crumble_ms])

	var push_eval := Followers.evaluate_push(b2, Vector3(220, 30, 10), Vector3(1, 0, 0), 15.0, {
		"fits": m.pres.ties.active_fits(),
		"has_body": func(id): return m.pres.body_tris.has(id),
		"triangles": func(id): return m.pres.body_tris.get(id, PackedVector3Array()),
	})
	harness._ok("Followers.evaluate_push predicts fitted board b1 refitting to b2's pushed face",
		push_eval.actions.has(b1) and push_eval.actions[b1].kind == "fit"
		and push_eval.actions[b1].fits.size() == 1
		and push_eval.actions[b1].fits[0].adjust.is_equal_approx(Vector3(15, 0, 0)),
		[push_eval, m.pres.ties.active_fits()])

	# 4. Deleting the target board breaks the tie and plays a red crumble, then disappears.
	m.sel.hover_body = ""
	m.sel.set_selection([b2])
	m.sel.delete_selected()
	var want_seq := m.doc.seq
	var got := [false]
	var cb := func(s: int):
		if s >= want_seq: got[0] = true
	m.confirmed.connect(cb)
	await harness.until(func(): return got[0], 5000)
	m.confirmed.disconnect(cb)
	harness._ok("deleting the target breaks the tie and starts the red crumble",
		m.pres.ties.live_count() == 0 and m.pres.ties.crumble_count() == 1,
		[m.pres.ties.live_count(), m.pres.ties.crumble_count()])

	if not shots_dir.is_empty():
		m.pres.step_waves(0.45)
		await RenderingServer.frame_post_draw
		m.get_viewport().get_texture().get_image().save_png(shots_dir.path_join("tie_crumble_red.png"))

	m.pres.step_waves(2.2)
	harness._ok("red crumble finishes and disappears",
		m.pres.ties.crumble_count() == 0, [m.pres.ties.crumble_count()])

	m._apply_preferences(Preferences.DEFAULTS)
