extends "res://links/link.gd"
## The worker over a socket on this computer: a stream of bytes, cut into lines here.

var host := "127.0.0.1"
var peer := StreamPeerTCP.new()
var buf := PackedByteArray()


func open(port: int) -> void:
	peer = StreamPeerTCP.new()
	peer.connect_to_host(host, port)


func poll() -> int:
	peer.poll()
	match peer.get_status():
		StreamPeerTCP.STATUS_CONNECTED: return UP
		StreamPeerTCP.STATUS_CONNECTING: return OPENING
	return DOWN


func put(line: String) -> bool:
	return peer.put_data(line.to_utf8_buffer()) == OK


func receive() -> void:
	var count := peer.get_available_bytes()
	if count <= 0: return
	var data := peer.get_partial_data(count)
	if data[0] == OK: buf.append_array(data[1])


func has_line() -> bool:
	return buf.find(10) >= 0      # '\n'


func next_line() -> String:
	var i := buf.find(10)
	var line := buf.slice(0, i).get_string_from_utf8()
	buf = buf.slice(i + 1)
	return line


func clear() -> void:
	buf.clear()
