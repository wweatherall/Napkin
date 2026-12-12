extends RefCounted
## The protocol version (docs/protocol.md): the worker reports it in hello (serve.py is its only home), and a window
## shares a worker only when it is at least worker_process.gd's MIN_PROTOCOL and the worker hash matches; otherwise it
## starts its own.

const Main := preload("res://main.gd")
const MIN_PROTOCOL := preload("res://worker_process.gd").MIN_PROTOCOL
const MessageCheck := preload("res://message_check.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("protocol")
	var r = m.worker.hello(m.worker.worker_port)
	harness._ok("this window's worker says hello with a protocol this window speaks", typeof(r) == TYPE_DICTIONARY
		and int(r.get("protocol", -1)) >= MIN_PROTOCOL and m.worker.worker_of(r, m.worker.worker_port) == m.worker.worker_identity(), r)
	# a stand-in hello: the same worker hash, a protocol older than the window speaks, isn't adopted
	var mine: String = m.worker.worker_identity()
	var same := {"ok": true, "cmd": "hello", "app": "napkin", "worker": mine, "protocol": MIN_PROTOCOL}
	var newer := same.duplicate(); newer["protocol"] = MIN_PROTOCOL + 1
	var old := same.duplicate(); old["protocol"] = MIN_PROTOCOL - 1
	var none := same.duplicate(); none.erase("protocol")
	harness._ok("a worker with the same hash and the window's minimum protocol, or a newer one, is shared",
		m.worker.worker_of(same, 0) == mine and m.worker.worker_of(newer, 0) == mine and mine != "")
	harness._ok("one older than the minimum, or reporting none, is not (the window starts its own)",
		m.worker.worker_of(old, 0) == "" and m.worker.worker_of(none, 0) == "", [m.worker.worker_of(old, 0), m.worker.worker_of(none, 0)])


	var issues: Array[String] = []
	var checker := MessageCheck.new(true, func(issue, _message): issues.append(issue))
	checker.reply(r)
	var sent := checker.request({"cmd": "open"})
	var received := checker.reply({"cmd": "saved", "ok": true, "model": m.doc.model_path, "rev": false})
	harness._ok("a strict viewport rejects a request missing the open model",
		not sent and "request 'open': model expected text (missing)" in issues, issues)
	harness._ok("a strict viewport rejects a saved revision with the wrong type",
		not received and "reply 'saved': rev expected number (got bool)" in issues, issues)
