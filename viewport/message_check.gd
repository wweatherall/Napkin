extends RefCounted
## Checks top-level wire messages using the schema sent in hello by worker/protocol_spec.py.

const JSON_TYPES := {
	TYPE_NIL: "null", TYPE_BOOL: "bool", TYPE_INT: "number", TYPE_FLOAT: "number",
	TYPE_STRING: "text", TYPE_ARRAY: "list", TYPE_DICTIONARY: "object",
}

var spec: Dictionary = {}
var _startup_requests: Array[Dictionary] = []
var _awaiting_spec := true
var _strict: bool
var _report: Callable


func _init(strict: bool, report: Callable) -> void:
	_strict = strict
	_report = report


func request(message: Dictionary) -> bool:
	if _awaiting_spec:
		# Hello and open are pipelined. Check both with the advertised spec as soon as it arrives.
		_startup_requests.append(message.duplicate())
		return true
	return _check(message, "request")


func reply(message) -> bool:
	if _awaiting_spec and message is Dictionary:
		if message.get("cmd") != "hello" and not message.has("messages"):
			return _mismatch("reply 'hello': cmd expected hello (got %s)" % str(message.get("cmd")), message)
		_awaiting_spec = false
		var requests := _startup_requests
		_startup_requests = []
		var offered = message.get("messages")
		if not _valid_spec(offered):
			return _mismatch("reply 'hello': messages expected a protocol spec object", message)
		spec = offered
		for sent in requests:
			if not _check(sent, "request"): return false
	return _check(message, "reply")


func _check(message, direction: String) -> bool:
	if not message is Dictionary:
		return _mismatch(direction + ": message expected object", message)
	if spec.is_empty(): return true
	var issue := problem(message, direction)
	return issue.is_empty() or _mismatch(issue, message)


func _mismatch(issue: String, message) -> bool:
	_report.call(issue, message)
	return not _strict


static func _valid_spec(offered) -> bool:
	if not offered is Dictionary: return false
	for key in ["requests", "replies", "events", "failures", "failure_codes", "request_alternatives", "error"]:
		if not offered.get(key) is Dictionary: return false
	return true


func problem(message: Dictionary, direction: String) -> String:
	var cmd = message.get("cmd")
	var label := "%s '%s'" % [direction, str(cmd)]
	var fields
	if direction == "request":
		if not cmd is String: return "request: cmd expected text"
		fields = spec.requests.get(cmd)
	elif cmd is String and spec.events.has(cmd):
		fields = spec.events[cmd]
	elif message.get("ok") is bool and message.ok == false:
		fields = spec.failures.get(cmd, spec.error)
		var cases = spec.failure_codes.get(cmd)
		if cases is Dictionary: fields = cases.get(message.get("error"), fields)
	else:
		fields = spec.replies.get(cmd)
	if fields == null: return "%s: cmd expected a known %s" % [label, direction]
	if not fields is Dictionary: return "%s: fields expected a protocol spec object" % label
	for field in fields:
		var rule = fields[field]
		if not rule is String: return "%s: %s expected a protocol type" % [label, field]
		var optional: bool = rule.begins_with("?")
		var expected: String = rule.substr(1) if optional else rule
		if not message.has(field):
			if not optional:
				return "%s: %s expected %s (missing)" % [label, field, expected.replace("|", " or ")]
		else:
			var actual: String = JSON_TYPES.get(typeof(message[field]), "non-JSON value")
			if actual != expected and actual not in expected.split("|"):
				return "%s: %s expected %s (got %s)" % [label, field, expected.replace("|", " or "), actual]
	for field in message:
		if not fields.has(field): return "%s: %s expected no such field" % [label, field]
	if direction == "request":
		var alternatives = spec.request_alternatives.get(cmd, [])
		if alternatives is Array:
			for options in alternatives:
				if options is Array and not options.any(func(field) -> bool: return message.has(field)):
					return "%s: %s expected at least one field (missing)" % [label, " or ".join(options)]
	return ""
