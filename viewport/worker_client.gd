extends Node
## Newline-delimited JSON client for the FreeCAD worker (worker/replay.py). `link` carries the lines (links/link.gd).
## Reconnects on its own; queues lines until connected, except those the window sends again (SENT_AGAIN) and exports. Tells the app when the link goes down and comes back,
## so a request lost with a stopped worker can be sent again.
##
## Entry points: send, poll_link, _process, read_replies, dispatch_reply (to the handler for its cmd; requests.gd says which counts).

const MessageCheck := preload("res://message_check.gd")
const Units := preload("res://units.gd")
const Link := preload("res://links/link.gd")
const TcpLink := preload("res://links/tcp_link.gd")

## What the window sends again when the link is back (document.gd `on_link_up`, requests.gd `send_waiting`): after the
## first link these never wait in `pending`, or the new worker would get them twice (H885).
const SENT_AGAIN := ["open", "sync", "reload", "keep_mine", "inspect_properties", "face_grid", "drawing_at", "without_step", "length"]

## An export lost with its worker is over (exports.gd says so), so it never waits for the next one either (H887).
const ENDS_WITH_THE_LINK := ["export_3mf", "export_web", "export_plans", "export_glb"]

signal unhandled_error(reason: String)
signal link_up(first: bool)       # connected; first = the first time since start
signal link_down

var port := 7878
var link: Link = load("res://links/js_link.gd").new() if OS.has_feature("web") else TcpLink.new()
var pending: Array[String] = []
var message_check: MessageCheck
var reply_handlers: Dictionary = {}
var _retry := 0.0
var connected := false
var _ever := false


func start(p_port: int) -> void:
	port = p_port
	link.open(port)


func poll_link() -> bool:
	"""Let the link work; whether it is up."""
	return link.poll() == Link.UP


func send(obj: Dictionary) -> void:
	if message_check != null and not message_check.request(obj): return
	var line := JSON.stringify(obj, "", false, true) + "\n"
	if connected and link.put(line):
		return
	if _ever and (obj.get("cmd") in SENT_AGAIN or obj.get("cmd") in ENDS_WITH_THE_LINK): return
	pending.append(line)


func _process(delta: float) -> void:
	var state := link.poll()
	if state == Link.UP:
		if not connected:
			connected = true
			for l in pending:
				link.put(l)
			pending.clear()
			link_up.emit(not _ever)
			_ever = true
		read_replies()
	elif state == Link.DOWN:
		if connected:
			connected = false
			link.clear()
			link_down.emit()
		_retry -= delta
		if _retry <= 0.0:
			_retry = 0.5
			link.open(port)


func read_replies(dispatch := true, wait_for := "") -> bool:
	"""Read what arrived and route each whole line (dispatch_reply); true if a `wait_for` reply was among them."""
	link.receive()
	var found := false
	while link.has_line():
		var parsed = JSON.parse_string(link.next_line())
		if message_check != null and not message_check.reply(parsed):
			return found
		if parsed is Dictionary:
			if dispatch: dispatch_reply(parsed)
			if wait_for != "" and parsed.get("cmd") == wait_for: found = true
	return found


func dispatch_reply(resp: Dictionary) -> void:
	var command = resp.get("cmd")
	if command != "hello" and not Units.has_facts(): return
	var handler: Callable = reply_handlers.get(command, Callable())
	if handler.is_valid():
		handler.call(resp)
	elif not resp.get("ok", false):
		unhandled_error.emit(str(resp.get("error", "?")))
