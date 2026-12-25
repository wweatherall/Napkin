extends RefCounted
## Confirmation and rejection waves (W01–W09), `pres.waves`: runs the shader wave front on drafts/boards, breathes while FreeCAD works, and finishes or goes red.
##
## Owned and instantiated by presenter.gd, which keeps forwarders for main.gd, save_prompts.gd and tests
## (`op_waves`, `trace_wave`, `trace_rows`, `begin_wave`, `step_waves`).
## Entry points: begin_wave, attach_wave, end_wave, step_waves, accept, reject.

signal rejection_finished(oid: String)

const Geo := preload("res://tool_geometry.gd")
const SHAFT := preload("res://hole_wave.gdshader")
const WAVE := preload("res://confirm_wave.gdshader")
const WAVE_OPAQUE := preload("res://confirm_wave_opaque.gdshader")
const WAVE_LINES := preload("res://confirm_wave_lines.gdshader")

const HOLD := 0.6  # tunable: Top of the breathing range (fraction of the wave's travel). (W07)
const REJECT_DUR := 0.6  # tunable: Seconds for the red rejection wave. (W06)
const SLOW := 0.35  # tunable: How far before the hold the front starts slowing (longer = gentler arrival). (W09)
const TAU := 0.12  # tunable: Seconds per smoothing stage while waiting. (W09)
const TAU_UP := 0.20  # tunable: Seconds per smoothing stage when speeding back up after FreeCAD accepts. (W09)
const LEAD := 0.10  # tunable: Seconds of look-ahead; cancels overshoot from the smoothing. (W09)
const AMP_COMP := 1.11  # tunable: Widens the breathing aim so the smoothed front spans BREATH_LO to HOLD. (W09)
const BREATH_W := 2.4  # tunable: Breathing speed in radians per second. (W07)
const BREATH_LO := 0.3  # tunable: Bottom of the breathing range. (W07)

const SOFTNESS := 0.05  # tunable [softness]: Width of the blurred colour front, in metres. (W03)
const CELL_SIZE := 0.016  # tunable [cell_size]: Size of the pigment cells, in metres. (W03)
const PIGMENT_STRENGTH := 0.4  # tunable [pigment_strength]: Darkness of the pigment cells. (W03)

var pres                   # presenter.gd
var op_waves := {}         # op id -> wave state
var trace_wave := ""       # test hook: record this op's front over time
var trace_rows: Array[String] = []


func _init(p) -> void:
	pres = p


func begin_wave(oid: String, origin_m: Vector3, tris: PackedVector3Array, is_new: bool, body) -> void:
	var og := Geo.m2g(origin_m)
	var reach := 0.0
	for p in tris:
		reach = maxf(reach, Geo.m2g(p).distance_to(og))
	var dur := clampf(reach / 0.7, 0.5, 1.0)  # tunable [Wave duration]: How long the front takes to cross a board. (W01)
	op_waves[oid] = {"og": og, "reach": reach, "dur": dur, "tn": 0.0,
					 "p": 0.0, "v": 1.0 / dur, "v1": 1.0 / dur,   # progress (0..1), velocity, and the first smoothing stage
					 "hraw": 0.0, "held": 0.0, "t0": 0.0, "bphase": 0.0,
					 "rt": -1.0, "state": "pending", "new": is_new, "body": body if body is String else "",
					 "bodies": [body] if body is String else body, "links": []}


func board_material(is_new: bool) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = WAVE if is_new else WAVE_OPAQUE
	var draft: StandardMaterial3D = pres.m.mat_draft
	mat.set_shader_parameter("draft_color", Color(draft.albedo_color.r, draft.albedo_color.g, draft.albedo_color.b))
	if is_new:
		mat.set_shader_parameter("draft_alpha", draft.albedo_color.a)
		mat.set_shader_parameter("softness", SOFTNESS)
	mat.set_shader_parameter("cell_size", CELL_SIZE)
	mat.set_shader_parameter("pigment_strength", PIGMENT_STRENGTH)
	mat.set_shader_parameter("reject_dur", REJECT_DUR)
	return mat


func line_material() -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = WAVE_LINES
	mat.set_shader_parameter("width_px", pres.LINE_PX * pres.m.line_scale)
	mat.set_shader_parameter("taper", pres.EDGE_TAPER)
	mat.set_shader_parameter("bias", pres.m.overlay_bias)
	mat.set_shader_parameter("softness", SOFTNESS)
	mat.set_shader_parameter("reject_dur", REJECT_DUR)
	return mat


func attach_wave(oid: String, mi: MeshInstance3D, edges: MeshInstance3D, base: Color) -> void:
	var w: Dictionary = op_waves[oid]
	var sm := board_material(w["new"])
	sm.set_shader_parameter("base_color", Color(base.r, base.g, base.b))
	var lm := line_material()
	for mat in [sm, lm]:
		mat.set_shader_parameter("origin", w["og"])
		mat.set_shader_parameter("reach", w["reach"])
		mat.set_shader_parameter("duration", w["dur"])
		mat.set_shader_parameter("from_draft", 1.0 if w["new"] else 0.0)
	w["links"] = w["links"].filter(func(l): return l[0] != mi)   # attached again (FreeCAD's answer): one link a board
	w["links"].append([mi, edges, sm, lm])
	_push_params(w)
	pres.selection_view.show_board(mi)


func attach_shaft(oid: String, draft: MeshInstance3D, tris: PackedVector3Array) -> void:
	# hole_solid emits the head and bottom cap centres first in each triangle pair.
	# Read them per instance so mirrored and rotated siblings get their own direction.
	if tris.size() < 6: return
	var head := Geo.m2g(tris[0])
	var shaft := Geo.m2g(tris[3]) - head
	if shaft.length_squared() < 1e-14: return
	var mat := ShaderMaterial.new()
	mat.shader = SHAFT
	mat.render_priority = 5
	mat.set_shader_parameter("head", head)
	mat.set_shader_parameter("axis_over_length", shaft / shaft.length_squared())
	# Keep the overlay alive for the whole wave even when sync retires the prediction early.
	var overlay := MeshInstance3D.new()
	overlay.mesh = draft.mesh
	overlay.material_override = mat
	overlay.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	pres.drafts_root.add_child(overlay)
	draft.set_meta("covered", true)
	pres.selection_view.show_board(draft)
	var w: Dictionary = op_waves[oid]
	if not w.has("shafts"): w.shafts = []
	w.shafts.append(overlay)


func _push_params(w: Dictionary) -> void:
	for overlay in w.get("shafts", []):
		if not is_instance_valid(overlay): continue
		overlay.material_override.set_shader_parameter("progress", w.p)
		overlay.material_override.set_shader_parameter("returning", -1.0 if w.rt < 0 else smoothstep(0.0, 1.0, w.rt / REJECT_DUR))
	var keep := []
	for l in w["links"]:
		if not is_instance_valid(l[0]): continue
		keep.append(l)
		for mat in [l[2], l[3]]:
			mat.set_shader_parameter("t", w["p"] * w["dur"])
			mat.set_shader_parameter("tn", w["tn"])
			mat.set_shader_parameter("reject_t", -1.0 if w["rt"] < 0.0 else smoothstep(0.0, 1.0, w["rt"] / REJECT_DUR) * REJECT_DUR)
			mat.set_shader_parameter("held", w["held"])
			mat.set_shader_parameter("bphase", w["bphase"])
	w["links"] = keep


func end_wave(oid: String) -> void:
	if not op_waves.has(oid): return
	for overlay in op_waves[oid].get("shafts", []):
		if is_instance_valid(overlay): overlay.queue_free()
	var links: Array = op_waves[oid]["links"]
	op_waves.erase(oid)
	for l in links:
		if is_instance_valid(l[0]): pres.selection_view.show_board(l[0])


func running(mi: MeshInstance3D) -> Array:
	"""The newest running wave's materials on this board, [faces, edges], or [] when no wave runs on it."""
	var found := []
	for oid in op_waves:
		for l in op_waves[oid]["links"]:
			if l[0] == mi: found = [l[2], l[3]]
	return found


func has_wave(oid: String) -> bool:
	return op_waves.has(oid)


func accept(oid: String) -> void:
	var wave = op_waves.get(oid)
	if wave != null and wave.state == "pending":
		wave.state = "ok"


func reject(oid: String, root := "") -> bool:
	if not has_wave(oid): return false
	var wave: Dictionary = op_waves[oid]
	wave.state = "rejected"
	if not root.is_empty():
		wave.dependent = true
		wave.root = root
	return true


func waits_for_root(oid: String) -> bool:
	var wave: Dictionary = op_waves[oid]
	return wave.get("dependent", false) and has_wave(wave.root)


func step_waves(delta: float) -> void:
	"""One frame of every wave: run, ease into the hold, breathe while FreeCAD works, finish or go red."""
	for oid in op_waves.keys():
		if not op_waves.has(oid): continue          # removed this frame along with a rejection it built on
		var w: Dictionary = op_waves[oid]
		var v0: float = 1.0 / w["dur"]
		w["tn"] += delta
		var parking: bool = w["state"] == "pending" or (w["state"] == "rejected" and w["rt"] < 0.0)
		var breathing: bool = w["bphase"] > 0.0
		# where the front wants to be: run free, ease to HOLD, then glide between BREATH_LO and HOLD
		var vdes := v0
		if parking:
			var goal: float = HOLD
			if w["state"] == "pending" and breathing:
				var mid := (HOLD + BREATH_LO) * 0.5
				goal = mid + (HOLD - mid) * AMP_COMP * cos(w["bphase"])   # zero slope at the start

			elif w["state"] == "rejected" and breathing:
				goal = w["p"]                                       # rejected mid-breath: settle where it is
			# aim from slightly ahead (LEAD) so the smoothing delay doesn't make it overshoot
			vdes = v0 * clampf((goal - (w["p"] + LEAD * w["v"])) / SLOW, -1.0, 1.0)
		var tau := TAU_UP if w["state"] == "ok" else TAU
		# two smoothing stages: v1 follows the command, v follows v1.
		# speed AND acceleration stay continuous, so there's no corner (no thud) anywhere.
		var k := 1.0 - exp(-delta / tau)
		w["v1"] += (vdes - w["v1"]) * k
		w["v"] += (w["v1"] - w["v"]) * k
		w["p"] += w["v"] * delta
		var stopped: bool = parking and absf(w["v"]) < 0.15 * v0
		if w["state"] == "pending" and (breathing or stopped):
			w["bphase"] += BREATH_W * delta                         # phase clock starts once the front has settled
		if w["state"] == "rejected":
			if w["rt"] >= 0.0 or stopped:
				w["rt"] = maxf(w["rt"], 0.0) + delta     # red wave eases in/out (smoothstep in _push_params)
		_push_params(w)
		if trace_wave != "" and oid == trace_wave:
			trace_rows.append("%.4f,%.6f,%.6f,%.4f,%s" % [w["tn"], w["p"], w["v"], w["reach"], w["state"]])
		if w["state"] == "ok" and w["p"] > 1.25:
			end_wave(oid)
		elif w["state"] == "rejected" and w["rt"] > REJECT_DUR + 0.1:
			rejection_finished.emit(oid)
