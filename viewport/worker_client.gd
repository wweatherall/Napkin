extends Node
## Newline-delimited JSON client for the FreeCAD worker (worker/replay.py).
## Reconnects on its own; queues lines until connected. Tells the app when the link goes down and comes back,
## so a request lost with a stopped worker can be sent again.
##
## Entry points: send, _process, read_replies, dispatch_reply (to the handler for its cmd; requests.gd says which counts).

const MessageCheck := preload("res://message_check.gd")
const Units := preload("res://units.gd")

signal unhandled_error(reason: String)
signal link_up(first: bool)       # connected; first = the first time since start
signal link_down

var host := "127.0.0.1"
var port := 7878
var peer := StreamPeerTCP.new()
var buf := PackedByteArray()
var pending: Array[String] = []
var message_check: MessageCheck
var reply_handlers: Dictionary = {}
var _retry := 0.0
var connected := false
var _ever := false


func start(p_port: int) -> void:
	port = p_port
	peer.connect_to_host(host, port)


func send(obj: Dictionary) -> void:
	if message_check != null and not message_check.request(obj): return
	var line := JSON.stringify(obj, "", false, true) + "\n"
	if connected and peer.put_data(line.to_utf8_buffer()) == OK:
		return
	pending.append(line)


func _process(delta: float) -> void:
	peer.poll()
	var st := peer.get_status()
	if st == StreamPeerTCP.STATUS_CONNECTED:
		if not connected:
			connected = true
			for l in pending:
				peer.put_data(l.to_utf8_buffer())
			pending.clear()
			link_up.emit(not _ever)
			_ever = true
		read_replies()
	elif st == StreamPeerTCP.STATUS_ERROR or st == StreamPeerTCP.STATUS_NONE:
		if connected:
			connected = false
			buf.clear()
			link_down.emit()
		_retry -= delta
		if _retry <= 0.0:
			_retry = 0.5
			peer = StreamPeerTCP.new()
			peer.connect_to_host(host, port)


func read_replies(dispatch := true, wait_for := "") -> bool:
	"""Read what arrived and route each whole line (dispatch_reply); true if a `wait_for` reply was among them."""
	var count := peer.get_available_bytes()
	if count > 0:
		var data := peer.get_partial_data(count)
		if data[0] == OK:
			buf.append_array(data[1])
	var found := false
	var i := buf.find(10)  # '\n'
	while i >= 0:
		var parsed = JSON.parse_string(buf.slice(0, i).get_string_from_utf8())
		buf = buf.slice(i + 1)
		if message_check != null and not message_check.reply(parsed):
			return found
		if parsed is Dictionary:
			if dispatch: dispatch_reply(parsed)
			if wait_for != "" and parsed.get("cmd") == wait_for: found = true
		i = buf.find(10)
	return found


func dispatch_reply(resp: Dictionary) -> void:
	var command = resp.get("cmd")
	if command != "hello" and not Units.has_facts(): return
	var handler: Callable = reply_handlers.get(command, Callable())
	if handler.is_valid():
		handler.call(resp)
	elif not resp.get("ok", false):
		unhandled_error.emit(str(resp.get("error", "?")))
