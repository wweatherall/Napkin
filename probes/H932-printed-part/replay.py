"""Run with a worker in the normal quick-test window."""
import json
from pathlib import Path
import subprocess
import sys

root = Path.home() / "Documents/Napkin/Feedback"
bundles = [Path(s) for s in sys.argv[1:]] or [root / ("2026-12-29 " + t) for t in ("202004", "202040")]
notes = []
for folder in bundles:
    ops = json.loads((folder / "ops.json").read_text())["ops"]
    actions = json.loads((folder / "input.json").read_text())
    clicks = [m["pos"] for m in actions["mouse"] if m["kind"] == "press" and m["button"] == "left"]
    keys = [k for k in actions["keys"] if not k.get("up")]
    notes.append(dict(ops=ops, clicks=clicks[-3:] if folder == bundles[0] else clicks[-10:],
                      camera=actions["camera"][-1]["cam"], keys=keys))
path = Path("viewport/tests/quick/properties.gd")
original = path.read_text()
script = r"""

func _printed_part() -> void:
	var notes: Array = JSON.parse_string(FileAccess.get_file_as_string("res://../scratch/h932-input.json"))
	var panel = m.properties_panel
	for i in notes.size():
		var note: Dictionary = notes[i]
		var op: Dictionary = note.ops[22]
		var bid: String = op.targets[0].body
		await harness._fresh("printed_part_%d" % i, note.ops.slice(0, 22) if i == 0 else note.ops)
		var camera: Array = note.camera
		var rig = m.camera_rig
		rig.target = Vector3(camera[0], camera[1], camera[2])
		rig.yaw = deg_to_rad(camera[3])
		rig.pitch = deg_to_rad(camera[4])
		rig.dist = camera[5]
		rig.update_camera()
		var document = m.doc
		if i == 0:
			var pick: Dictionary = op.targets[0]
			var a := Vector3(pick.a[0], pick.a[1], pick.a[2])
			var b := Vector3(pick.b[0], pick.b[1], pick.b[2])
			m.set_tool("select")
			m.sel.set_parts([{"body": bid, "a": a, "b": b}], [])
			await harness._key(KEY_F)
			var menus = m.menus
			menus.pick_variant("fillet", "chamfer")
			await harness._frames(2)
			var tool = m.tools["fillet"]
			print("INPUT tool ", m.tool, " ", tool.tip())
			await harness._click((a + b) / 2)
			print("INPUT pick ", tool.tip())
			var typed := ""
			for k in note.keys:
				if k.tool == "fillet" and k.key != "Space":
					typed += k.ch
			await harness._type(typed + "\n")
			await harness._wait_confirm()
			print("INPUT chamfer ", typed, " ", document.ops.back().type, " ", m.rejections.last_reject_note)
			harness._ok("The typed distances made the chamfer", document.ops.back().type == "chamfer"
				and document.ops.back().size == op.size and document.ops.back().size2 == op.size2)
		m.set_tool("select")
		panel.show()
		m.sel.set_selection([bid])
		await harness._wait_properties()
		print("INPUT panel ", panel.size, " ", panel.global_position)
		for pos in note.clicks:
			var screen := Vector2(pos[0], pos[1])
			var motion := InputEventMouseMotion.new()
			motion.position = screen
			motion.global_position = screen
			await harness._deliver([motion], screen, 2)
			print("INPUT ", screen, " ", m.get_viewport().gui_get_hovered_control())
			await harness._press()
		await harness._frames(3)
		var steps: Array = panel.data.get("summary", {}).get("values", []).filter(func(v): return v.key == "chamfer1")
		print("INPUT steps ", steps.size(), " ", panel.status.text)
		harness._ok("The recorded chamfer still has one edge", steps.size() == 1 and steps[0].note == "1 edge")
"""
fixture = Path("scratch/h932-input.json")
try:
    fixture.write_text(json.dumps(notes))
    path.write_text(original + script)
    subprocess.run(["tools/quicktest.sh", "--section", "properties:_printed_part"], check=True)
finally:
    path.write_text(original)
    fixture.unlink(missing_ok=True)
