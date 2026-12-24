Can a periodic cubic B-spline live in a Sketcher sketch, pad to one valid solid and keep its poles after a reopen? Yes; findings: H807's Result, worker/curve.py `periodic_bspline`.

Run each with `python3 tools/freecad_probe.py <script>` from the checkout.

- `probe.py`: a periodic spline (n poles, n+1 uniform knots, all multiplicity 1) with its poles exposed. Blocking the spline *and* its exposed pole geometry fails to solve (-3, no wires); blocking only the exposed pole circles and weight lines solves, pads to one valid solid and reopens with its poles.
- `replay_region.py`: replays a saved curve op and its region pull (JSON from the quick test) in a worker Session. It found that the window's single-precision outline (micrometres off the exact curve) made a boolean with the slice come out empty; `worker/line.py _onto_drawings` puts the outline's corners on the drawings first.
- `start-holds-the-pointer.png`, `closed-curve.png`: the ring on the start, "Click to close" and the closed preview; the result after the click.
