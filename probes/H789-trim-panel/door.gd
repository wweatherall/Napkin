extends RefCounted
const Harness := preload("res://tests/harness.gd")
var harness: Harness

class Sketch extends Control:
	var option := 0
	const TEAL := Color("4cd7c4")
	const LILAC := Color("c6a1ff")
	func slab(x, y, w, h, c = Color("29292d")):
		var st := StyleBoxFlat.new()
		st.bg_color = c
		st.set_corner_radius_all(9)
		draw_style_box(st, Rect2(x,y,w,h))
	func say(x, y, s, c = Color.WHITE, pt = 15):
		draw_string(get_theme_default_font(), Vector2(x,y), s, HORIZONTAL_ALIGNMENT_LEFT,-1,pt,c)
	func _draw():
		if option == 0:
			slab(233,584,534,54)
			for data in [[392,170,"Panels  ×5",TEAL], [484,220,"Pieces  ×4",TEAL],
					[375,313,"Rails  ×4",LILAC], [409,118,"Top rail",LILAC], [409,543,"Bottom rail",LILAC],
					[302,389,"Stile",LILAC], [470,406,"Stile",LILAC]]:
				var x: int = data[0]
				var y: int = data[1]
				var right: bool = x > 400
				draw_line(Vector2(x,y),Vector2(554 if right else 241,y),Color("39393d"),1.5)
				draw_circle(Vector2(x,y),4,Color("39393d"))
				x = 554 if right else 130
				slab(x,y-14,112,28)
				say(x+8,y+5,"▸  "+data[2],data[3],14)
			say(250,617,"Trim",Color.WHITE,18)
			say(310,616,"●  9 cutters", TEAL)
			say(417,616,"⇄")
			say(453,616,"●  8 lose material",LILAC)
			say(600,616,"Swap")
			slab(661,595,94,32,Color.WHITE)
			say(682,616,"Cut   ↵",Color.BLACK)
		elif option == 1:
			slab(28,115,235,356)
			say(44,147,"Trim",Color.WHITE,20)
			say(162,146,"⇄  Swap")
			for i in 7:
				var y := 182 + i * 34
				say(45,y,["▸  Panels  ×5","▸  Pieces  ×4","    Bottom rail","    Top rail","▸  Rails  ×4","    Left stile","    Right stile"][i])
				say(176,y,"Cutter" if i < 2 else "Loses",TEAL if i < 2 else LILAC)
			slab(43,418,205,36,Color.WHITE)
			say(120,442,"Cut  ↵",Color.BLACK)
		else:
			draw_set_transform(Vector2(604,10))
			slab(24,108,348,246)
			say(40,138,"Trim applied",Color.WHITE,19)
			say(212,138,"6s      Done  ↵")
			say(40,177,"● Cutter   9",TEAL)
			say(182,177,"⇄")
			say(212,177,"● Loses material   8",LILAC)
			for i in 5:
				if i < 2: say(42,209+27*i,["▸  Panels  ×5","▸  Pieces  ×4"][i])
				say(216,209+27*i,["    Bottom rail","    Top rail","▸  Rails  ×4","    Left stile","    Right stile"][i])
			say(40,336,"Click a board or row to switch sides",Color.LIGHT_GRAY,13)

func run() -> void:
	var m = harness.m
	var ops: Array = JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H789-trim-panel/door.json"))
	var window = m.get_window()
	window.size = Vector2i(1000,700)
	await harness._fresh("door",ops,true)
	m.set_tool("select")
	var cursor = m.cursor2d
	var ui = m.ui
	var selection = m.sel
	cursor.visible = false
	await harness._view(Vector3(970, 420, 980),-10,2.52,4.3)
	var ids := []
	for n in [32,30,33,34,35,18,19,20,21,6,17,14,13,10,15,5,22]:
		ids.append(harness.id("b%d"%n))
	var menus = m.menus
	selection.set_selection(ids,true)
	menus.run_solid("trim")
	var panel = menus._trim_panel
	for id in ids.slice(9): panel.move_row(id,"targets")
	await harness._frames(7)
	var theme := "dark" if ui.dark else "light"
	var after: bool = panel.has_method("swap_sides")
	await harness._shot(("after-" if after else "before-")+theme)
	if after:
		harness._ok("Door fits below toolbar",ui.trim_area().encloses(panel.get_rect()),panel.get_rect())
		harness._ok("Door shows actual overlap", not menus._solid_preview.overlap.tris.is_empty())
		panel._buttons[ids[5]].pressed.emit()
		await harness._frames(5)
		harness._ok("Four pulled pieces move as one part",panel.cutters.size() == 5 and panel.targets.size() == 12)
		await harness._shot("frame-"+theme)
		panel._names[ids[9]] = "X".repeat(40)
		for id in ids:
			panel._expanded[id] = true
			panel._expanded[id+":part"] = true
		panel._build_rows()
		await harness._frames(6)
		harness._ok("Expanded groups and long name fit",ui.trim_area().encloses(panel.get_rect()),panel.get_rect())
		await harness._shot("expanded-"+theme)
	if ui.dark:
		panel.hide()
		var sketch := Sketch.new()
		ui.root.add_child(sketch)
		for i in 3:
			sketch.option = i
			sketch.queue_redraw()
			await harness._frames(3)
			await harness._shot("option%d"%(i+1))
		sketch.queue_free()
	panel.close()
	if after:
		var rail = ids[15]
		var pres = m.pres
		var was: float = harness._bodies()[rail].volume_mm3
		selection.set_selection(ids.slice(0,5) + [rail])
		menus.run_solid("trim")
		var draft := _volume(pres.body_tris[rail])
		await harness._frames(3)
		await harness._shot("applied-"+theme)
		await harness._wait_wave()
		var actual: float = harness._bodies()[rail].volume_mm3
		harness._ok("Five panels cut the stile immediately", actual < was and is_equal_approx(draft,actual), [was,draft,actual,panel._hint.text])
		panel.close()
	cursor.visible = true


func _volume(tris: PackedVector3Array) -> float:
	var v := 0.0
	var origin := tris[0]
	for i in range(0,tris.size(),3):
		v += (tris[i] - origin).dot((tris[i+1] - origin).cross(tris[i+2] - origin)) / 6.0
	return absf(v)
