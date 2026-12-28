#!/usr/bin/env python3
"""used/*.json (record_used.mjs) -> used/godot.bin and used/freecad.bin for `wasmcold split`: a byte per function,
0 never seen, 1 used in play, 2 used only while starting up."""
import glob, json, os
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "used")
runs = {os.path.basename(p)[:-5]: json.load(open(p)) for p in sorted(glob.glob(HERE + "/*.json")) if not p.endswith("requests.json")}
for side, name in (("page", "godot"), ("freecad", "freecad")):
    play, start = set(), set()
    for run, d in runs.items():
        new = set(d[side]["used"]) - play; play |= new; start |= set(d[side]["started"])
        print(f"{name}: {run} adds {len(new)} to play")
    marks = bytearray(max(play | start) + 1)
    for i in start: marks[i] = 2
    for i in play: marks[i] = 1
    open(os.path.join(HERE, name + ".bin"), "wb").write(marks)
    print(f"{name}: {marks.count(1)} in play, {marks.count(2)} only starting up")
