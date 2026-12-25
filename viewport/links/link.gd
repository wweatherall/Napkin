extends RefCounted
## How the window's messages travel to the worker and back. worker_client.gd owns everything about the messages (JSON,
## checks, what waits while the link is down, reconnecting, which handler gets a reply); a link only carries whole lines,
## the same newline-ended JSON either way (docs/protocol.md). tcp_link.gd: a socket. js_link.gd: a page's Web Worker.

enum { DOWN, OPENING, UP }


## Start connecting; called again every half second while the state is DOWN.
func open(_port: int) -> void:
	pass


## Let the link work, then say how it is: DOWN, OPENING or UP.
func poll() -> int:
	return DOWN


## Send one line (its newline included). False: it didn't go.
func put(_line: String) -> bool:
	return false


## Take in what has arrived, for has_line and next_line.
func receive() -> void:
	pass


func has_line() -> bool:
	return false


func next_line() -> String:
	return ""


## The link went down: what had half arrived is no answer.
func clear() -> void:
	pass
