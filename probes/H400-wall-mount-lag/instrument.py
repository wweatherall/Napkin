#!/usr/bin/env python3
"""Prepare scratch/probe/ with an instrumented copy of viewport/ and wall mount.FCStd."""
import pathlib
import shutil

root = pathlib.Path(__file__).resolve().parents[2]
probe_dir = root / "scratch" / "probe"
if probe_dir.exists():
    shutil.rmtree(probe_dir)
probe_dir.mkdir(parents=True)
(probe_dir / "run").mkdir()

vp = probe_dir / "viewport"
shutil.copytree(root / "viewport", vp)
(probe_dir / "worker").symlink_to(root / "worker")
(probe_dir / "materials").symlink_to(root / "materials")
shutil.copy2(root / "04_Napkin_Drawings" / "wall mount.FCStd", probe_dir / "model.FCStd")
shutil.copy2(pathlib.Path(__file__).resolve().parent / "heavy.gd", vp / "tests" / "suites" / "heavy.gd")

(vp / "prof.gd").write_text(
"""extends RefCounted
static var data := {}
static func reset() -> void: data.clear()
static func add(k: String, us: int) -> void:
\tvar d: Dictionary = data.get(k, {"us": 0, "n": 0, "max": 0})
\td["us"] += us; d["n"] += 1; d["max"] = maxi(d["max"], us)
\tdata[k] = d
static func dump(label: String, frames: int) -> void:
\tvar keys := data.keys()
\tkeys.sort()
\tprint("PROF [%s] (%d frames):" % [label, frames])
\tfor k in keys:
\t\tvar d: Dictionary = data[k]
\t\tvar avg := float(d["us"]) / maxf(1.0, float(d["n"])) / 1000.0
\t\tvar tot := float(d["us"]) / 1000.0
\t\tvar mx := float(d["max"]) / 1000.0
\t\tprint("  %-24s n=%3d  avg=%.3f ms  max=%.3f ms  total=%.2f ms" % [k, d["n"], avg, mx, tot])
"""
)

main_p = vp / "main.gd"
main_s = main_p.read_text()
main_s = main_s.replace(
    "static func arr3(v: Vector3) -> Array: return Geo.arr3(v)",
    'const Prof := preload("res://prof.gd")\nstatic func arr3(v: Vector3) -> Array: return Geo.arr3(v)',
)
main_s = main_s.replace(
"""func tool_move(screen: Vector2) -> void:
\tif not length_pending.is_empty(): return
\ttools[tool].mouse_moved(screen)
\t_show_siblings(pick(screen).get("body", ""))
\t_update_tip(screen)""",
"""func tool_move(screen: Vector2) -> void:
\tif not length_pending.is_empty(): return
\tvar t0 := Time.get_ticks_usec()
\ttools[tool].mouse_moved(screen)
\tvar t1 := Time.get_ticks_usec()
\t_show_siblings(pick(screen).get("body", ""))
\tvar t2 := Time.get_ticks_usec()
\t_update_tip(screen)
\tvar t3 := Time.get_ticks_usec()
\tProf.add("tool.mouse_moved", t1 - t0)
\tProf.add("main.show_siblings", t2 - t1)
\tProf.add("main.update_tip", t3 - t2)
\tProf.add("tool_move.total", t3 - t0)""",
)
main_p.write_text(main_s)

inf_p = vp / "inference.gd"
inf_s = inf_p.read_text()
inf_s = inf_s.replace(
    'const Presenter := preload("res://presenter.gd")',
    'const Presenter := preload("res://presenter.gd")\nconst Prof := preload("res://prof.gd")',
)
inf_s = inf_s.replace(
    "func pick(screen: Vector2, with_profiles := true) -> Dictionary:\n\tvar o := cam.project_ray_origin(screen)",
    'func pick(screen: Vector2, with_profiles := true) -> Dictionary:\n\tvar _tp0 := Time.get_ticks_usec()\n\tvar r_out := _pick_inner(screen, with_profiles)\n\tProf.add("infer.pick", Time.get_ticks_usec() - _tp0)\n\treturn r_out\n\nfunc _pick_inner(screen: Vector2, with_profiles := true) -> Dictionary:\n\tvar o := cam.project_ray_origin(screen)',
)
inf_s = inf_s.replace(
    "\tvar curved := {}",
    "\tvar _tc0 := Time.get_ticks_usec()\n\tvar curved := {}",
)
inf_s = inf_s.replace(
    "\t# Midpoints belong to whole arcs",
    '\tProf.add("infer.curved_segs", Time.get_ticks_usec() - _tc0)\n\t# Midpoints belong to whole arcs',
)
inf_s = inf_s.replace(
    "func point(screen: Vector2, exclude: String, plane := {}, with_rects := false, not_on := {}, free_guides := false) -> Dictionary:",
    'func point(screen: Vector2, exclude: String, plane := {}, with_rects := false, not_on := {}, free_guides := false) -> Dictionary:\n\tvar _tpt0 := Time.get_ticks_usec()\n\tvar _res := _point_inner(screen, exclude, plane, with_rects, not_on, free_guides)\n\tProf.add("infer.point", Time.get_ticks_usec() - _tpt0)\n\treturn _res\n\nfunc _point_inner(screen: Vector2, exclude: String, plane := {}, with_rects := false, not_on := {}, free_guides := false) -> Dictionary:',
)
inf_p.write_text(inf_s)

tc_p = vp / "tool_context.gd"
tc_s = tc_p.read_text()
tc_s = tc_s.replace("extends RefCounted\n", 'extends RefCounted\nconst Prof := preload("res://prof.gd")\n', 1)
tc_s = tc_s.replace(
"""\t\tif is_instance_valid(_overlay):
\t\t\t_overlay.mesh = null if tris.is_empty() else _call(_tri_mesh, [tris, _materials.get(style)])
\t\tif is_instance_valid(_overlay_lines):
\t\t\t_overlay_lines.mesh = null if lines.size() < 2 else _call(_line_mesh, [lines, line_color])""",
"""\t\tvar _t0 := Time.get_ticks_usec()
\t\tif is_instance_valid(_overlay):
\t\t\t_overlay.mesh = null if tris.is_empty() else _call(_tri_mesh, [tris, _materials.get(style)])
\t\tif is_instance_valid(_overlay_lines):
\t\t\t_overlay_lines.mesh = null if lines.size() < 2 else _call(_line_mesh, [lines, line_color])
\t\tProf.add("view.preview", Time.get_ticks_usec() - _t0)""",
)
tc_p.write_text(tc_s)
print("Prepared", probe_dir)
