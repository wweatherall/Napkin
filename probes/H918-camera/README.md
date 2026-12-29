Compares the picking ray at the edge above the last rail through the views in quick/fillet.gd. Findings are below and in H918's response.

From the job worktree on a Mac, with the app closed or running, use

```sh
python3 "$COMITATUS"/09_Tools/engine/job.py run -- /Applications/Godot.app/Contents/MacOS/Godot --headless --path viewport --script "$PWD/probes/H918-camera/compare.gd"
```

Three cameras look at the same targets in sequence. One stays put after look_at, one calls
translate_object_local(Vector3.ZERO), and the third shifts its position along its local X axis.
On Godot 4.6.1 the second camera's basis first differs on the third view. In the last view the
point (80, 0, 380) mm projects 0.000031 pixels lower and its ray changes by 6.66e-8. This
matters when picking right on an edge. The third camera retains exactly the first camera's
basis through all nine views.
