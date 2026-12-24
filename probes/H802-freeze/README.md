William's model from bundle `2026-12-24 005356` ("really bad freeze up here") in a test window, from his camera, with
Rectangle (rotated) hovering where his pointer sat: the time each delivered event takes (one frame each), and the
time of the hover's parts. Findings in H802's Response.

On main (6e1d8bf2), 1280x800 window, M1: Rotated Rectangle 3443, 3335, 3460, 3430 ms a frame; Rectangle the same;
Circle, Line, Select, Push/Pull 6 to 11 ms. All of it in `rect._pick_start` → `_infer_frame_plane` (H722), which
grouped every camera-facing vertical triangle of every board (22,847 of 27,568 here, nearly every one a plane of
its own on the two curved boards) into planes with a linear search, on every hover.

After: the planes are grouped once per change of the boards' triangles or the hidden set (69 ms on this model),
then each hover is 8 to 12 ms a frame; checking the model hasn't changed costs 0.14 ms.

Rerun (about a minute; `H802_BUNDLE` is the bundle's folder):

    cp probes/H802-freeze/freeze_probe.gd viewport/tests/quick/h802_probe.gd
    H802_BUNDLE="$HOME/Documents/Napkin/Feedback/2026-12-24 005356" tools/quicktest.sh --section h802_probe --shots=<dir>

The lines start `H802` in the run's `vp1.log`; delete the copy afterwards. `H802_UPTO=<n>` replays only the first n ops.
