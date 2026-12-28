#!/usr/bin/env python3
"""Pips on the website as a small folder beside Napkin's page: napkin/tutorial/ loads Godot's engine (index.wasm,
index.js) and FreeCAD from ../ (the live /napkin/ page, the same builds) and brings only its own page, its .pck, Napkin's
worker files and the wood. So the site's git history gets ~6 MB, not ~90.
    tools/MAKE_THE_TUTORIAL_FOLDER.py <dist/web> <the game's pack> <out folder>       (tools/BUILD_THE_WEB_PAGE.sh runs it)
GitHub Pages lets browsers keep files for 10 minutes, and Safari on an iPhone kept the old game after a reload
(William, 2026-12-28). So this folder's own files carry the build's version in their addresses: index-<v>.pck and
v-<v>/ (the worker files, the wood, napkin_worker.js and FreeCAD's start). Only index.html keeps its name, and a
reload fetches the page itself again. The live page's engine and FreeCAD keep theirs, so they stay saved.
Both come from one build and go up together, so they always fit each other."""
import os, re, shutil, sys
src, game, out = sys.argv[1:]
ver = open(os.path.join(src, "version.txt")).read().strip()[:8] or "0"
pck = f"index-{ver}.pck"
own = f"v-{ver}"
shutil.rmtree(out, ignore_errors=True)
os.makedirs(os.path.join(out, own))
for name in ["index.html", "about.html", "LICENSE_DEJAVU.txt", "version.txt",
             "index.icon.png", "index.apple-touch-icon.png", "index.png"]:
    if os.path.exists(os.path.join(src, name)): shutil.copy(os.path.join(src, name), out)
shutil.copy(game, os.path.join(out, pck))
shutil.copy(os.path.join(src, "napkin_worker.js"), os.path.join(out, own))
for d in ["worker", "resources"]: shutil.copytree(os.path.join(src, d), os.path.join(out, own, d))
def put(path, old, new):
    text = open(path).read(); assert text.count(old) == 1, old; open(path, "w").write(text.replace(old, new))
page = os.path.join(out, "index.html")
put(page, '<script src="index.js"></script>', '<script src="../index.js"></script>')
put(page, '<script src="napkin_worker.js"></script>', f'<script src="{own}/napkin_worker.js"></script>')
put(page, '"executable":"index"', f'"executable":"../index","mainPack":"{pck}"')
put(page, re.search(r'"index\.pck":\d+', open(page).read())[0], f'"{pck}":{os.path.getsize(game)}')
put(page, '"index.wasm":', '"../index.wasm":')
put(page, 'engine.init("index")', 'engine.init("../index")')
put(page, 'preloadFile("resources/" + name', f'preloadFile("{own}/resources/" + name')
put(page, 'napkinWorker.start("freecad/start.js"', f'napkinWorker.start("{own}/freecad/start.js"')
# FreeCAD's worker.js finds its wasm beside itself and Napkin's files in ../worker/: this copy takes the wasm from the
# live page's freecad/ and Napkin's files from this version's worker/.
fc = os.path.join(src, "freecad")
os.makedirs(os.path.join(out, own, "freecad"))
shutil.copy(os.path.join(fc, "start.js"), os.path.join(out, own, "freecad"))
worker = open(os.path.join(fc, "worker.js")).read()
old = "const here = new URL('./', self.location.href).href;"
assert worker.count(old) == 1
open(os.path.join(out, own, "freecad", "worker.js"), "w").write(worker.replace(
    old, "const here = new URL('../../../freecad/', self.location.href).href;   // the live /napkin/ page's FreeCAD (Pips)"))
size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
print(f"{out}: {size / 1e6:.1f} MB, version {ver}")
