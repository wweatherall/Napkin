extends RefCounted
## H935 quick checks in the real window:
## - Fillet's pick list, its Edge/Tangent run/Between boards bar, and Properties never overlap down to 1000-wide.
## - Status bar shows the "Show in {files}" action button when set and hides it on the next status line.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("save_print_panels", [], true)

	# 1. Status action button appears for print reply and clears on next status line.
	var clicked := [false]
	m.status.confirmed("✓ 3MF of 1 board (part.3mf in /tmp)")
	m.status.show_action("Show in Files", func() -> void: clicked[0] = true)
	await m.get_tree().process_frame
	harness._ok("status action button is visible after show_action",
		m.status.action_button != null and m.status.action_button.visible,
		m.status.action_button)
	m.status.action_button.pressed.emit()
	harness._ok("status action button triggers its callback", clicked[0])
	m.status.quiet("next line")
	await m.get_tree().process_frame
	harness._ok("status action button hides on the next status message",
		not m.status.action_button.visible)

	# 2. Fillet pick list + option strip + Properties never overlap at 1280 or 1000 wide.
	var saved_size: Vector2 = m.ui.root.size
	m.ui.properties_panel.show()
	m.ui.show_pick_list(
		["Top left edge of Board 3", "Bottom left edge of Board 3", "Bottom right edge of Board 3", "Top right edge of Board 3"],
		Callable(), Callable())
	m.ui.show_option_strip("Fillet", [[{
		"key": "run", "label": "", "current": "tangent",
		"options": [
			{"id": "edge", "text": "Edge"},
			{"id": "tangent", "text": "Tangent run"},
			{"id": "between", "text": "Between boards"},
		]
	}]], Callable())
	for w in [1280.0, 1100.0, 1000.0]:
		m.ui.root.size = Vector2(w, 800.0)
		m.ui.properties_panel.position.x = w - 360.0
		m.ui._place_strips()
		await m.get_tree().process_frame
		var r_pick := Rect2(m.ui._pick_list.position, m.ui._pick_list.size)
		var r_opt := Rect2(m.ui._option_strip.position, m.ui._option_strip.size)
		var r_prop := Rect2(m.ui.properties_panel.position, m.ui.properties_panel.size)
		harness._ok("Fillet pick list, option strip and Properties do not overlap at %d wide" % int(w),
			not r_pick.intersects(r_opt) and not r_pick.intersects(r_prop) and not r_opt.intersects(r_prop),
			[r_pick, r_opt, r_prop])
	m.ui.show_pick_list([], Callable(), Callable())
	m.ui.show_option_strip("", [], Callable())
	m.ui.properties_panel.hide()
	m.ui.root.size = saved_size
	await m.get_tree().process_frame
