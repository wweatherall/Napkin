# H409: tapped-hole threads in Godot, a shader on the plain bore vs a helical polygon mesh; findings in docs/proposals/T325-thread-preview.md.

The FreeCAD and export side is `probes/H409-thread-preview.py` (beside this folder).

- `thread.gdshader`: (a), threads drawn per pixel on the tap-drill bore (ISO 68-1 profile, cut at the drill).
- `thread_probe.gd`: builds (b) the threaded surface (SurfaceTool and direct ArrayMesh), times 1 / 20 / 100 builds,
  draws 100 holes of each kind for frame times, saves shots. `project.godot` is a bare project so it runs alone.
- `closeup_shader.png`, `closeup_mesh.png`, `normal_zoom.png` (shader left, mesh right): the shots in the proposal.

Rerun, from this folder:
- build times only: `godot --headless --path . --script thread_probe.gd`
- with frame times and shots: `godot --path . --resolution 900x560 --script thread_probe.gd -- --out <dir>`
