extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const WorkerProcess := preload("res://worker_process.gd")
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


static func restart_limit_holds() -> bool:
	var worker := WorkerProcess.new(null)
	for i in range(5):
		if not worker._can_restart(): return false
	return not worker._can_restart()


func run() -> void:
	# 10. The worker stops: Napkin starts it again and carries on (A27)
	await harness._fresh("worker", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 18)))
	harness._ok("five worker restarts in a minute are allowed, the sixth is refused", restart_limit_holds())
	if m.worker.worker_pid > 0:
		var pid1: int = m.worker.worker_pid
		OS.kill(pid1)
		await harness._frames(2)
		m.doc.ops.append_array(harness._plank(9, Vector3(0, 600, 0), Vector3(50, 50, 10)))
		m.doc.restore_counters()
		m.doc.sync(); await harness._wait_confirm()
		harness._ok("a new worker took over and confirmed the next board", m.worker.worker_pid != pid1 and OS.is_process_running(m.worker.worker_pid) and harness.id("b9") in harness._shown_ids(), [m.worker.worker_pid, harness._shown_ids()])
	else:
		harness._ok("the quick test runs with its own worker (no --port)", false)
