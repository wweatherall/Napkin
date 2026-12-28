#!/usr/bin/env python3
"""The tutorial page in less memory (docs/web-preview.md, "Less memory"): a folder that works by itself.
    make_lean_tutorial.py <web export> <FreeCAD's web build> <out folder> [--count | --split <folder with used/ and wasmcold>] [--requests sent.json]
<web export> is viewport/ exported by the lean Godot (web/lean/README.md). --count makes the page that records which
functions run (record_used.mjs reads them); --split cuts both programs by what was recorded; with neither, both stay whole."""
import argparse, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
a = argparse.ArgumentParser(); a.add_argument("web"); a.add_argument("freecad"); a.add_argument("out")
a.add_argument("--count", action="store_true"); a.add_argument("--split"); a.add_argument("--wasmcold", default="wasmcold")
a.add_argument("--requests", default=os.path.join(HERE, "used", "requests.json")); a.add_argument("--piece", default="250000")
o = a.parse_args(); out = o.out
shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
def cp(src, *to): shutil.copy(src, os.path.join(out, *to))
for f in os.listdir(o.web): cp(os.path.join(o.web, f))
for f in ["web/about.html", "web/napkin_worker.js", "viewport/fonts/LICENSE_DEJAVU.txt", "web/lean/cold.js", "web/lean/lean.js"]: cp(os.path.join(ROOT, f))
shutil.copytree(o.freecad, os.path.join(out, "freecad"), ignore=shutil.ignore_patterns("README.md", "sizes.md"))
cp(os.path.join(ROOT, "web/freecad_start.js"), "freecad", "start.js")
os.makedirs(os.path.join(out, "worker"))
for f in sorted(os.listdir(os.path.join(ROOT, "worker"))):
    if f.endswith(".py") and not f.startswith("test_"): cp(os.path.join(ROOT, "worker", f), "worker")
json.dump(sorted(os.listdir(os.path.join(out, "worker"))), open(os.path.join(out, "worker/files.json"), "w"))
os.makedirs(os.path.join(out, "resources/materials")); shutil.copytree(os.path.join(ROOT, "materials/textures"), os.path.join(out, "resources/materials/textures"))
cp(os.path.join(ROOT, "viewport/preferences.gd"), "resources")
# Safari can't compile a type note inside a module-level `if` (tools/BUILD_THE_WEB_PAGE.sh)
p = os.path.join(out, "freecad/python.data"); b = open(p, "rb").read(); open(p, "wb").write(b.replace(b"\n    _theme: Theme\n", b"\n    #theme: Theme\n"))
subprocess.run(["node", os.path.join(HERE, "pack_freecad.cjs"), out, o.requests], check=True)
cp(os.path.join(HERE, "lean_start.js"), "freecad", "start.js")
sizes = {}
for name, path in (("godot", "index"), ("freecad", "freecad/FreeCADCmd")):
    whole = os.path.join(out, path + ".wasm")
    if o.count:
        subprocess.run([o.wasmcold, "count", whole, whole + ".new"], check=True); os.replace(whole + ".new", whole)
    elif o.split:
        tmp = os.path.join(out, "tmp"); os.makedirs(tmp)
        subprocess.run([o.wasmcold, "split", whole, os.path.join(o.split, name + ".bin"), tmp, o.piece], check=True)
        for f in os.listdir(tmp): os.replace(os.path.join(tmp, f), os.path.join(out, path + {"main.wasm": ".wasm", "main.data": ".data"}.get(f, "." + f)))
        os.rmdir(tmp)
def put(name, *pairs):
    path = os.path.join(out, name); text = open(path).read()
    for old, new in pairs: assert text.count(old) == 1, (name, old, text.count(old)); text = text.replace(old, new)
    open(path, "w").write(text)
res = os.path.join(out, "resources")
files = {os.path.relpath(os.path.join(d, f), res): os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(res) for f in sorted(fs)}
page = open(os.path.join(out, "index.html")).read()
put("index.html", ("{/*FILES*/}", json.dumps(files)), (re.search(r'"index.wasm":\d+', page)[0], f'"index.wasm":{os.path.getsize(os.path.join(out, "index.wasm"))}'),
    ('<script src="index.js"></script>', '<script src="cold.js"></script><script src="lean.js"></script>\n<script src="index.js"></script>'),
    ('Promise.all(Object.keys(FILES).map(', 'const LATER = /[.]jpg$/;\n  Promise.all(Object.keys(FILES).filter((name) => !LATER.test(name)).map('),
    ('.then(() => { napkinWorker.start(', '.then(() => { for (const name of Object.keys(FILES).filter((name) => LATER.test(name))) engine.copyToFS("/Resources/" + name, { later: "resources/" + name, size: FILES[name] }); const startFreeCAD = () => { napkinWorker.start('),
    ('freecad); freecad({}); return engine.startGame(); })', 'freecad); freecad({}); }; return engine.startGame().then(() => startFreeCAD); })'),
    ('.then(() => { $("loading").hidden = true;', '.then((startFreeCAD) => { $("loading").hidden = true; napkinStarted(startFreeCAD);'))
# Godot's loader read the program through a copy of the response, and the unread original kept every byte until it was collected
put("index.js", ("FS.writeFile(path,new Uint8Array(buffer))", "napkinPutFile(FS,path,buffer)"), ("new Response(response.clone().body,", "new Response(response.body,"))
if o.count or not o.split:      # nothing to load later: cold.js only keeps the names the page uses
    shutil.copy(os.path.join(HERE, "count.js"), os.path.join(out, "cold.js"))
shutil.copy(os.path.join(ROOT, "web/lean/VERSION"), os.path.join(out, "version.txt")) if os.path.exists(os.path.join(ROOT, "web/lean/VERSION")) else None
source = open(os.path.join(o.freecad, "SOURCE.txt")).readline().strip() if os.path.exists(os.path.join(o.freecad, "SOURCE.txt")) else ""
put("about.html", ("<!--FREECAD_SOURCE-->", f'<a href="{source}">The source of this build</a>.' if source else ""))
print(f"{out}: {sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs) / 1e6:.1f} MB")
