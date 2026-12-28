extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


# The quick test's sections, in the order one session runs them; --quick-lane=N runs lane N only, in a window
# with its own worker, so tools/quicktest.sh runs the lanes side by side (T49). A section starts from _fresh, so
# any lane order works.
# A section file in tests/quick/ that isn't listed joins the lane with the fewest sections, so a new section
# needs no edit here; list it only to pin its lane or order. A listed name with no file is a failure.
# Balanced by measured median runtime (H758: lane 2 was 72.3 s mapped / 92.8 s actual vs lane 6 at 34.1 s / 45.4 s).
# Rebalanced across 6 lanes to 53.9-55.4 s mapped (1.5 s spread).
const QUICK_LANES := [
	["properties", "ties", "outside_save", "small", "previews_match", "hole_curved", "hole", "axes", "line_taper"],
	["move", "feedback", "arc", "frame_push", "groups", "circle", "faces", "hide", "press", "models"],
	["push", "level_trail", "status_line", "polygon", "worker", "profiles", "mirrorgroup", "leave_model", "small_fixes_754", "click_finish", "trackpad", "protocol"],
	["linked", "model_history_panel", "connect", "line", "registry", "surface_grid", "formula_tokens", "assembly", "assembly_app", "hash", "follow_up_bugs_1", "locks_and_retype"],
	["fillet", "grouped_undo", "rotate", "undo", "board_ties", "faceplane", "assembly_row", "curve", "preferences", "save_failure", "snap_grid", "guide_undo", "picking"],
	["tape_links", "selection", "model_history_rail", "units", "hole_tool", "rect", "variants", "reject", "wood", "tilt", "solid_tools", "guides", "snap"],
]


func run() -> void:
	harness.quick = true
	Engine.time_scale = 5.0                       # waves and breathing run 5x faster; the checks don't depend on them
	var t_start := Time.get_ticks_msec()
	await harness._wait_model()

	var lane := -1
	var only_section := ""
	var section_list := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--quick-lane="): lane = int(a.substr(13))
		elif a.begins_with("--section="): only_section = a.substr(10)
		elif a.begins_with("--sections="): section_list = a.substr(11)
	var whole_lane := only_section.begins_with("@lane/")
	only_section = only_section.trim_prefix("@lane/")
	var only_func := ""
	if ":" in only_section:                        # --section <name>:<func> runs one function of the section (H470)
		only_func = only_section.get_slice(":", 1)
		only_section = only_section.get_slice(":", 0)
	var sections: Array = []
	if section_list != "":
		for item in section_list.split(",", false):
			sections.append(item)
	elif only_section != "":
		var lanes := _lanes()
		for i in lanes.size():
			if only_section in lanes[i]:
				print("QUICK section %s belongs to lane %d" % [only_section, i + 1])
				if whole_lane: sections.append_array(lanes[i])
				break
		if whole_lane and (sections.is_empty() or only_func != ""):
			harness._ok("expected a section name for --lane-of", false, only_section)
			harness.get_tree().quit(2)
			return
		if not whole_lane: sections.append(only_section)
	else:
		for i in QUICK_LANES.size():
			if lane < 0 or lane == i + 1: sections.append_array(_lanes()[i])
	for raw_s in sections:
		var s: String = raw_s
		var shard_k := 0
		var shard_n := 0
		if "@" in s and "/" in s.get_slice("@", 1):
			var shard_spec := s.get_slice("@", 1)
			s = s.get_slice("@", 0)
			shard_k = int(shard_spec.get_slice("/", 0))
			shard_n = int(shard_spec.get_slice("/", 1))
		var path := "res://tests/quick/%s.gd" % s
		if not ResourceLoader.exists(path):
			harness._q_section = s
			harness._ok("section file exists (listed in QUICK_LANES)", false, path)
			continue
		var section = load(path).new()
		section.harness = harness
		if only_func != "":
			var funcs: Array = []
			var runnable := false
			for md in section.get_script().get_script_method_list():
				funcs.append(md["name"])
				if md["name"] == only_func and md["args"].is_empty(): runnable = true
			if not runnable:
				print("QUICK FAIL section %s has no argument-free function '%s'; its functions: %s" % [s, only_func, ", ".join(funcs)])
				harness.get_tree().quit(2)
				return
			print("QUICK section %s: running only %s()" % [s, only_func])
			harness._q_lap("%s:%s" % [s, only_func])
			await section.call(only_func)
			continue
		if shard_n > 1:
			await section.run(shard_k, shard_n)
		else:
			await section.run()

	harness._q_lap("")
	var laps := ""
	for t in harness._q_times: laps += "%s %.1f  " % [t[0], t[1] / 1000.0]
	print("QUICK timing (s): " + laps + "| opening fresh models %.1f" % (harness._q_fresh_ms / 1000.0))
	Engine.time_scale = 1.0
	print("QUICK %d passed, %d failed in %.1f s" % [harness._q[0], harness._q[1], (Time.get_ticks_msec() - t_start) / 1000.0])
	harness.get_tree().quit(1 if harness._q[1] > 0 else 0)


# QUICK_LANES plus every unlisted section file, each dealt to the lane with the fewest sections (by name, so
# every window deals them the same way).
func _lanes() -> Array:
	var lanes: Array = QUICK_LANES.duplicate(true)
	var listed: Array = []
	for l in lanes: listed.append_array(l)
	var files := Array(DirAccess.get_files_at("res://tests/quick/"))
	files.sort()
	for f in files:
		var s: String = f.trim_suffix(".remap").get_basename()
		if not f.trim_suffix(".remap").ends_with(".gd") or s in listed: continue
		var shortest := 0
		for i in lanes.size():
			if lanes[i].size() < lanes[shortest].size(): shortest = i
		lanes[shortest].append(s)
		listed.append(s)
	return lanes
