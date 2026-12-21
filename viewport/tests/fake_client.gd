extends RefCounted
## One outbox per test client. Snapshot nested ops at send time, as the real link
## writes immediately even when a test delays the worker's reply.
var sent: Array = []
var connected := true
var _drained := 0


func send(request: Dictionary) -> void:
	sent.append(request.duplicate(true))


func last() -> Dictionary:
	return sent.back() if not sent.is_empty() else {}


func by_cmd(cmd: String) -> Array:
	return sent.filter(func(d): return d.get("cmd", "") == cmd)


func last_of(cmd: String) -> Dictionary:
	for i in range(sent.size() - 1, -1, -1):
		if sent[i].get("cmd", "") == cmd:
			return sent[i]
	return {}


func syncs() -> Array:
	return by_cmd("sync")


func drain() -> Array:
	var out := sent.slice(_drained)
	_drained = sent.size()
	return out
