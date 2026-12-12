extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 7. A rejection takes what built on it (Q7)
	await harness._fresh("reject", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(300, 150, 30), -30, -40, 1.6)
	m.doc.test_delay_ms = 600
	m.rejections.last_reject_note = ""
	m.pres.draft_layer.draft_tests.reject_next = true
	await harness._rect(Vector3(400, 0, 0), Vector3(500, 100, 0), "100,100")
	await harness._push(Vector3(450, 50, 0), Vector3(450, 50, 50), "50")
	await harness._rect(Vector3(420, 20, 50), Vector3(480, 80, 50), "60,60")
	await harness._push(Vector3(450, 50, 50), Vector3(450, 50, 70), "20", true)
	await harness._rect(Vector3(0, 300, 0), Vector3(100, 400, 0), "100,100")
	await harness._push(Vector3(50, 350, 0), Vector3(50, 350, 30), "30")
	await harness.until(func(): return m.rejections.last_reject_note != "", 5000)   # until the red wave's message (T48)
	await harness._wait_wave()
	var note: String = m.rejections.last_reject_note
	var ids: Array = m.doc.ops.map(func(o): return o["id"])
	# the pull off the rejected board makes a component with Option (A53): b3 and a1 went with it, so the last board is b4
	harness._ok("the rejected board and the 2 actions built on it go; the rest stays",
		ids == [harness.id("r1"), harness.id("pp1"), harness.id("r2"), harness.id("r4"), harness.id("nb3")] and harness._shown_ids() == [harness.id("b1"), harness.id("b4")], [ids, harness._shown_ids()])
	harness._ok("one message for all three", note.contains("2 actions that built on it"), note)
