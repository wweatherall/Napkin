extends SceneTree
## The worker's link (links/): the client sends and routes the same lines whatever carries them, and the socket link joins
## lines cut anywhere, waits while it is down and drops half a line when it goes. And play-only, which a page runs in.

const WorkerClient := preload("res://worker_client.gd")
const Commands := preload("res://commands.gd")
const Link := preload("res://links/link.gd")
const TcpLink := preload("res://links/tcp_link.gd")

var passed := 0
var failed := 0


class PageLink extends "res://links/link.gd":      # what js_link.gd does, without a page
	var state := OPENING
	var sent: Array[String] = []
	var arrived: Array[String] = []
	func poll() -> int: return state
	func put(line: String) -> bool: sent.append(line); return true
	func has_line() -> bool: return not arrived.is_empty()
	func next_line() -> String: return arrived.pop_front()
	func clear() -> void: arrived.clear()


func check(name: String, ok: bool, got = "") -> void:
	if ok: passed += 1
	else: failed += 1; print("FAIL %s  %s" % [name, got])


func _init() -> void:
	_same_lines_either_way()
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
