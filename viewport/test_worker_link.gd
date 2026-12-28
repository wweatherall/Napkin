extends SceneTree
## The worker's link (links/): the client sends and routes the same lines whatever carries them, and the socket link joins
## lines cut anywhere, waits while it is down and drops half a line when it goes. And play-only, which a page runs in.

const WorkerClient := preload("res://worker_client.gd")
const Commands := preload("res://commands.gd")
const Document := preload("res://document.gd")
const Link := preload("res://links/link.gd")
const TcpLink := preload("res://links/tcp_link.gd")

var passed := 0
var failed := 0


class PageLink extends "res://links/link.gd":      # what js_link.gd does, without a page
	var state := OPENING
	var sent: Array[String] = []
	var arrived: Array[String] = []
	var breaks := false                            # up by its state, but nothing written gets through
	func poll() -> int: return state
	func put(line: String) -> bool:
		if not breaks: sent.append(line)
		return not breaks
	func has_line() -> bool: return not arrived.is_empty()
	func next_line() -> String: return arrived.pop_front()
	func clear() -> void: arrived.clear()


func check(name: String, ok: bool, got = "") -> void:
	if ok: passed += 1
	else: failed += 1; print("FAIL %s  %s" % [name, got])


func _init() -> void:
	_same_lines_either_way()
	_a_flapping_link_sends_each_once()
	_socket_joins_lines()
	_play_only_has_no_files()
	print("WORKER LINK TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)


func _client(link: Link) -> WorkerClient:
	var c := WorkerClient.new()
	c.link = link
	return c


func _same_lines_either_way() -> void:
	var link := PageLink.new()
	var c := _client(link)
	var ups := []
	var got := []
	c.link_up.connect(func(first): ups.append(first))
	c.link_down.connect(func(): ups.append("down"))
	c.reply_handlers = {"hello": func(r): got.append(r.n)}
	c.send({"cmd": "hello", "width": 1.0 / 3.0})
	c._process(0.1)
	check("nothing goes before the link is up", link.sent.is_empty() and not c.connected)
	link.state = Link.UP
	c._process(0.1)
	check("what waited goes when it comes up", link.sent == ["{\"cmd\":\"hello\",\"width\":0.3333333333333333}\n"], link.sent)
	link.arrived.append_array(["{\"cmd\":\"hello\",\"n\":1}", "{\"cmd\":\"hello\",\"n\":2}"])
	c._process(0.1)
	check("replies are routed in order", got == [1.0, 2.0], got)
	link.state = Link.DOWN
	c._process(0.1)
	link.state = Link.UP
	c._process(0.1)
	check("down and up again are told once each", ups == [true, "down", false], ups)
	c.free()


func _a_flapping_link_sends_each_once() -> void:
	"""H885: a link that comes up and breaks before the new worker is there, or is down when the request is made: the new
	worker gets each request once. A reload it got twice was answered twice, and the first answer thrown away."""
	for how in ["breaks as it is written", "is down"]:
		for cmd in ["open", "sync", "reload", "keep_mine"]:
			var link := PageLink.new()
			link.state = Link.UP
			var c := _client(link)
			var d := Document.new()
			d.client = c
			d.model_path = "/tmp/link.FCStd"
			c.link_up.connect(func(first): if not first: d.on_link_up())
			c.link_down.connect(d.on_link_down)
			c._process(0.1)
			d.opened = cmd != "open"
			d.ops = [{"id": "r1", "type": "rect"}]
			if cmd in ["reload", "keep_mine"]: d.outside = {"rev": 1, "unsaved": true, "freecad": true}
			if how == "is down":
				link.state = Link.DOWN
				c._process(0.1)
			link.breaks = true
			d.requests.drawing = true
			d.model_history_tree.erased.append("gone")
			match cmd:
				"open": d.send_open()
				"sync": d.sync()
				"reload": d.send_reload()
				"keep_mine": d.send_keep_mine()
			for again in 2:                       # comes up and breaks, twice over
				link.state = Link.DOWN
				c._process(0.1)
				link.state = Link.UP
				c._process(0.1)
			link.state = Link.DOWN
			c._process(0.1)
			link.breaks = false
			link.state = Link.UP
			c._process(0.1)
			var got: Array = link.sent.map(func(l): return JSON.parse_string(l))
			check("H885: the link %s: the new worker gets one %s, the latest" % [how, cmd],
				got.size() == 1 and got[0].cmd == cmd and int(got[0].seq) == d.requests.awaiting.get(cmd, -1), got.map(func(m): return [m.cmd, m.seq]))
			if cmd == "sync":
				check("H885: the link %s: a sync still says which history steps went, and starts no drawing by itself (H887)" % how,
					not got.any(func(m): return m.drawing) and got.any(func(m): return "gone" in m.oplog.removed), got)
			d.free()
			c.free()
	# What nobody sends again still waits for the link, and so does all of it before the first link; an export is over (H887).
	var link := PageLink.new()
	var c := _client(link)
	c.send({"cmd": "open"})
	link.state = Link.UP
	c._process(0.1)
	link.state = Link.DOWN
	c._process(0.1)
	c.send({"cmd": "export_glb"})
	c.send({"cmd": "set_units"})
	link.state = Link.UP
	c._process(0.1)
	check("H885: an open before the first link, and units while it is down, go when it comes up; an export doesn't (H887)",
		link.sent.map(func(l): return JSON.parse_string(l).cmd) == ["open", "set_units"], link.sent)
	c.free()


func _socket_joins_lines() -> void:
	var server := TCPServer.new()
	server.listen(0, "127.0.0.1")
	var link := TcpLink.new()
	link.open(server.get_local_port())
	var end: StreamPeerTCP = null
	for i in 200:
		if server.is_connection_available(): end = server.take_connection()
		if link.poll() == Link.UP and end != null: break
		OS.delay_msec(5)
	check("the socket comes up", end != null and link.poll() == Link.UP)
	var bytes := "{\"a\":\"½ in\"}\n{\"b\":2}\n{\"c\"".to_utf8_buffer()
	end.put_data(bytes.slice(0, 7))                       # cut inside the ½
	_receive(link, 7)
	check("half a line isn't one", not link.has_line())
	end.put_data(bytes.slice(7))
	_receive(link, bytes.size())
	check("a line cut inside a letter is whole again", link.has_line() and link.next_line() == "{\"a\":\"½ in\"}")
	check("the next one follows", link.has_line() and link.next_line() == "{\"b\":2}" and not link.has_line())
	link.clear()
	check("half a line goes when the link does", link.buf.is_empty())
	link.put("{\"cmd\":\"hello\"}\n")
	OS.delay_msec(20)
	end.poll()
	check("a line goes out as it is", end.get_utf8_string(end.get_available_bytes()) == "{\"cmd\":\"hello\"}\n")
	end.disconnect_from_host()
	for i in 200:
		if link.poll() == Link.DOWN: break
		OS.delay_msec(5)
	check("the other end gone: down", link.poll() == Link.DOWN)
	server.stop()


func _receive(link: TcpLink, until: int) -> void:
	var before := link.buf.size()
	for i in 100:
		link.poll()
		link.receive()
		if link.buf.size() >= until or (before > 0 and link.buf.size() > before and i > 5): return
		OS.delay_msec(5)


func _play_only_has_no_files() -> void:
	var save := InputEventKey.new()
	save.keycode = KEY_D
	check("D makes the drawing", Commands.for_key(save, false) == "drawing")
	var before := Commands.LIST.size()
	Commands.start_play_only()
	var left := Commands.LIST.map(func(entry): return entry["id"])
	check("play-only takes out what opens, saves or exports", before - left.size() == 10 and Commands.listed("File").is_empty()
		and Commands.listed("Export").is_empty() and Commands.for_key(save, false) == "" and Commands.find("feedback").is_empty(), left)
	check("and leaves the rest", left.has("undo") and left.has("solid:union") and left.has("preferences"), left)
