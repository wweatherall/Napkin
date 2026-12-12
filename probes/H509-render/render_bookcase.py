#!/usr/bin/env python3
"""Render $OUT/model.glb the way the window asks for it: camera_rig.gd's orbit (target, yaw, pitch, distance).
  OUT=<folder> python3 probes/H509-render/render_bookcase.py [--yaw -38] [--pitch -20] [--dist 1.7] [--size 1920x1200]"""
import argparse
import json
import math
import os
import resource
import subprocess
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ap = argparse.ArgumentParser()
ap.add_argument("--yaw", type=float, default=-38)
ap.add_argument("--pitch", type=float, default=-20)
ap.add_argument("--dist", type=float, default=1.5)
ap.add_argument("--target", default="0.307,0.36,-0.15")
ap.add_argument("--size", default="1920x1200")
ap.add_argument("--samples", type=int)
ap.add_argument("--name", default="bookcase_render")
a = ap.parse_args()

y, p = math.radians(a.yaw), math.radians(a.pitch)
right = [math.cos(y), 0, -math.sin(y)]
back = [math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p)]
up = [back[1] * right[2] - back[2] * right[1], back[2] * right[0] - back[0] * right[2], back[0] * right[1] - back[1] * right[0]]
target = [float(v) for v in a.target.split(",")]
out = os.path.abspath(os.environ["OUT"])
job = {"glb": out + "/model.glb", "png": f"{out}/{a.name}.png", "log": f"{out}/{a.name}.log",
       "size": [int(v) for v in a.size.split("x")],
       "camera": {"position": [t + b * a.dist for t, b in zip(target, back)], "right": right, "up": up, "back": back, "fov": 45}}
if a.samples:
    job["samples"] = a.samples
path = f"{out}/{a.name}.json"
json.dump(job, open(path, "w"))
t = time.time()
code = subprocess.call(["/Applications/Blender.app/Contents/MacOS/Blender", "--background", "--factory-startup", "--python-exit-code", "1",
                        "--python", ROOT + "/tools/render.py", "--", path])
use = resource.getrusage(resource.RUSAGE_CHILDREN)
print(f"exit {code}, {time.time() - t:.1f} s wall, {use.ru_utime + use.ru_stime:.1f} s CPU, {job['png']}")
