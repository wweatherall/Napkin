#!/usr/bin/env python3
"""Pips on the website as a small folder beside Napkin's page: napkin/tutorial/ loads Godot's engine (index.wasm,
index.js) and FreeCAD from ../ (the live /napkin/ page, the same builds) and brings only its own page, its .pck, Napkin's
worker files and the wood. So the site's git history gets ~6 MB, not ~90.
    probes/pips/make_tutorial_folder.py dist/web <out folder>
If the live /napkin/ page moves to another Godot version, this .pck must be rebuilt with it."""
import json, os, re, shutil, sys
src, out = sys.argv[1:]
shutil.rmtree(out, ignore_errors=True)
os.makedirs(out)
for name in ["index.html", "index.pck", "about.html", "napkin_worker.js", "LICENSE_DEJAVU.txt", "version.txt",
             "index.icon.png", "index.apple-touch-icon.png", "index.png", "index.audio.worklet.js", "index.audio.position.worklet.js"]:
    if os.path.exists(os.path.join(src, name)): shutil.copy(os.path.join(src, name), out)
for d in ["worker", "resources"]: shutil.copytree(os.path.join(src, d), os.path.join(out, d))
def put(path, old, new):
    text = open(path).read(); assert text.count(old) == 1, old; open(path, "w").write(text.replace(old, new))
page = os.path.join(out, "index.html")
put(page, '<script src="index.js"></script>', '<script src="../index.js"></script>')
put(page, '"executable":"index"', '"executable":"../index","mainPack":"index.pck"')
put(page, '"index.wasm":', '"../index.wasm":')
put(page, 'engine.init("index")', 'engine.init("../index")')
# FreeCAD's worker.js finds its wasm beside itself and Napkin's files in ../worker/: this copy takes the wasm from the
# live page's freecad/ and Napkin's files from this folder's worker/.
fc = os.path.join(src, "freecad")
os.makedirs(os.path.join(out, "freecad"))
shutil.copy(os.path.join(fc, "start.js"), os.path.join(out, "freecad"))
worker = open(os.path.join(fc, "worker.js")).read()
old = "const here = new URL('./', self.location.href).href;"
assert worker.count(old) == 1
open(os.path.join(out, "freecad", "worker.js"), "w").write(worker.replace(old, "const here = new URL('../../freecad/', self.location.href).href;   // the live /napkin/ page's FreeCAD (Pips)"))
size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
print(f"{out}: {size / 1e6:.1f} MB")
