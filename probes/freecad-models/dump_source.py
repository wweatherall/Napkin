#!/usr/bin/env python3
"""Dump part hierarchy, dimensions (mm), and transforms from a .skp (SketchUp 2017) or .blend file."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SKP_FRAMEWORK = "/Applications/SketchUp 2017/SketchUp.app/Contents/Frameworks"
BLENDER = "/opt/homebrew/bin/blender"


def _ensure_dump_skp() -> Path:
    src = HERE / "dump_skp.c"
    out = Path("/tmp/napkin_dump_skp")
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(
            [
                "clang", "-arch", "x86_64",
                f"-F{SKP_FRAMEWORK}",
                "-framework", "SketchUpAPI",
                f"-Wl,-rpath,{SKP_FRAMEWORK}",
                "-o", str(out), str(src),
            ],
            check=True,
        )
    return out


def dump_skp(path: Path, max_depth: int) -> None:
    exe = _ensure_dump_skp()
    subprocess.run([str(exe), str(path), str(max_depth)], check=True)


def dump_blend(path: Path) -> None:
    expr = r"""
import bpy, mathutils
deps = bpy.context.evaluated_depsgraph_get()
us = bpy.context.scene.unit_settings
print(f'=== BLEND OBJECTS (world bounds in mm; unit_system={us.system} scale_length={us.scale_length}) ===')
for o in sorted(bpy.data.objects, key=lambda x: x.name):
    if o.type in ('LIGHT', 'CAMERA'):
        continue
    if o.name.startswith('coffee bean.'):
        continue
    eo = o.evaluated_get(deps)
    if o.type == 'MESH':
        pts = [eo.matrix_world @ mathutils.Vector(c) for c in eo.bound_box]
        mn = [min(p[i] for p in pts) * 1000 for i in range(3)]
        mx = [max(p[i] for p in pts) * 1000 for i in range(3)]
        sz = [mx[i] - mn[i] for i in range(3)]
        rot = tuple(round(r * 57.2958, 1) for r in o.rotation_euler)
        mods = [f"{m.type}({getattr(m, 'object', None).name if getattr(m, 'object', None) else ''})" for m in o.modifiers]
        print(f"MESH  {o.name:28s} size=({sz[0]:.1f}, {sz[1]:.1f}, {sz[2]:.1f}) world=[{mn[0]:.1f}..{mx[0]:.1f}, {mn[1]:.1f}..{mx[1]:.1f}, {mn[2]:.1f}..{mx[2]:.1f}] rot={rot} mods={mods}")
    else:
        loc = tuple(round(v * 1000, 1) for v in o.matrix_world.translation)
        print(f"{o.type:5s} {o.name:28s} loc_mm={loc}")
"""
    res = subprocess.run(
        [BLENDER, "-b", str(path), "--python-expr", expr],
        capture_output=True, text=True, check=True,
    )
    started = False
    for line in res.stdout.splitlines():
        if line.startswith("=== BLEND OBJECTS"):
            started = True
        if started:
            print(line)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", type=Path, help="Path to .skp or .blend file")
    ap.add_argument("--max-depth", type=int, default=4, help="Max hierarchy depth for .skp")
    args = ap.parse_args()
    if not args.path.is_file():
        sys.exit(f"File not found: {args.path}")
    ext = args.path.suffix.lower()
    if ext == ".skp":
        dump_skp(args.path, args.max_depth)
    elif ext == ".blend":
        dump_blend(args.path)
    else:
        sys.exit(f"Unsupported extension: {ext}")


if __name__ == "__main__":
    main()
