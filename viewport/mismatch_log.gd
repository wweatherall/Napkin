extends RefCounted
## Checks draft bounds against the sync result and locally parsed lengths against FreeCAD's length reply.
## Also records mismatches from the socket checker. Only a mismatch schedules a write to the app's local log.

const Geo := preload("res://tool_geometry.gd")
const MISMATCH_TOLERANCE_MM := 0.01  # tunable: Maximum difference in each board bounding box coordinate or typed length before the viewport records a mismatch. (T227)
# The sync reply rounds FreeCAD's volume to a tenth of a cubic millimetre.
const VOLUME_TOLERANCE_MM3 := 0.05
const VOLUME_REL_TOLERANCE := 1e-6

# The append runs in a child process. lockf serializes windows sharing the log.
const APPEND := """
source_root=$1
plist=$2
log=$3
shift 3
if [ -f "$source_root/viewport/project.godot" ]; then
    commit=$(git -C "$source_root" rev-parse HEAD 2>/dev/null)
else
    commit=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$plist" 2>/dev/null)
fi
case "$commit" in
    *[!a-zA-Z0-9._+-]*|'') commit=unknown ;;
esac
for row do
    printf '{"app_commit":"%s",%s\n' "$commit" "$row"
done >> "$log" 2>/dev/null
"""

const LOG_PATH := "user://mismatches.jsonl"
const MAX_LENGTH_CHECKS := 64

var test_path := ""
var force_next := false  # P02: active only with the test's own log path
var _rows := PackedStringArray()
# Negative IDs keep diagnostic replies separate from MeasureBox's interactive fallback.
var _length_id := 0
var _length_checks := {}


func enabled(test_mode: bool) -> bool:
	return not test_mode or not test_path.is_empty()


static func model_bounds(render_bounds: AABB) -> Array:
	var a := Geo.g2m(render_bounds.position)
	var b := Geo.g2m(render_bounds.end)
	var lo := a.min(b)
	var hi := a.max(b)
	return [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z]


func compare_boards(model: String, drafts: Dictionary, statuses: Array, boards: Array) -> void:
	if drafts.is_empty(): return
	var confirmed := {}
	for board in boards:
		confirmed[board.id] = board
	var superseded := {}
	# A sync may land several actions together. Its boards describe the final state, so
	# only the last draft for each board can be compared, and only if nothing later changed it.
	for index in range(statuses.size() - 1, -1, -1):
		var status: Dictionary = statuses[index]
		if status.status != "ok": continue
		var pieces: Dictionary = drafts.get(status.id, {})
		for bid in pieces:
			if superseded.has(bid): continue
			var predicted: Dictionary = pieces[bid].get("prediction", {})
			if predicted.is_empty(): continue
			if not test_path.is_empty() and force_next:
				force_next = false
				predicted = predicted.duplicate(true)
				predicted.bounds_mm[0] += 1.0
			var board: Dictionary = confirmed.get(bid, {})
			var actual := {}
			if board.has("world_bbox"):
				actual["bounds_mm"] = board.world_bbox
			if predicted.has("volume_mm3") and board.has("volume_mm3"):
				actual["volume_mm3"] = board.volume_mm3
			if _board_differs(predicted, actual):
				_record(model, status.id, status["type"], predicted, actual, {"board": bid})
			superseded[bid] = true
		var changed = status.get("changed")
		if changed is Array:
			for bid in changed:
				superseded[bid] = true


func verify_length(client, model: String, action: Dictionary, texts: Array, unit: String, predicted: Array, dashed_fractions := false) -> void:
	if not client.connected: return
	_length_id -= 1
	if _length_checks.size() >= MAX_LENGTH_CHECKS:
		_length_checks.erase(_length_checks.keys()[0])  # a worker disconnect may leave unanswered checks
	_length_checks[_length_id] = {"model": model, "action": action, "texts": texts, "unit": unit, "values": predicted, "dashed_fractions": dashed_fractions}
	client.send({"cmd": "length", "request_id": _length_id, "texts": texts, "default_unit": unit, "dashed_fractions": dashed_fractions})


func on_length(resp: Dictionary) -> bool:
	var id = resp.get("request_id")
	if not (id is float or id is int) or id >= 0: return false
	var check: Dictionary = _length_checks.get(int(id), {})
	if check.is_empty(): return true
	_length_checks.erase(int(id))
	var actual = resp.get("values", [])
	if resp.get("ok", false):
		if not _numbers_differ(check.values, actual): return true
	else:
		actual = {"error": resp.get("error", "")}
	_record(check.model, check.action.id, check.action.kind, check.values, actual,
		{"texts": check.texts, "default_unit": check.unit, "dashed_fractions": check.dashed_fractions})
	return true


func _board_differs(predicted: Dictionary, actual: Dictionary) -> bool:
	if not actual.has("bounds_mm"): return true
	if _numbers_differ(predicted.bounds_mm, actual.bounds_mm): return true
	if not predicted.has("volume_mm3"): return false
	if not actual.has("volume_mm3"): return true
	var tol := volume_tolerance(float(actual.volume_mm3))
	return absf(float(predicted.volume_mm3) - float(actual.volume_mm3)) > tol


static func volume_tolerance(actual_mm3: float) -> float:
	return maxf(VOLUME_TOLERANCE_MM3, absf(actual_mm3) * VOLUME_REL_TOLERANCE)


static func _numbers_differ(predicted: Array, actual: Array) -> bool:
	if predicted.size() != actual.size(): return true
	for i in predicted.size():
		if absf(float(predicted[i]) - float(actual[i])) > MISMATCH_TOLERANCE_MM:
			return true
	return false


func record_save(model: String, rev: int, differences: Array) -> void:
	"""A save that didn't reopen the same (H281), through the same locked append as every other row."""
	_record(model, null, "save", null, null, {"rev": rev, "differences": differences})


func record_message(model: String, issue: String) -> void:
	_record(model, null, "message", null, null, {"source": "viewport", "differences": [issue]})


func _record(model: String, op_id: Variant, kind: String, predicted, actual, details: Dictionary) -> void:
	if _rows.is_empty(): _append.call_deferred()
	var row := {"time": Time.get_unix_time_from_system(), "model": model,
		"action": {"id": op_id, "kind": kind}, "predicted": predicted, "freecad": actual}
	if kind != "message" and kind != "save":
		row["tolerance_mm"] = MISMATCH_TOLERANCE_MM
	row.merge(details)
	_rows.append(JSON.stringify(row, "", true, true).substr(1))  # the child prefixes the build commit


func _append() -> void:
	var log := ProjectSettings.globalize_path(LOG_PATH if test_path.is_empty() else test_path)
	var source_root := ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	var plist := OS.get_executable_path().get_base_dir().path_join("../Info.plist").simplify_path()
	var args := PackedStringArray(["-ks", "-t", "5", log + ".lock", "/bin/sh", "-c", APPEND,
		"napkin-mismatch", source_root, plist, log])
	args.append_array(_rows)
	_rows.clear()
	OS.create_process("/usr/bin/lockf", args)
