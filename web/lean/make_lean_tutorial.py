#!/usr/bin/env python3
"""The tutorial page in less memory (docs/web-preview.md, "Less memory"): a folder that works by itself.
    make_lean_tutorial.py <web export> <FreeCAD's web build> <out folder> [--count | --split <folder with used/ and wasmcold>] [--requests sent.json]
<web export> is viewport/ exported by the lean Godot (web/lean/README.md). --count makes the page that records which
functions run (record_used.mjs reads them); --split cuts both programs by what was recorded; with neither, both stay whole."""
import argparse, json, os, re, shutil, struct, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
a = argparse.ArgumentParser(); a.add_argument("web"); a.add_argument("freecad"); a.add_argument("out")
a.add_argument("--count", action="store_true"); a.add_argument("--split"); a.add_argument("--wasmcold", default="wasmcold")
a.add_argument("--requests", default=os.path.join(HERE, "used", "requests.json")); a.add_argument("--piece", default="250000")
o = a.parse_args(); out = o.out
shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
def cp(src, *to): shutil.copy(src, os.path.join(out, *to))
for f in os.listdir(o.web): cp(os.path.join(o.web, f))
for f in ["web/about.html", "web/napkin_worker.js", "viewport/fonts/LICENSE_DEJAVU.txt", "web/lean/lean.js"]: cp(os.path.join(ROOT, f))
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
open(os.path.join(out, "cold.js"), "w").write("".join(open(os.path.join(HERE, f)).read() for f in ["bytes_now.js", "count.js"]))
subprocess.run(["node", os.path.join(HERE, "pack_freecad.cjs"), out, o.requests], check=True)
cp(os.path.join(HERE, "lean_start.js"), "freecad", "start.js")
# index.pck in stretches of a quarter megabyte, for lean.js inStretches(), and which of them hold the kittens' coats: those stay with the page
pck, STRETCH = open(os.path.join(out, "index.pck"), "rb").read(), 1 << 18
for i in range(0, len(pck), STRETCH): open(os.path.join(out, f"index.pck.{i // STRETCH}"), "wb").write(pck[i:i + STRETCH])
start, at = struct.unpack("<QQ", pck[24:40]); assert pck[:4] == b"GDPC" and pck[4] == 3, "another Godot's pack: read its header again"
keep = set(); count, = struct.unpack("<I", pck[at:at + 4]); at += 4
for _ in range(count):
    n, = struct.unpack("<I", pck[at:at + 4]); name = pck[at + 4:at + 4 + n].rstrip(b"\0").decode(); at += 4 + n
    place, size = struct.unpack("<QQ", pck[at:at + 16]); at += 36
    if name.startswith("pips/kittens/coats/") or re.match(r"\.godot/imported/(tabby|orange_tabby|grey_tabby|tortoiseshell|siamese|black|white)[^/]*\.ctex", name): keep |= set(range((start + place) // STRETCH, (start + place + size - 1) // STRETCH + 1))
for name, path in (("godot", "index"), ("freecad", "freecad/FreeCADCmd")):
    whole = os.path.join(out, path + ".wasm")
    if o.count:
        subprocess.run([o.wasmcold, "count", whole, whole + ".new"], check=True); os.replace(whole + ".new", whole)
    elif o.split:
        tmp = os.path.join(out, "tmp"); os.makedirs(tmp)
        subprocess.run([o.wasmcold, "split", whole, os.path.join(o.split, name + ".bin"), tmp, o.piece], check=True)
        for f in os.listdir(tmp): os.replace(os.path.join(tmp, f), os.path.join(out, path + {"main.wasm": ".wasm", "main.data": ".data"}.get(f, "." + f)))
        os.rmdir(tmp)
if o.split: open(os.path.join(out, "cold.js"), "w").write("".join(open(os.path.join(HERE, f)).read() for f in ["bytes_now.js", "cold.js"]))
def put(name, *pairs):
    path = os.path.join(out, name); text = open(path).read()
    for old, new in pairs: assert text.count(old) == 1, (name, old, text.count(old)); text = text.replace(old, new)
    open(path, "w").write(text)
res = os.path.join(out, "resources")
files = {os.path.relpath(os.path.join(d, f), res): os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(res) for f in sorted(fs)}
page = open(os.path.join(out, "index.html")).read()
put("index.html", ("{/*FILES*/}", json.dumps(files)), (re.search(r'"index.wasm":\d+', page)[0], f'"index.wasm":{os.path.getsize(os.path.join(out, "index.wasm"))}'),
    ('<script src="index.js"></script>', f'<script src="cold.js"></script><script src="lean.js"></script><script>napkinKeep = {sorted(keep)};</script>' '\n<script src="index.js"></script>'),
    ('Promise.all(Object.keys(FILES).map(', 'const LATER = /[.]jpg$/;\n  Promise.all(Object.keys(FILES).filter((name) => !LATER.test(name)).map('),
    ('.then(() => { napkinWorker.start(', '.then(() => { for (const name of Object.keys(FILES).filter((name) => LATER.test(name))) engine.copyToFS("/Resources/" + name, { later: "resources/" + name, size: FILES[name] }); const startFreeCAD = () => { napkinWorker.start('),
    ('freecad); freecad({}); return engine.startGame(); })', 'freecad); freecad({}); }; return engine.startGame().then(() => startFreeCAD); })'),
    ('.then(() => { $("loading").hidden = true;', '.then((startFreeCAD) => { $("loading").hidden = true; napkinStarted(startFreeCAD);'))
# Godot's loader read the program through a copy of the response, and the unread original kept every byte until it was collected
put("index.js", ("FS.writeFile(path,new Uint8Array(buffer))", "napkinPutFile(FS,path,buffer)"), ("new Response(response.clone().body,", "new Response(response.body,"))
shutil.copy(os.path.join(ROOT, "web/lean/VERSION"), os.path.join(out, "version.txt")) if os.path.exists(os.path.join(ROOT, "web/lean/VERSION")) else None
source = open(os.path.join(o.freecad, "SOURCE.txt")).readline().strip() if os.path.exists(os.path.join(o.freecad, "SOURCE.txt")) else ""
put("about.html", ("<!--FREECAD_SOURCE-->", f'<a href="{source}">The source of this build</a>.' if source else ""))
print(f"{out}: {sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs) / 1e6:.1f} MB")
