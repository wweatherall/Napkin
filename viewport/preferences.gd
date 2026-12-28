extends RefCounted
## User preferences (I63, T111): reads, validates, watches and seeds a JSON file with default units and
## input-feel tunables. Holds no reference to Main or scene nodes; callers always pass the file path.
##
## `DEFAULTS` (`units.default` and feel tunables) and `RANGES` (`RELEASE_DEG` never below `INFER_DEG`); `load_from`
## keeps last good values for unusable files/keys; `changed_on_disk` is a stat-only poll (0.5 s Timer in main.gd);
## `write_defaults` never overwrites. Live values sit as static vars in inference.gd/tools/tool.gd and vars in camera_rig.gd.
## `layout()` lists every preference with its group and description for the Preferences window (H700).
## Entry points: load_from, changed_on_disk, write_defaults, values, layout, value_at, DEFAULTS, RANGES.

const Computer := preload("res://computer.gd")
const Units := preload("res://units.gd")
const Palette := preload("res://palette.gd")

# A preference with a few named values (I143): label -> [[value, what the window shows], ...].
const CHOICES := {
	"units.hyphens": [["first", "From the first measure typed"], ["join", "Always joins: 1 3/4"], ["subtract", "Always subtracts: 1/4"]],
	"units.spaced_hyphens": [["subtract", "Subtracts"], ["join", "Joins too"]],
	"view.double_click_face": [["drawing", "Opens the drawing it was made from"], ["grow", "Picks its neighbours, then the board"]],
	"view.closed_curves": [["smooth", "Smooth: no corner at the start"], ["corner", "Corner at the start"]],
	"view.cylinder_grid": [["even", "Even steps (pi*r to d)"], ["normal", "Normal units"]],
	"view.shading": [["carved", "Carved: slopes take their own tone"], ["plain", "Plain"]],
	"view.highlights": [["animated", "Animated"], ["instant", "Instant"]],
	"view.axes": [["quiet", "Quiet"], ["bright", "Bright"]],
	"left_hand.overlay": [["full", "Full: every key and what it does"], ["faint", "Faint: a quiet outline; what you press shows"], ["off", "Off"]],
	"ties.show_chains": [["board", "For the board I'm on"], ["all", "For every board"], ["none", "Never"]],
}

const DEFAULTS := {
	# group: Output
	"slicers": ["UltiMaker Cura", "PrusaSlicer", "OrcaSlicer", "Bambu Studio", "BambuStudio", "Creality Print"],  # [slicers; Preferences]: App names tried in this order to open a 3MF (D03: Cura first). (H546)
	# group: Units
	"units": {
		"default": null,  # tunable [units.default; Preferences]: Default display units for new models. (I63)
		"hyphens": "first",  # tunable [units.hyphens; Preferences]: What a hyphen before a fraction means (1-3/4"): set by the first measure typed in a model that shows a style (1-3/4 joins, 1 3/4 subtracts), or always the one way. Units has the switch for a model. (I143)
		"spaced_hyphens": "subtract",  # tunable [units.spaced_hyphens; Preferences]: With spaces round it (24 - 1/2), where hyphens join: it subtracts, or joins too. (I143)
	},
	# group: Ties
	# H699 (I125): how boards drawn against other boards tie to them. A switch changes what new actions do; ties
	# already made stay until untied. The worker keeps the same defaults (plane_fit.TIE_SWITCHES).
	"ties": {
		"show_chains": "board",  # tunable [ties.show_chains; Preferences]: Which boards show their ties as teal chains: the ones selected or under the pointer, every board, or none. A tie that breaks still crumbles in red. (I86, H793)
		"between_faces": true,  # tunable [ties.between_faces; Preferences]: A board drawn from one board's face to a facing board's face is tied to both: it stretches when either moves. (I125)
		"corner": true,  # tunable [ties.corner; Preferences]: A board whose corner is snapped to another board's corner follows the faces that meet there. (I125)
		"drawn_on_face": true,  # tunable [ties.drawn_on_face; Preferences]: A separate piece drawn on a face is linked to it and follows it. (I125, A61)
		"trim_follows_cutter": true,  # tunable [ties.trim_follows_cutter; Preferences]: A Trim's cut follows its cutter when the cutter moves or changes. (I125, I95)
		"copies_tie": true,  # tunable [ties.copies_tie; Preferences]: A copy made unique from a tied board keeps its ties. (I125)
		"property_edit_unties": true,  # tunable [ties.property_edit_unties; Preferences]: Editing a tied size (Properties, Push/Pull) unties that end; off, the end goes back to its face. (I125)
		# group: Move
		"move_snap_ties": true,  # tunable [ties.move_snap_ties; Preferences]: Moves stay tied to the face they snap to: a board moved flat onto another's face (or corner to corner) follows it; Untie on the right-click menu. (I125, T523)
		"move_unties": true,  # tunable [ties.move_unties; Preferences]: Moving a tied board off its face unties that end; off, such a move is refused. (I125)
		"move_preview_chains": false,  # tunable [ties.move_preview_chains; Preferences]: Move's preview of a board others are tied to: off, the tied boards ride along (as FreeCAD then moves them); on, only the moved board moves, the tied ones stay with teal chains to it and a faint outline of where they'll end up. The result is the same. (I126)
	},
	# group: Trim
	"trim": {
		"panel_seconds": 8.0,  # tunable [trim.panel_seconds; Preferences]: After Trim cuts clicked boards, how long its Cutter / Loses material panel stays up for changes (counted while the pointer is off it) before it fades. (I128, I129)
	},
	# group: Left hand
	"left_hand": {
		"keys": false,  # tunable [left_hand.keys; Preferences]: Left-hand keys: tools under the left hand, WASD to fly the camera. (T569)
		"overlay": "full",  # tunable [left_hand.overlay; Preferences]: The keys over the view: Full, Faint (a quiet outline in the same places; a key you press, a locked axis and the copy count show at full strength) or Off. (T569, H800)
	},
	# group: View
	"view": {
		"drawing_grid": true,  # tunable [view.drawing_grid; Preferences]: A faint grid on the plane you're drawing on, when it isn't the ground, from the first click until the shape is done; a plane locked with an arrow is that grid with a hint of its axis's colour. Off, a locked plane is strong lines. (T621)
		"frame_rate": false,  # tunable [view.frame_rate; Preferences]: Frames a second and the slowest frame of the last second, in the status bar; "idle" when nothing is being drawn. (H803)
		"shading": "carved",  # tunable [view.shading; Preferences]: Carved: bevels, chamfers and mouldings are toned by which way they slope, so they read without their lines. Plain: every face nearly the same white. (T577)
		"axes": "quiet",  # tunable [view.axes; Preferences]: The red, green and blue axes through the model: Quiet (thin and dusty) or Bright. Locks, guides and snaps along an axis are bright either way. (T577)
		"highlights": "animated",  # tunable [view.highlights; Preferences]: Animated: the light of a hover spreads from the pointer, a selection deepens from the click, and a pull's amber rises with it. Instant: the same colours at once, as also when the Mac's Reduce motion is on. (T578)
		"double_click_face": "drawing",  # tunable [view.double_click_face; Preferences]: A double-click on a face inside a board: opens the drawing that face was made from (a hole or a rounding shows its size, ready to type), or picks the faces round it and then the whole board. (H864)
		"face_the_drawing": false,  # tunable [view.face_the_drawing; Preferences]: Opening a step's drawing turns the view to look straight at it; off, the view stays where it is. (H864)
		"closed_curves": "smooth",  # tunable [view.closed_curves; Preferences]: A Curve closed on its start: one smooth loop all the way round (it is pulled by its control points, so it doesn't pass through them), or the curve through them with a corner where it began. Curves already drawn don't change. (H807)
		"cylinder_grid": "even",  # tunable [view.cylinder_grid; Preferences]: The grid round a whole cylinder: even steps, as many half way round as its diameter has on the ground grid, or the normal step measured on the wood. (H805)
		"scale_features": false,  # tunable [view.scale_features; Preferences]: Scale holes and roundings as well: off, a hole, a cut, a fillet and what sticks out (a tenon) keep their size and their distance from the nearer end; on, everything scales with the board. (H846)
		"sphere_on_surface": true,  # tunable [view.sphere_on_surface; Preferences]: Sphere sits on the surface (the click is the bottom, lifted by its radius); off, the click is its centre so it sits half below. (H845)
	},
	# group: Colours
	"colours": {},  # colour overrides (key -> "#RRGGBBAA"), validated against Palette.ENTRIES (H728)
	# group: Snapping
	"tuning": {
		"SNAP_PT": 14.0,  # tunable [SNAP_PT; Preferences]: Point snap radius on screen, points. (I03)
		"EDGE_PT": 8.0,  # tunable [EDGE_PT; Preferences]: Line/grid snap radius on screen, points. (I18)
		# group: Feel
		"INFER_DEG": 8.0,  # tunable [INFER_DEG; Preferences]: Drag within this many degrees of an axis's on-screen direction to stick to it. (I18)
		"RELEASE_DEG": 12.0,  # tunable [RELEASE_DEG; Preferences]: Angle at which an inferred axis lets go (bigger than INFER_DEG so it doesn't flicker). (I18)
		"DRAG_PT": 6.0,  # tunable [DRAG_PT; Preferences]: Rectangle, Push/Pull, Move: the cursor moving this far (points) with the button down makes it a drag (ends on release). (I43)
		"HOLD_MS": 300,  # tunable [HOLD_MS; Preferences]: Rectangle, Push/Pull, Move: a press held this long also counts as a drag. (I43)
		"ARC_TANGENT_PT": 28.0,  # tunable [ARC_TANGENT_PT; Preferences]: How far, on screen in points, an arc's tangent end and tangent bulge at a corner (and the same-as-last start) catch the cursor. (I88)
		"TRACKPAD_PX": 33.0,  # tunable [TRACKPAD_PX; Preferences]: Trackpad speed during orbit and pan. (I22)
		"ZOOM_STEP": 0.88,  # tunable [ZOOM_STEP; Preferences]: Zoom per notch of a mouse wheel. Smooth-scrolling mice add up to the same per notch. (I30)
		# group: Snapping
		"GRID": 10.0,  # tunable [GRID; Preferences]: Grid snap step in millimetres. Its built-in value follows the displayed grid. (I03, I03b)
		# group: Toolbar
		"TOOLBAR_ICON_PT": 30,  # tunable [TOOLBAR_ICON_PT; Preferences]: Toolbar icon size in points; the icons are redrawn and the bars grow at once when preferences.json changes. (I96, H327)
		# group: Ties
		"TIE_LOCK_MS": 280,  # tunable [TIE_LOCK_MS; Preferences]: Milliseconds the tie gesture holds before locking. (I86, H343)
		"TIE_CRUMBLE_MS": 450,  # tunable [TIE_CRUMBLE_MS; Preferences]: Milliseconds the tie crumbles when removed. (I86)
		# group: Axes
		"AXIS_GAP_FRAC": 0.15,  # tunable [AXIS_GAP_FRAC; Preferences]: Width of each negative-axis gap as a fraction of its grid step. Zero draws solid axes. (T327)
		# group: Left hand
		"FLY_SPEED": 0.8,  # tunable [FLY_SPEED; Preferences]: Camera flying speed with WASD as a fraction of camera distance per second. (T569)
	},
}

const RANGES := {
	"panel_seconds": {"min": 1, "max": 120, "int": false},
	"SNAP_PT": {"min": 2, "max": 60, "int": false},
	"EDGE_PT": {"min": 2, "max": 60, "int": false},
	"INFER_DEG": {"min": 1, "max": 30, "int": false},
	"RELEASE_DEG": {"min": 1, "max": 45, "int": false},
	"DRAG_PT": {"min": 1, "max": 40, "int": false},
	"HOLD_MS": {"min": 50, "max": 2000, "int": true},
	"ARC_TANGENT_PT": {"min": 2, "max": 80, "int": false},
	"TRACKPAD_PX": {"min": 5, "max": 200, "int": false},
	"ZOOM_STEP": {"min": 0.5, "max": 0.99, "int": false},
	"GRID": {"min": 0.1, "max": 1000, "int": false},
	"TOOLBAR_ICON_PT": {"min": 16, "max": 48, "int": true},
	"TIE_LOCK_MS": {"min": 50, "max": 1000, "int": true},
	"TIE_CRUMBLE_MS": {"min": 50, "max": 2000, "int": true},
	"AXIS_GAP_FRAC": {"min": 0, "max": 0.5, "int": false},   # H450: 0 = solid axes; 0.5 = half of each step gone
	"FLY_SPEED": {"min": 0.1, "max": 3.0, "int": false},
}

# Old pixel keys, read as pixels / line_scale (H668, H682). TOOLBAR_ICON_PX was already points (the interface scales by
# line_scale), so it is renamed, not divided.
const LEGACY_PT := {"SNAP_PX": "SNAP_PT", "EDGE_PX": "EDGE_PT", "DRAG_PX": "DRAG_PT", "ARC_TANGENT_PX": "ARC_TANGENT_PT", "TOOLBAR_ICON_PX": "TOOLBAR_ICON_PT"}
const LEGACY_SAME_UNIT := ["TOOLBAR_ICON_PX"]

var _values: Dictionary = DEFAULTS.duplicate(true)
var _has_disk_state := false
var _disk_path := ""
var _disk_exists := false
var _disk_mtime := -1
var _disk_size := -1
var _disk_md5 := ""


func load_from(path: String, line_scale := 1.0) -> Dictionary:
	"""Read and validate preferences from path. Keeps last good values (defaults before any good load)
	when the file is missing, unreadable, or a key is invalid. Returns {"values", "problems", "changed"}."""
	# Record stat before reading so a concurrent write finishing mid-read is caught on the next poll.
	var exists := FileAccess.file_exists(path)
	_has_disk_state = true
	_disk_path = path
	_disk_exists = exists
	if exists:
		_disk_mtime = FileAccess.get_modified_time(path)
		_disk_size = FileAccess.get_size(path)
		_disk_md5 = FileAccess.get_md5(path)
	else:
		_disk_mtime = -1
		_disk_size = -1
		_disk_md5 = ""
		return {"values": _values.duplicate(true), "problems": [], "changed": []}

	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		var err := FileAccess.get_open_error()
		return {
			"values": _values.duplicate(true),
			"problems": [_unreadable_problem(error_string(err), 1)],
			"changed": [],
		}
	var text := f.get_as_text()
	f.close()

	var json := JSON.new()
	var parse_err := json.parse(text)
	if parse_err != OK:
		var msg := json.get_error_message()
		if msg.is_empty():
			msg = error_string(parse_err)
		var line := json.get_error_line() + 1  # Godot's get_error_line() is 0-based
		return {
			"values": _values.duplicate(true),
			"problems": [_unreadable_problem(msg, line)],
			"changed": [],
		}

	if typeof(json.data) != TYPE_DICTIONARY:
		return {
			"values": _values.duplicate(true),
			"problems": [_unreadable_problem("expected a JSON object", 1)],
			"changed": [],
		}

	var data: Dictionary = json.data
	var problems: Array[String] = []
	for k in data:
		if k != "units" and k != "tuning" and k != "slicers" and k != "ties" and k != "trim" and k != "left_hand" and k != "colours" and k != "view":
			problems.append("preferences.json: unknown section %s" % str(k))

	var prev_units: Dictionary = _values["units"]
	var next_units: Dictionary
	if data.has("units"):
		if typeof(data["units"]) != TYPE_DICTIONARY:
			problems.append("preferences.json: units must be an object (got %s)" % _fmt_value(data["units"]))
			next_units = prev_units.duplicate(true)
		else:
			var raw_units: Dictionary = data["units"]
			for k in raw_units:
				if not DEFAULTS["units"].has(k) and k != "dashed_fractions":    # the old switch (I127) still reads
					problems.append("preferences.json: unknown units setting %s" % str(k))
			if not raw_units.has("default"):
				next_units = {"default": null}
			else:
				var raw_default = raw_units["default"]
				if raw_default == null:
					next_units = {"default": null}
				elif typeof(raw_default) == TYPE_STRING:
					var parsed := Units.parse_spec(raw_default)
					if parsed.ok:
						next_units = {"default": parsed["spec"]}
					else:
						problems.append('preferences.json: units default must be a units setting like "in-frac:1/16" (got %s)' % _fmt_value(raw_default))
						next_units = {"default": prev_units.get("default", null)}
				else:
					problems.append('preferences.json: units default must be a units setting like "in-frac:1/16" (got %s)' % _fmt_value(raw_default))
					next_units = {"default": prev_units.get("default", null)}
			for key in ["hyphens", "spaced_hyphens"]:
				var allowed: Array = CHOICES["units." + key].map(func(c): return c[0])
				var fallback = "join" if key == "hyphens" and raw_units.get("dashed_fractions") == true else DEFAULTS["units"][key]
				var raw = raw_units.get(key, fallback)     # a saved dashed_fractions: true is "always joins" (H787)
				if typeof(raw) != TYPE_STRING or not allowed.has(raw):
					problems.append("preferences.json: units %s must be one of %s (got %s)" % [key, ", ".join(allowed), _fmt_value(raw)])
					raw = prev_units[key]
				next_units[key] = raw
	else:
		next_units = DEFAULTS["units"].duplicate(true)

	var prev_tuning: Dictionary = _values["tuning"]
	var next_tuning: Dictionary
	if data.has("tuning"):
		if typeof(data["tuning"]) != TYPE_DICTIONARY:
			problems.append("preferences.json: tuning must be an object (got %s)" % _fmt_value(data["tuning"]))
			next_tuning = prev_tuning.duplicate(true)
		else:
			var raw_tuning: Dictionary = data["tuning"]
			var scale := maxf(line_scale, 1.0)
			for k in raw_tuning:
				if not DEFAULTS["tuning"].has(k) and not LEGACY_PT.has(k):
					problems.append("preferences.json: unknown setting %s" % str(k))
			var norm_tuning := raw_tuning.duplicate()
			for old_k in LEGACY_PT:
				var new_k: String = LEGACY_PT[old_k]
				if raw_tuning.has(old_k) and not raw_tuning.has(new_k):
					var v = raw_tuning[old_k]
					norm_tuning[new_k] = float(v) / scale if (typeof(v) == TYPE_INT or typeof(v) == TYPE_FLOAT) and not LEGACY_SAME_UNIT.has(old_k) else v
			next_tuning = {}
			var release_ok := true
			for k in DEFAULTS["tuning"]:
				if not norm_tuning.has(k):
					next_tuning[k] = DEFAULTS["tuning"][k]
				else:
					var checked := _check_tuning(k, norm_tuning[k])
					if checked["ok"]:
						next_tuning[k] = checked["value"]
					else:
						problems.append(checked["problem"])
						next_tuning[k] = prev_tuning[k]
						if k == "RELEASE_DEG":
							release_ok = false
			if float(next_tuning["RELEASE_DEG"]) < float(next_tuning["INFER_DEG"]):
				if release_ok:	# a RELEASE_DEG already refused has its own problem
					problems.append("preferences.json: RELEASE_DEG must be at least INFER_DEG (%s)" % _fmt_num(float(next_tuning["INFER_DEG"])))
				next_tuning["RELEASE_DEG"] = next_tuning["INFER_DEG"]	# never below INFER_DEG: an axis would let go before it sticks
	else:
		next_tuning = DEFAULTS["tuning"].duplicate(true)

	var prev_slicers: Array = _values["slicers"]
	var next_slicers: Array = prev_slicers.duplicate()
	if not data.has("slicers"):
		next_slicers = DEFAULTS["slicers"].duplicate()
	elif _slicers_ok(data["slicers"]):
		next_slicers = data["slicers"].duplicate()
	else:
		problems.append("preferences.json: slicers must be a list of app names (got %s)" % _fmt_value(data["slicers"]))

	var prev_ties: Dictionary = _values["ties"]
	var next_ties: Dictionary = DEFAULTS["ties"].duplicate()
	if data.has("ties"):
		if typeof(data["ties"]) != TYPE_DICTIONARY:
			problems.append("preferences.json: ties must be an object (got %s)" % _fmt_value(data["ties"]))
			next_ties = prev_ties.duplicate()
		else:
			for k in data["ties"]:
				if not DEFAULTS["ties"].has(k):
					problems.append("preferences.json: unknown ties setting %s" % str(k))
			for k in DEFAULTS["ties"]:
				if not data["ties"].has(k): continue
				var v = data["ties"][k]
				var allowed: Array = CHOICES.get("ties." + k, []).map(func(c): return c[0])
				if not allowed.is_empty():
					if typeof(v) == TYPE_STRING and allowed.has(v):
						next_ties[k] = v
					else:
						problems.append("preferences.json: ties %s must be one of %s (got %s)" % [k, ", ".join(allowed), _fmt_value(v)])
						next_ties[k] = prev_ties[k]
				elif typeof(v) == TYPE_BOOL:
					next_ties[k] = v
				else:
					problems.append("preferences.json: ties %s must be true or false (got %s)" % [k, _fmt_value(v)])
					next_ties[k] = prev_ties[k]

	var prev_trim: Dictionary = _values["trim"]
	var next_trim: Dictionary = DEFAULTS["trim"].duplicate()
	if data.has("trim"):
		if typeof(data["trim"]) != TYPE_DICTIONARY:
			problems.append("preferences.json: trim must be an object (got %s)" % _fmt_value(data["trim"]))
			next_trim = prev_trim.duplicate()
		else:
			for k in data["trim"]:
				if not DEFAULTS["trim"].has(k):
					problems.append("preferences.json: unknown trim setting %s" % str(k))
			for k in DEFAULTS["trim"]:
				if not data["trim"].has(k): continue
				var checked := _check_tuning(k, data["trim"][k])
				if checked["ok"]:
					next_trim[k] = checked["value"]
				else:
					problems.append(checked["problem"])
					next_trim[k] = prev_trim[k]

	var prev_left_hand: Dictionary = _values["left_hand"]
	var next_left_hand: Dictionary = DEFAULTS["left_hand"].duplicate()
	if data.has("left_hand"):
		if typeof(data["left_hand"]) != TYPE_DICTIONARY:
			problems.append("preferences.json: left_hand must be an object (got %s)" % _fmt_value(data["left_hand"]))
			next_left_hand = prev_left_hand.duplicate()
		else:
			for k in data["left_hand"]:
				if not DEFAULTS["left_hand"].has(k):
					problems.append("preferences.json: unknown left_hand setting %s" % str(k))
			for k in DEFAULTS["left_hand"]:
				if not data["left_hand"].has(k): continue
				var v = data["left_hand"][k]
				if k == "overlay":
					var allowed: Array = CHOICES["left_hand.overlay"].map(func(c): return c[0])
					if typeof(v) == TYPE_BOOL:
						next_left_hand[k] = "full" if v else "off"     # H799 saved true / false
					elif typeof(v) == TYPE_STRING and allowed.has(v):
						next_left_hand[k] = v
					else:
						problems.append("preferences.json: left_hand overlay must be one of %s (got %s)" % [", ".join(allowed), _fmt_value(v)])
						next_left_hand[k] = prev_left_hand[k]
				elif typeof(v) == TYPE_BOOL:
					next_left_hand[k] = v
				else:
					problems.append("preferences.json: left_hand %s must be true or false (got %s)" % [k, _fmt_value(v)])
					next_left_hand[k] = prev_left_hand[k]

	var prev_view: Dictionary = _values["view"]
	var next_view: Dictionary = DEFAULTS["view"].duplicate()
	if data.has("view"):
		if typeof(data["view"]) != TYPE_DICTIONARY:
			problems.append("preferences.json: view must be an object (got %s)" % _fmt_value(data["view"]))
			next_view = prev_view.duplicate()
		else:
			for k in data["view"]:
				var allowed: Array = CHOICES.get("view." + str(k), []).map(func(c): return c[0])
				if not DEFAULTS["view"].has(k):
					problems.append("preferences.json: unknown view setting %s" % str(k))
				elif not allowed.is_empty():
					if typeof(data["view"][k]) == TYPE_STRING and allowed.has(data["view"][k]):
						next_view[k] = data["view"][k]
					else:
						problems.append("preferences.json: view %s must be one of %s (got %s)" % [k, ", ".join(allowed), _fmt_value(data["view"][k])])
						next_view[k] = prev_view[k]
				elif typeof(data["view"][k]) == TYPE_BOOL:
					next_view[k] = data["view"][k]
				else:
					problems.append("preferences.json: view %s must be true or false (got %s)" % [k, _fmt_value(data["view"][k])])
					next_view[k] = prev_view[k]

	var prev_colours: Dictionary = _values.get("colours", {})
	var next_colours := {}
	if data.has("colours"):
		if typeof(data["colours"]) != TYPE_DICTIONARY:
			problems.append("preferences.json: colours must be an object (got %s)" % _fmt_value(data["colours"]))
			next_colours = prev_colours.duplicate(true)
		else:
			var raw_colours: Dictionary = data["colours"]
			var norm_colours := raw_colours.duplicate()
			# H827 (W17): linked and linked_line merged into one colour (`linked`). Preserve a custom linked_line.
			if raw_colours.has("linked_line"):
				var old_linked := str(raw_colours.get("linked", "")).to_lower()
				if not raw_colours.has("linked") or old_linked == "#1aa69947":
					norm_colours["linked"] = raw_colours["linked_line"]
				norm_colours.erase("linked_line")
			for k in norm_colours:
				var ks := String(k)
				if not Palette.has_key(ks):
					problems.append("preferences.json: unknown colour %s" % ks)
					continue
				var parsed = Palette.parse_color(norm_colours[k])
				if parsed == null:
					problems.append("preferences.json: colours %s must be a hex colour like \"#1a73e859\" (got %s)" % [ks, _fmt_value(norm_colours[k])])
					if prev_colours.has(ks):
						next_colours[ks] = prev_colours[ks]
				else:
					next_colours[ks] = Palette.to_hex(parsed)

	var changed: Array[String] = []
	for e in Palette.ENTRIES:
		var ck: String = e["key"]
		if str(prev_colours.get(ck, "")) != str(next_colours.get(ck, "")):
			changed.append("colours." + ck)
	for k in DEFAULTS["view"]:
		if prev_view[k] != next_view[k]:
			changed.append("view." + k)
	for k in DEFAULTS["trim"]:
		if _tuning_differs(k, prev_trim[k], next_trim[k]):
			changed.append("trim." + k)
	for k in DEFAULTS["left_hand"]:
		if prev_left_hand[k] != next_left_hand[k]:
			changed.append("left_hand." + k)
	for k in DEFAULTS["ties"]:
		if prev_ties[k] != next_ties[k]:
			changed.append("ties." + k)
	if next_slicers != prev_slicers:
		changed.append("slicers")
	if _units_default_differs(prev_units.get("default"), next_units.get("default")):
		changed.append("units.default")
	for key in ["hyphens", "spaced_hyphens"]:
		if prev_units[key] != next_units[key]:
			changed.append("units." + key)
	for k in DEFAULTS["tuning"]:
		if _tuning_differs(k, prev_tuning[k], next_tuning[k]):
			changed.append(k)

	_values = {"slicers": next_slicers, "units": next_units, "tuning": next_tuning, "ties": next_ties, "trim": next_trim, "left_hand": next_left_hand, "view": next_view, "colours": next_colours}
	return {
		"values": _values.duplicate(true),
		"problems": problems,
		"changed": changed,
	}


func values() -> Dictionary:
	"""The last good values, in the same shape as DEFAULTS ({slicers, units, tuning, ties})."""
	return _values.duplicate(true)


static func layout() -> Array:
	"""Every preference in DEFAULTS order (H700): {path, key, kind, range, group, description, default}. `path` is what
	write_preference takes: ["tuning", "SNAP_PT"], ["units", "default"], ["ties", "corner"] or ["slicers"]. The group
	is the last `# group: X` line above the key (Other when none); the description is its tunable marker's text.
	Both come from this file's own comments, so a key added to DEFAULTS shows up with no window code."""
	var notes := _source_notes()
	var out: Array = []
	for section in DEFAULTS:
		if section == "colours":
			for e in Palette.ENTRIES:
				out.append({
					"path": ["colours", e["key"]],
					"key": e["label"],
					"colour_key": e["key"],
					"kind": "color",
					"range": {},
					"group": "Colours",
					"subgroup": e["subgroup"],
					"description": e["label"],
					"default": Palette.to_hex(e["default"]),
				})
			continue
		var v = DEFAULTS[section]
		if typeof(v) == TYPE_DICTIONARY:
			for key in v:
				out.append(_layout_entry(section, key, v[key], notes))
		else:
			out.append(_layout_entry(section, "", v, notes))
	return out


static func value_at(values: Dictionary, path: Array) -> Variant:
	"""The value at a layout path in a values dictionary (null when absent)."""
	var v: Variant = values
	for k in path:
		if typeof(v) != TYPE_DICTIONARY or not v.has(k):
			return null
		v = v[k]
	return v


static func _layout_entry(section: String, key: String, default_value: Variant, notes: Dictionary) -> Dictionary:
	var label := _note_label(section, key)
	var note: Dictionary = notes.get(label, {})
	var kind := "list"
	var spec := {}
	if key == "":
		kind = "list"
	elif CHOICES.has(label):
		kind = "choice"
	elif typeof(default_value) == TYPE_BOOL:
		kind = "bool"
	elif section == "units":
		kind = "units"
	else:
		kind = "number"
		spec = RANGES[key]
	var path: Array = [section] if key == "" else [section, key]
	return {
		"path": path,
		"key": key if key != "" else section,
		"kind": kind,
		"range": spec,
		"group": note.get("group", "Other"),
		"description": note.get("description", ""),
		"default": default_value,
		"choices": CHOICES.get(label, []),
	}


static func _note_label(section: String, key: String) -> String:
	if key == "":
		return section
	return key if section == "tuning" else section + "." + key


static func _source_notes() -> Dictionary:
	"""Group and description per preference label, read from this file's DEFAULTS block.
	The app build ships a source copy beside its compiled pack so these comments are available there too."""
	var out := {}
	var f := FileAccess.open("res://preferences.gd", FileAccess.READ)
	if f == null:
		var path := OS.get_executable_path().get_base_dir().path_join("../Resources/preferences.gd").simplify_path()
		f = FileAccess.open(path, FileAccess.READ)
	if f == null:
		return out
	var text := f.get_as_text()
	f.close()
	var group_re := RegEx.create_from_string(r"^\s*#\s*group:\s*(.+?)\s*$")
	var marker_re := RegEx.create_from_string(r"#\s*(?:tunable\s*)?\[([^\];]+)[^\]]*\]:\s*(.+?)\s*(?:\(([^()]+)\))?\s*$")
	var group := "Other"
	var in_defaults := false
	for line in text.split("\n"):
		if line.begins_with("const DEFAULTS"):
			in_defaults = true
			continue
		if not in_defaults:
			continue
		if line.begins_with("}"):
			break
		var g := group_re.search(line)
		if g:
			group = g.get_string(1)
			continue
		var m := marker_re.search(line)
		if m:
			out[m.get_string(1).strip_edges()] = {"group": group, "description": Computer.words(m.get_string(2).replace("the Mac's", "the {computer}'s"))}
	return out


func changed_on_disk(path: String) -> bool:
	"""Cheap poll: true when path's existence, modified time, size or content differs from the last
	load_from(). Stat first; the content hash is read only when the stat says "same" (H471: a same-length
	edit within the clock's one-second step keeps mtime and size). The file is tiny, so that read is cheap."""
	var exists := FileAccess.file_exists(path)
	if not _has_disk_state:
		return exists
	if path != _disk_path:
		return _disk_exists or exists
	if exists != _disk_exists:
		return true
	if not exists:
		return false
	if FileAccess.get_modified_time(path) != _disk_mtime or FileAccess.get_size(path) != _disk_size:
		return true
	return FileAccess.get_md5(path) != _disk_md5


func write_defaults(path: String) -> Error:
	"""When path is missing, write the current values as indented JSON with tuning keys in DEFAULTS
	order and units.default (null when none is set). Never overwrites an existing file (returns ERR_ALREADY_EXISTS)."""
	if FileAccess.file_exists(path):
		return ERR_ALREADY_EXISTS
	var global_dir := ProjectSettings.globalize_path(path).get_base_dir()
	if not global_dir.is_empty():
		DirAccess.make_dir_recursive_absolute(global_dir)
	var ordered_tuning := {}
	for k in DEFAULTS["tuning"]:
		ordered_tuning[k] = _values["tuning"][k]
	var units_val: Dictionary = _values["units"].duplicate()
	var ordered_ties := {}
	for k in DEFAULTS["ties"]:
		ordered_ties[k] = _values["ties"][k]
	var payload := {
		"slicers": _values["slicers"],
		"units": units_val,
		"tuning": ordered_tuning,
		"ties": ordered_ties,
		"trim": _values["trim"].duplicate(),
		"left_hand": _values["left_hand"].duplicate(),
		"view": _values["view"].duplicate(),
		"colours": _values.get("colours", {}).duplicate(),
	}
	var text := JSON.stringify(payload, "  ", false)
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		var err := FileAccess.get_open_error()
		return err if err != OK else ERR_CANT_CREATE
	f.store_string(text + "\n")
	f.close()
	return OK


static func _unreadable_problem(msg: String, line: int) -> String:
	return "preferences.json isn't readable (%s, line %d); keeping the last good settings" % [msg, line]


static func _slicers_ok(raw: Variant) -> bool:
	if typeof(raw) != TYPE_ARRAY:
		return false
	for s in raw:
		if typeof(s) != TYPE_STRING or String(s).strip_edges().is_empty():
			return false
	return true


static func _check_tuning(key: String, raw: Variant) -> Dictionary:
	var spec: Dictionary = RANGES[key]
	var lo: float = float(spec["min"])
	var hi: float = float(spec["max"])
	var want_int: bool = spec["int"]
	var t := typeof(raw)
	if t != TYPE_INT and t != TYPE_FLOAT:
		return {"ok": false, "problem": _range_problem(key, spec, raw, false)}
	var v := float(raw)
	if is_nan(v) or is_inf(v) or v < lo or v > hi:
		return {"ok": false, "problem": _range_problem(key, spec, raw, false)}
	if want_int:
		if v != floor(v):
			return {"ok": false, "problem": _range_problem(key, spec, raw, true)}
		return {"ok": true, "value": int(round(v))}
	return {"ok": true, "value": v}


static func _range_problem(key: String, spec: Dictionary, raw: Variant, whole_only: bool) -> String:
	var kind := "whole number" if whole_only else "number"
	return "preferences.json: %s must be a %s from %s to %s (got %s)" % [
		key, kind, str(spec["min"]), str(spec["max"]), _fmt_value(raw)
	]


static func _tuning_differs(key: String, a: Variant, b: Variant) -> bool:
	if RANGES[key]["int"]:
		return int(a) != int(b)
	return absf(float(a) - float(b)) > 1e-9


static func _units_default_differs(a: Variant, b: Variant) -> bool:
	if a == null and b == null:
		return false
	if a == null or b == null:
		return true
	return String(a) != String(b)


static func format_num(v: float) -> String:
	return _fmt_num(v)


static func _fmt_num(v: float) -> String:
	if is_finite(v) and v == floor(v) and absf(v) < 1e12:
		return str(int(v))
	return str(v)


static func _fmt_value(raw: Variant) -> String:
	match typeof(raw):
		TYPE_NIL:
			return "null"
		TYPE_BOOL:
			return "true" if raw else "false"
		TYPE_INT:
			return str(raw)
		TYPE_FLOAT:
			return _fmt_num(raw)
		TYPE_STRING:
			return JSON.stringify(raw)
		_:
			return JSON.stringify(raw)
