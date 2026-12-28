Scale handles, sweep turns, extreme factors, a missed hole and cut list sizes. Findings below and in the H852 response.

Run `python3 tools/freecad_probe.py probes/H852-scale/check.py` from the repo and look for lines beginning with H852.
The probe tries both path bindings on the same sweep. With Relative on, a turn through 30° left the far end
25 mm out in Y even though the volume stayed the same. Holding the path in the original board frame
gave Y max 34.33 mm. The 200 mm board scaled to 0.02 mm and 2,000,000 mm. Reducing it to 50 mm
with a hole at 70 mm used to leave plain stock and report success. Now the change is refused and the
hole survives. The stretched loft gave 40, 60, 80 mm in the cut list. The bore made by spinning a profile
still stretches with its stock through a Scale step.

## Window pictures

Compare [edge before](before-edge.png) and [after](after-edge.png), [corner before](before-corner.png)
and [after](after-corner.png), [typing before](before-typing.png) and [after](after-typing.png).
Before is 66060093. Use the simulated window from probes/builds/drive, with these batches from the repo.

```sh
drive() { python3 probes/builds/drive/drive.py "$@"; }
drive start 1024x750
drive do 'click 460 522' 'move 560 430' 'type 900,500\n' 'key p'
drive do 'click 560 430' 'move 560 360' 'type 120\n' 'wait 1'
drive do 'key escape' 'key s' 'click 522 384' 'move 622 406' 'wait 0.5'
drive do 'click 751 355' 'move 900 294'
drive do 'key escape' 'click 622 406' 'move 702 369' 'type 50%'
drive stop
```

Check for 900 × 500 × 120 mm before comparing. In the after run I batched Rectangle and Push together
and had to set the blue side to 120 mm with Scale first. In the before run I also tried entering 1000
on the edge and undid it before capturing the hover. That changed 500 to 1000 and 120 to 240.
Typing 50% shows the pending text while the draft follows the pointer until Return.
