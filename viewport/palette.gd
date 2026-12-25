extends RefCounted
## One meaning per colour (G07, G20, I85): every highlight colour in the 3D view (plus repeated panel meanings
## and the dark-panel toggle/button states from H414 follow-up). Defaults are today's colours; overrides from
## user://preferences.json `colours` apply live through `apply()` (H728, T506).

# H626: the colours of a formula's reference tokens, in the order a cell's references are named. Told apart by
# lightness as well as hue (about 0.19, 0.43, 0.60, 0.75 relative luminance), so they still read in greyscale (G20).
const TOKEN_COLOURS: Array[Color] = [Color(0.15, 0.30, 0.75), Color(0.15, 0.60, 0.25), Color(0.95, 0.55, 0.75),
	Color(0.45, 0.85, 0.90)]

# Sub-group order in the Preferences window's Colours tab.
const SUBGROUPS := [
	"Selection",
	"Linked & Ties",
	"Drawing",
	"Drafts & Previews",
	"Cutting",
	"Snapping",
	"Axes & Guides",
	"History",
	"Status",
	"Controls",
]

# Every configurable colour entry: key -> {subgroup, label, default}.
# Keys are stored under "colours" in preferences.json as "#RRGGBBAA" (alpha always kept).
const ENTRIES := [
	# Selection
	{"key": "selected", "subgroup": "Selection", "label": "Selected (fill)", "default": Color("#6D99D761")},
	{"key": "selected_line", "subgroup": "Selection", "label": "Selected edges & outlines", "default": Color(0.1, 0.45, 1.0)},
	{"key": "hover", "subgroup": "Selection", "label": "Hover (about to be picked)", "default": Color("#6D99D729")},
	{"key": "selection_box", "subgroup": "Selection", "label": "Selection box (left to right)", "default": Color(0.2, 0.45, 0.95)},
	{"key": "selection_box_crossing", "subgroup": "Selection", "label": "Selection box (right to left, crossing)", "default": Color(0.1, 0.65, 0.4)},
	{"key": "outside", "subgroup": "Selection", "label": "Outside the group you're in", "default": Color(0.75, 0.75, 0.78, 0.35)},
	{"key": "hidden_shown", "subgroup": "Selection", "label": "Hidden geometry, shown", "default": Color(0.55, 0.6, 0.7, 0.25)},
	{"key": "empty_slot", "subgroup": "Selection", "label": "Empty array slot outline", "default": Color(0.42, 0.44, 0.48)},

	# Linked & Ties
	{"key": "linked", "subgroup": "Linked & Ties", "label": "Linked / Trim cutter fill", "default": Color(0.1, 0.65, 0.6, 0.28)},
	{"key": "linked_line", "subgroup": "Linked & Ties", "label": "Linked / Trim cutter outline", "default": Color(0.1, 0.65, 0.6, 0.7)},
	{"key": "tie_crumble", "subgroup": "Linked & Ties", "label": "Tie breaking / crumble", "default": Color(0.85, 0.15, 0.15, 1.0)},

	# Drawing
	{"key": "drawing_fill", "subgroup": "Drawing", "label": "Drawing fill (rect, circle, polygon)", "default": Color(0.3, 0.32, 0.36, 0.4)},
	{"key": "drawing_line", "subgroup": "Drawing", "label": "Drawing line & outline", "default": Color(0.22, 0.24, 0.28)},
	{"key": "board_edge", "subgroup": "Drawing", "label": "Confirmed board edge", "default": Color(0.08, 0.08, 0.08)},
	{"key": "tilt_hinge", "subgroup": "Drawing", "label": "Tilt plane hinge", "default": Color(0.95, 0.6, 0.1)},
	{"key": "arc_guide", "subgroup": "Drawing", "label": "Dashed arc / line helper guide", "default": Color(0.95, 0.72, 0.30)},

	# Drafts & Previews
	{"key": "draft_fill", "subgroup": "Drafts & Previews", "label": "Draft fill (new or moving)", "default": Color(0.95, 0.72, 0.3, 0.45)},
	{"key": "pull", "subgroup": "Drafts & Previews", "label": "Live pull: its walls (the moving face is twice as strong)", "default": Color("#E6AE512E")},
	{"key": "pull_rim", "subgroup": "Drafts & Previews", "label": "Live pull: the moving face's lit outline", "default": Color(1.0, 0.72, 0.2)},
	{"key": "draft_edge", "subgroup": "Drafts & Previews", "label": "Draft / preview outline edge", "default": Color(0.6, 0.35, 0.0)},
	{"key": "union_outline", "subgroup": "Drafts & Previews", "label": "Union preview outline", "default": Color(0.92, 0.63, 0.24)},
	{"key": "fit_outline", "subgroup": "Drafts & Previews", "label": "Plane-fit preview outline", "default": Color(0.9, 0.4, 0.05)},
	{"key": "ghost_fill", "subgroup": "Drafts & Previews", "label": "Ghost of a later step (fill)", "default": Color(0.93, 0.93, 0.95, 0.16)},
	{"key": "ghost_line", "subgroup": "Drafts & Previews", "label": "Ghost of a later step (outline)", "default": Color(0.6, 0.6, 0.64, 0.7)},
	{"key": "fillet_amber", "subgroup": "Drafts & Previews", "label": "Fillet / Chamfer hovered pick", "default": Color(0.95, 0.6, 0.05)},
	{"key": "fillet_blue", "subgroup": "Drafts & Previews", "label": "Fillet / Chamfer listed edge", "default": Color(0.1, 0.45, 1.0)},
	{"key": "mode_badge", "subgroup": "Drafts & Previews", "label": "Cursor mode badge background", "default": Color(1.0, 0.78, 0.25)},
	{"key": "mode_badge_text", "subgroup": "Drafts & Previews", "label": "Cursor mode badge text & border", "default": Color(0.16, 0.11, 0.0)},
	{"key": "mirror_plane", "subgroup": "Drafts & Previews", "label": "Mirror group plane sheet", "default": Color(0.35, 0.55, 0.95, 0.35)},
	{"key": "mirror_plane_custom", "subgroup": "Drafts & Previews", "label": "Custom face mirror plane sheet", "default": Color(0.85, 0.35, 0.6, 0.3)},
	{"key": "mirror_edge_custom", "subgroup": "Drafts & Previews", "label": "Custom face mirror outline", "default": Color(0.6, 0.2, 0.45)},

	# Cutting
	{"key": "cut", "subgroup": "Cutting", "label": "Cut / Trim loses material fill", "default": Color(0.5, 0.3, 0.85, 0.45)},
	{"key": "cut_highlight", "subgroup": "Cutting", "label": "Cut / Trim face highlight", "default": Color(0.5, 0.3, 0.85, 0.5)},
	{"key": "cut_outline", "subgroup": "Cutting", "label": "Cut highlight / move cut outline", "default": Color(0.35, 0.15, 0.6)},
	{"key": "cut_carved_line", "subgroup": "Cutting", "label": "Subtract / Trim carved outline", "default": Color(0.58, 0.36, 0.84)},
	{"key": "profile_add", "subgroup": "Cutting", "label": "Profile add accent (editor & strip)", "default": Color(0.85, 0.5, 0.0)},

	# Snapping
	{"key": "snap_endpoint", "subgroup": "Snapping", "label": "Snap marker: endpoint & guide crossing", "default": Color(0.1, 0.65, 0.1)},
	{"key": "snap_midpoint", "subgroup": "Snapping", "label": "Snap marker: midpoint & centre", "default": Color(0.1, 0.7, 0.8)},
	{"key": "snap_edge", "subgroup": "Snapping", "label": "Snap marker: on edge", "default": Color(0.85, 0.15, 0.15)},
	{"key": "snap_face", "subgroup": "Snapping", "label": "Snap marker: on face & back face", "default": Color(0.2, 0.35, 0.95)},
	{"key": "snap_fallback", "subgroup": "Snapping", "label": "Snap marker: fallback", "default": Color(0.35, 0.35, 0.4)},
	{"key": "snap_tangent", "subgroup": "Snapping", "label": "Arc tangent-at-corner snap", "default": Color.MAGENTA},
	{"key": "axis_lock_plane", "subgroup": "Snapping", "label": "Locked plane guide line", "default": Color(0.85, 0.25, 0.75)},

	# Axes & Guides
	{"key": "axis_x", "subgroup": "Axes & Guides", "label": "Red X axis line & guide", "default": Color(0.85, 0.1, 0.1)},
	{"key": "axis_y", "subgroup": "Axes & Guides", "label": "Green Y axis line & guide", "default": Color(0.1, 0.65, 0.1)},
	{"key": "axis_z", "subgroup": "Axes & Guides", "label": "Blue Z axis line & guide", "default": Color(0.1, 0.25, 0.9)},
	{"key": "axis_plane_x", "subgroup": "Axes & Guides", "label": "X-axis plane tint", "default": Color(0.85, 0.15, 0.15, 0.16)},
	{"key": "axis_plane_y", "subgroup": "Axes & Guides", "label": "Y-axis plane tint", "default": Color(0.15, 0.65, 0.2, 0.16)},
	{"key": "axis_plane_z", "subgroup": "Axes & Guides", "label": "Z-axis plane tint", "default": Color(0.2, 0.35, 0.95, 0.16)},
	{"key": "guide", "subgroup": "Axes & Guides", "label": "Construction guide (default look) & on-guide snap", "default": Color(0.4, 0.4, 0.4)},
	{"key": "grid", "subgroup": "Axes & Guides", "label": "Ground grid lines", "default": Color(0.62, 0.66, 0.7)},
	{"key": "surface_grid", "subgroup": "Axes & Guides", "label": "Surface grid on hovered face", "default": Color(0.25, 0.32, 0.45, 0.5)},

	# History
	{"key": "shown_step", "subgroup": "History", "label": "Shown step (Board & Model history)", "default": Color(0.13, 0.55, 0.27)},
	{"key": "step_line", "subgroup": "History", "label": "Later step outline & connector", "default": Color(0.5, 0.5, 0.55, 0.6)},
	{"key": "step_line_shown", "subgroup": "History", "label": "Connector up to shown step", "default": Color(0.48, 0.53, 0.49, 0.6)},
	{"key": "history_failed", "subgroup": "History", "label": "Failed step in Model history", "default": Color(0.82, 0.26, 0.24)},

	# Status
	{"key": "status_waiting", "subgroup": "Status", "label": "Status: waiting / catching up", "default": Color(0.75, 0.45, 0.0)},
	{"key": "status_confirmed", "subgroup": "Status", "label": "Status: confirmed", "default": Color(0.1, 0.5, 0.15)},
	{"key": "status_error", "subgroup": "Status", "label": "Status: error / rejection", "default": Color(0.75, 0.1, 0.1)},

	# Controls (dark panel toggle / button states, H414 follow-up)
	{"key": "button_dark_normal", "subgroup": "Controls", "label": "Button / toggle unpressed (dark)", "default": Color(0.36, 0.36, 0.38)},
	{"key": "button_dark_hover", "subgroup": "Controls", "label": "Button / toggle hovered (dark)", "default": Color(0.4, 0.4, 0.42)},
	{"key": "button_dark_pressed", "subgroup": "Controls", "label": "Button / toggle pressed (dark)", "default": Color(0.46, 0.46, 0.48)},
]

# On screen, through the tone mapping, #6D99D7 is Astra's #8CBCEB. PULL is left to it as DRAFT_FILL is, so a pull let go keeps its hue (T578).
# Live colour values (default values until `apply()` updates them from preferences.json).
static var SELECTED := Color("#6D99D761")
static var SELECTED_LINE := Color(0.1, 0.45, 1.0)
static var HOVER := Color("#6D99D729")
static var SELECTION_BOX := Color(0.2, 0.45, 0.95)
static var SELECTION_BOX_CROSSING := Color(0.1, 0.65, 0.4)
static var OUTSIDE := Color(0.75, 0.75, 0.78, 0.35)
static var HIDDEN_SHOWN := Color(0.55, 0.6, 0.7, 0.25)
static var EMPTY_SLOT := Color(0.42, 0.44, 0.48)

static var LINKED := Color(0.1, 0.65, 0.6, 0.28)
static var LINKED_LINE := Color(0.1, 0.65, 0.6, 0.7)
static var TIE_CRUMBLE := Color(0.85, 0.15, 0.15, 1.0)

static var DRAWING_FILL := Color(0.3, 0.32, 0.36, 0.4)
static var DRAWING_LINE := Color(0.22, 0.24, 0.28)
static var BOARD_EDGE := Color(0.08, 0.08, 0.08)
static var TILT_HINGE := Color(0.95, 0.6, 0.1)
static var ARC_GUIDE := Color(0.95, 0.72, 0.30)

static var DRAFT_FILL := Color(0.95, 0.72, 0.3, 0.45)
static var PULL := Color("#E6AE512E")
static var PULL_RIM := Color(1.0, 0.72, 0.2)
static var DRAFT_EDGE := Color(0.6, 0.35, 0.0)
static var UNION_OUTLINE := Color(0.92, 0.63, 0.24)
static var FIT_OUTLINE := Color(0.9, 0.4, 0.05)
static var GHOST_FILL := Color(0.93, 0.93, 0.95, 0.16)
static var GHOST_LINE := Color(0.6, 0.6, 0.64, 0.7)
static var FILLET_AMBER := Color(0.95, 0.6, 0.05)
static var FILLET_BLUE := Color(0.1, 0.45, 1.0)
static var MODE_BADGE := Color(1.0, 0.78, 0.25)
static var MODE_BADGE_TEXT := Color(0.16, 0.11, 0.0)
static var MIRROR_PLANE := Color(0.35, 0.55, 0.95, 0.35)
static var MIRROR_PLANE_CUSTOM := Color(0.85, 0.35, 0.6, 0.3)
static var MIRROR_EDGE_CUSTOM := Color(0.6, 0.2, 0.45)

static var CUT := Color(0.5, 0.3, 0.85, 0.45)
static var CUT_HIGHLIGHT := Color(0.5, 0.3, 0.85, 0.5)
static var CUT_OUTLINE := Color(0.35, 0.15, 0.6)
static var CUT_CARVED_LINE := Color(0.58, 0.36, 0.84)
static var PROFILE_ADD := Color(0.85, 0.5, 0.0)

static var SNAP_ENDPOINT := Color(0.1, 0.65, 0.1)
static var SNAP_MIDPOINT := Color(0.1, 0.7, 0.8)
static var SNAP_EDGE := Color(0.85, 0.15, 0.15)
static var SNAP_FACE := Color(0.2, 0.35, 0.95)
static var SNAP_FALLBACK := Color(0.35, 0.35, 0.4)
static var SNAP_TANGENT := Color.MAGENTA
static var AXIS_LOCK_PLANE := Color(0.85, 0.25, 0.75)

static var AXIS_X := Color(0.85, 0.1, 0.1)
static var AXIS_Y := Color(0.1, 0.65, 0.1)
static var AXIS_Z := Color(0.1, 0.25, 0.9)
static var AXIS_PLANE_X := Color(0.85, 0.15, 0.15, 0.16)
static var AXIS_PLANE_Y := Color(0.15, 0.65, 0.2, 0.16)
static var AXIS_PLANE_Z := Color(0.2, 0.35, 0.95, 0.16)
static var GUIDE := Color(0.4, 0.4, 0.4)
static var GRID := Color(0.62, 0.66, 0.7)
static var SURFACE_GRID := Color(0.25, 0.32, 0.45, 0.5)

static var SHOWN_STEP := Color(0.13, 0.55, 0.27)
static var STEP_LINE := Color(0.5, 0.5, 0.55, 0.6)
static var STEP_LINE_SHOWN := Color(0.48, 0.53, 0.49, 0.6)
static var HISTORY_FAILED := Color(0.82, 0.26, 0.24)

static var STATUS_WAITING := Color(0.75, 0.45, 0.0)
static var STATUS_CONFIRMED := Color(0.1, 0.5, 0.15)
static var STATUS_ERROR := Color(0.75, 0.1, 0.1)

static var BUTTON_DARK_NORMAL := Color(0.36, 0.36, 0.38)
static var BUTTON_DARK_HOVER := Color(0.4, 0.4, 0.42)
static var BUTTON_DARK_PRESSED := Color(0.46, 0.46, 0.48)

# The axes through the model, quieter than the guides, locks and snaps that share their hues (T577): those are what
# you're doing now, so they stay bright. On screen, through the tone mapping, they are about #983630, #62A87C and #4470C4:
# the red dark and the green light, so that someone who can't tell red from green still sees two different lines.
const QUIET_AXES: Array[Color] = [Color(0.467, 0.176, 0.158, 0.8), Color(0.303, 0.523, 0.379, 0.8), Color(0.217, 0.344, 0.634, 0.8)]
static var axes_quiet := true      # Preferences: view.axes


static func axis_line(axis: int) -> Color:
	"""The colour of a drawn axis: quiet unless Axes is Bright or its colour was changed in Preferences."""
	var key: String = ["axis_x", "axis_y", "axis_z"][axis]
	var chosen := get_color(key)
	return QUIET_AXES[axis] if axes_quiet and chosen == default_color(key) else chosen


static func defaults_dict() -> Dictionary:
	"""key -> '#RRGGBBAA' for every entry in ENTRIES (used by Preferences.DEFAULTS)."""
	var out := {}
	for e in ENTRIES:
		out[e["key"]] = to_hex(e["default"])
	return out


static func entry_of(key: String) -> Dictionary:
	for e in ENTRIES:
		if e["key"] == key:
			return e
	return {}


static func has_key(key: String) -> bool:
	return not entry_of(key).is_empty()


static func default_color(key: String) -> Color:
	var e := entry_of(key)
	return e["default"] if not e.is_empty() else Color.WHITE


static func to_hex(col: Color) -> String:
	return "#" + col.to_html(true)


static func parse_color(raw: Variant) -> Variant:
	"""Accepts '#RRGGBB', '#RRGGBBAA', or [r, g, b(, a)] floats; returns Color or null."""
	if typeof(raw) == TYPE_COLOR:
		return raw
	if typeof(raw) == TYPE_STRING:
		var s := String(raw).strip_edges()
		if s.is_empty() or not s.begins_with("#"):
			return null
		if Color.html_is_valid(s):
			return Color.html(s)
		return null
	if typeof(raw) == TYPE_ARRAY and (raw.size() == 3 or raw.size() == 4):
		var vals: Array[float] = []
		for x in raw:
			if typeof(x) != TYPE_INT and typeof(x) != TYPE_FLOAT:
				return null
			var f := float(x)
			if is_nan(f) or is_inf(f) or f < 0.0 or f > 1.0:
				return null
			vals.append(f)
		return Color(vals[0], vals[1], vals[2], vals[3] if vals.size() == 4 else 1.0)
	return null


static func get_color(key: String) -> Color:
	var val: Variant = load("res://palette.gd").get(key.to_upper())
	return val if val is Color else default_color(key)


static func set_color(key: String, col: Color) -> void:
	if has_key(key):
		load("res://palette.gd").set(key.to_upper(), col)


static func apply(overrides: Dictionary) -> void:
	"""Reset every entry to its default, then apply valid colour overrides from preferences.json."""
	for e in ENTRIES:
		var k: String = e["key"]
		var col: Color = e["default"]
		if overrides.has(k):
			var parsed = parse_color(overrides[k])
			if parsed != null:
				col = parsed
		set_color(k, col)
