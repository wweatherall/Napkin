extends RefCounted
## FreeCAD worker process lifecycle (T6, W13): probes or starts the shared or private worker, watches and restarts it, and shuts it down on quit.
##
## `--freecad=`, `--worker=`, `--worker-log=`, `--shared-port=` override its paths. `worker_identity` hashes the
## worker scripts (must match serve.py:worker_identity); `probe_worker` / `worker_of` share only if
## the worker's protocol is at least MIN_PROTOCOL and its hash matches (otherwise starts a private worker, at most WORKER_MAX_RESTARTS/min). `shutdown_worker` sends
## `bye` for shared, `quit` then kill for private. Every start passes `-u`/`-s` with Napkin's own FreeCAD config
## (`user://freecad/`, seeded once from the macOS FreeCAD profile and never written back; a test's out folder), so no
## freecadcmd Napkin runs can change William's FreeCAD settings (H208).
## Entry points: pick_worker, resolve_port, watch_worker, shutdown_worker, worker_identity, worker_of, log_worker, say_worker.

# The oldest worker protocol this window speaks (docs/protocol.md). The worker's PROTOCOL_VERSION (serve.py) is the
# only version number: the merge numbers it (tools/number_protocol.py) with every message change and this stays put. Raise it only on a break an older
# worker can't serve (a message or field this window needs removed or changed in meaning).
const MIN_PROTOCOL := 44

# ---------------- the FreeCAD worker (T6) ----------------
# Napkin starts its own worker (freecadcmd worker/replay.py) on a free port, watches it, and starts it
# again if it stops; the request that was lost with it is sent again. On quit the worker saves and stops.
const FREECAD_CANDIDATES := ["/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd",
	"/Applications/FreeCAD.app/Contents/Resources/bin/FreeCADCmd", "/Applications/FreeCAD.app/Contents/MacOS/freecadcmd",
	"/Applications/FreeCAD.app/Contents/MacOS/FreeCADCmd", "/usr/bin/freecadcmd", "/usr/local/bin/freecadcmd"]
const MessageCheck := preload("res://message_check.gd")
const WORKER_MAX_RESTARTS := 5  # tunable: Worker restarts allowed in a minute before Napkin gives up and says so. (A27)
var freecad_path := ""
var worker_script := ""
var worker_log := ""
var worker_port := -1
var worker_pid := -1                # -1: not ours (tests pass --port), or given up
var _port_file := ""                # tests: where our worker reports the port it bound (T47)
var _worker_restarts: Array = []
var _worker_check := 0.0
var _worker_shut := false
var _warned_freecad_seed := false
const Status := preload("res://status.gd")
const MismatchLog := preload("res://mismatch_log.gd")

var m: Node
var status: Status
var _mismatch_log: MismatchLog


func _init(window: Node, status_line: Status = null, mismatch_log: MismatchLog = null) -> void:
	m = window
	status = status_line
	_mismatch_log = mismatch_log


func new_message_check() -> MessageCheck:
	return MessageCheck.new(m.test_mode, _message_mismatch)


func _message_mismatch(issue: String, message) -> void:
	if m.test_mode:
		push_error("NAPKIN message mismatch: " + issue)
		if m.is_inside_tree(): m.get_tree().quit(1)
		return
	var model = message.get("model", m.doc.model_path) if message is Dictionary else m.doc.model_path
	_mismatch_log.record_message(str(model), issue)


func _free_port(from: int) -> int:
	for p in range(from, from + 100):
		var srv := TCPServer.new()
		if srv.listen(p, "127.0.0.1") == OK:
			srv.stop()
			return p
	return from


static func _sh(s: String) -> String:
	return "'" + s.replace("'", "'\\''") + "'"


# One FreeCAD worker serves every window (W13): each window has its own document, and a model is open in one
# window at a time. A window uses the worker on SHARED_PORT if it runs the same worker script; else it starts it
# there; a different version (say the repo and the built app at once) gets a worker of its own. Tests never share.
var SHARED_PORT := 7878             # --shared-port=N: another one (to try windows sharing next to a running app)
const SHARED_IDLE_EXIT := 10        # seconds the shared worker waits after the last window leaves
var shared_worker := false
var _down_since := -1.0
var _gave_up := false


static func find_freecad() -> String:
	"""FreeCAD's command-line program, looked for in the places tools/find_programs.py does; "" if there is none."""
	var places: Array = [OS.get_environment("NAPKIN_FREECAD")] + FREECAD_CANDIDATES.slice(0, 4)
	var dev := OS.get_environment("HOME").path_join("dev")
	if DirAccess.dir_exists_absolute(dev):
		var unpacked := Array(DirAccess.get_directories_at(dev)).filter(func(n: String) -> bool: return n.begins_with("freecad-"))
		unpacked.sort_custom(func(a: String, b: String) -> bool: return a.naturalnocasecmp_to(b) > 0)
		places += unpacked.map(func(n: String) -> String: return dev.path_join(n).path_join("usr/bin/freecadcmd"))
	for place: String in places + FREECAD_CANDIDATES.slice(4):
		if place != "" and FileAccess.file_exists(place): return place
	return ""


func _worker_files() -> void:
	if freecad_path == "": freecad_path = find_freecad()
	if worker_script == "":
		worker_script = m._beside_project("worker/replay.py")


func worker_identity() -> String:
	"""Match serve.py: hash the worker .py files in name order, excluding tests."""
	var folder := worker_script.get_base_dir()
	var names: Array = Array(DirAccess.get_files_at(folder)).filter(
		func(n: String) -> bool: return n.ends_with(".py") and not n.begins_with("test_"))
	if names.is_empty(): return ""
	names.sort()
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_MD5)
	for n in names:
		ctx.update(FileAccess.get_file_as_bytes(folder.path_join(n)))
	return ctx.finish().hex_encode()


func _port_free(p: int) -> bool:
	var srv := TCPServer.new()
	if srv.listen(p, "127.0.0.1") != OK: return false
	srv.stop()
	return true


func probe_worker(p: int) -> String:
	"""Ask whatever listens on port p who it is: the worker's script hash, or "" if it isn't a Napkin worker
	this window can use (worker_of)."""
	return worker_of(hello(p, MIN_PROTOCOL), p)


func worker_of(r, p: int) -> String:
	"""A hello reply's worker hash, or "": not a Napkin worker, or one older than MIN_PROTOCOL
	(then it's treated like a different worker: this window starts its own, and says why)."""
	if typeof(r) != TYPE_DICTIONARY or r.get("app", "") != "napkin": return ""
	if int(r.get("protocol", 0)) < MIN_PROTOCOL:
		print("NAPKIN the worker on port %d speaks protocol %s, this window needs %d or newer: not sharing it" % [p, str(r.get("protocol", "none")), MIN_PROTOCOL])
		return ""
	return String(r.get("worker", ""))


func hello(p: int, min_protocol := 0):
	"""The hello reply from whatever listens on port p (a separate short-lived connection), or null."""
	var peer := StreamPeerTCP.new()
	if peer.connect_to_host("127.0.0.1", p) != OK: return null
	var t0 := Time.get_ticks_msec()
	var buf := PackedByteArray()
	var sent := false
	var request := {"cmd": "hello"}
	while Time.get_ticks_msec() - t0 < 3000:
		peer.poll()
		var st := peer.get_status()
		if st == StreamPeerTCP.STATUS_ERROR or st == StreamPeerTCP.STATUS_NONE: return null
		if st == StreamPeerTCP.STATUS_CONNECTED:
			if not sent:
				peer.put_data((JSON.stringify(request) + "\n").to_utf8_buffer()); sent = true
			var n := peer.get_available_bytes()
			if n > 0:
				buf.append_array(peer.get_data(n)[1])
				var end := buf.find(10)
				if end >= 0:
					var r = JSON.parse_string(buf.slice(0, end).get_string_from_utf8())
					peer.disconnect_from_host()
					if r is Dictionary and r.get("app") == "napkin" \
							and int(r.get("protocol", 0)) >= min_protocol:
						var checker := new_message_check()
						checker.request(request)
						if not checker.reply(r): return null
					return r
		OS.delay_msec(10)
	peer.disconnect_from_host()
	return null


func pick_worker() -> int:
	_worker_files()
	if m.test_mode:                                   # tests: a worker of their own, on a port it picks itself (T47)
		_start_worker()
		return worker_port
	var mine := worker_identity()
	if _port_free(SHARED_PORT):
		shared_worker = true
		worker_port = SHARED_PORT
		_start_worker()
	elif probe_worker(SHARED_PORT) == mine and mine != "":
		shared_worker = true                       # another window's worker: use it
		worker_port = SHARED_PORT
		print("NAPKIN sharing the worker on port %d" % SHARED_PORT)
	else:
		worker_port = _free_port(SHARED_PORT + 1)   # something else (or another version) has the port
		_start_worker()
	return worker_port


func _freecad_config_args(folder: String, source: String = "") -> PackedStringArray:
	if DirAccess.make_dir_recursive_absolute(folder) != OK:
		log_worker("couldn't create the FreeCAD config folder: %s" % folder)
		return []
	var user_cfg := folder.path_join("user.cfg")
	if source != "" and not FileAccess.file_exists(user_cfg):
		# Stage the seed beside the destination so a failed copy cannot leave a partial user.cfg.
		var seed := folder.path_join("user.cfg.seed-%d" % OS.get_process_id())
		var copied := DirAccess.copy_absolute(source, seed) == OK
		if copied and not FileAccess.file_exists(user_cfg):
			copied = DirAccess.rename_absolute(seed, user_cfg) == OK
		if FileAccess.file_exists(seed):
			DirAccess.remove_absolute(seed)
		if not copied and not _warned_freecad_seed:
			_warned_freecad_seed = true
			log_worker("couldn't copy FreeCAD user.cfg; using FreeCAD defaults", false)
	return ["-u", user_cfg, "-s", folder.path_join("system.cfg")]


func _start_worker() -> void:
	if freecad_path == "": freecad_path = find_freecad()
	if worker_script == "":
		worker_script = m._beside_project("worker/replay.py")
	if worker_log == "":
		worker_log = ProjectSettings.globalize_path("user://worker.log")
	if freecad_path == "" or not FileAccess.file_exists(worker_script):
		say_worker("✗ couldn't find FreeCAD's command-line program (freecadcmd) or worker/replay.py")
		worker_pid = -1
		return
	var config_folder := ProjectSettings.globalize_path("user://freecad")
	var config_source := ""
	if m.test_mode:
		config_folder = m.doc.out_dir.path_join("freecad")
	elif OS.get_name() == "macOS":
		config_source = OS.get_environment("HOME").path_join("Library/Preferences/FreeCAD/v1-1/user.cfg")
	var args := _freecad_config_args(config_folder, config_source)
	if args.is_empty():
		worker_pid = -1
		return
	# The bundled macro runs directly, so FreeCAD cannot cache the entry point inside the signed app.
	var macro := worker_script.get_basename() + ".FCMacro"
	args.append(macro if FileAccess.file_exists(macro) else worker_script)
	# a test's worker binds port 0 and writes the port the system gave it to a file: two test runs at once can't
	# pick the same port before either binds it (T47). The app's workers keep their known ports (W13).
	var port_file := ""
	if m.test_mode:
		port_file = OS.get_temp_dir().path_join("napkin-worker-%d.port" % OS.get_process_id())
		DirAccess.remove_absolute(port_file)
		worker_port = 0
	var strict := "1" if m.test_mode else "0"
	var mismatch_log := "" if m.test_mode else ProjectSettings.globalize_path(MismatchLog.LOG_PATH)
	if OS.get_name() == "Windows":
		OS.set_environment("SERVE_MESSAGE_TEST", strict)
		OS.set_environment("SERVE_MISMATCH_LOG", mismatch_log)
		OS.set_environment("SERVE_PORT", str(worker_port))
		OS.set_environment("SERVE_PORT_FILE", port_file)
		worker_pid = OS.create_process(freecad_path, args)
	else:
		var command := ("SERVE_PORT=%d SERVE_PORT_FILE=%s SERVE_IDLE_EXIT=%d"
			+ " SERVE_MESSAGE_TEST=%s SERVE_MISMATCH_LOG=%s exec \"$@\" >> %s 2>&1") % [
			worker_port, _sh(port_file), SHARED_IDLE_EXIT, strict, _sh(mismatch_log), _sh(worker_log)]
		var shell_args := PackedStringArray(["-c", command, "napkin-worker", freecad_path])
		shell_args.append_array(args)
		worker_pid = OS.create_process("/bin/sh", shell_args)   # never outlives its windows
	_port_file = port_file
	if port_file != "" and m.client != null:           # a restarted worker: wait for its new port
		worker_port = _await_port_file()
		m.client.port = worker_port
	print("NAPKIN worker pid %d %s: %s (log %s)" % [worker_pid, "port pending" if worker_port == 0 else
		"on port %d" % worker_port, worker_script, worker_log])


func resolve_port(port: int) -> int:
	if port == 0 and _port_file != "":
		worker_port = _await_port_file()           # the worker has been starting while the window was built
		return worker_port
	return port


func _await_port_file() -> int:
	"""Tests only: wait for the worker to report the port it bound (it starts in about a second)."""
	var path := _port_file
	var t0 := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 60000:
		if FileAccess.file_exists(path):
			var p := int(FileAccess.get_file_as_string(path).strip_edges())
			DirAccess.remove_absolute(path)
			if p > 0:
				print("NAPKIN worker on port %d" % p)
				return p
		if worker_pid > 0 and not OS.is_process_running(worker_pid): break
		OS.delay_msec(20)
	push_error("NAPKIN the worker didn't report its port: see %s" % worker_log)
	return -1


func watch_worker(delta: float) -> void:
	_worker_check -= delta
	if _worker_check > 0.0: return
	_worker_check = 1.0
	if shared_worker:
		# whoever started it, it's everyone's: when it's gone and its port is free, this window starts it again
		if m.client.connected:
			_down_since = -1.0; return
		var now_s := Time.get_ticks_msec() / 1000.0
		if _down_since < 0.0: _down_since = now_s
		if now_s - _down_since < 1.5 or not _port_free(worker_port) or _gave_up: return
		_down_since = -1.0
	elif worker_pid <= 0 or OS.is_process_running(worker_pid):
		return
	if not _can_restart():
		say_worker("✗ the FreeCAD worker keeps stopping - see %s" % worker_log)
		worker_pid = -1
		_gave_up = true
		return
	say_worker("✗ the FreeCAD worker stopped - starting it again")
	_start_worker()


func _can_restart() -> bool:
	var now := Time.get_ticks_msec()
	_worker_restarts = _worker_restarts.filter(func(t): return now - t < 60000)
	_worker_restarts.append(now)
	return _worker_restarts.size() <= WORKER_MAX_RESTARTS


func say_worker(txt: String) -> void:
	if status != null:
		status.worker_message(txt)


func shutdown_worker() -> void:
	if _worker_shut: return
	_worker_shut = true
	if shared_worker:
		# other windows may be using it: hand back this window's model (saved first) and leave it running;
		# it stops by itself a few seconds after the last window has gone
		if m.client.connected:
			m.client.send({"cmd": "bye"})
			var t0 := Time.get_ticks_msec()
			while m.client.connected and Time.get_ticks_msec() - t0 < 4000:
				var up: bool = m.client.poll_link()
				if m.client.read_replies(false, "bye") or not up: break
				OS.delay_msec(20)
		return
	if worker_pid <= 0 or not OS.is_process_running(worker_pid): return
	m.client.send({"cmd": "quit"})            # it saves anything pending, then stops
	var t0 := Time.get_ticks_msec()
	while OS.is_process_running(worker_pid) and Time.get_ticks_msec() - t0 < 4000:
		m.client.poll_link()
		m.client.read_replies(false)
		OS.delay_msec(50)
	m.client.read_replies(false)
	if OS.is_process_running(worker_pid):
		OS.kill(worker_pid)
	worker_pid = -1


func log_worker(line: String, to_console := true) -> void:
	"""A line in worker.log from this window."""
	if to_console: print("NAPKIN " + line)
	if worker_log == "": return
	var f := FileAccess.open(worker_log, FileAccess.READ_WRITE) if FileAccess.file_exists(worker_log) else FileAccess.open(worker_log, FileAccess.WRITE)
	if f == null: return
	f.seek_end()
	f.store_line("NAPKIN %s %s" % [Time.get_datetime_string_from_system(), line])
