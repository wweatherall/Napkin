#!/usr/bin/env node
// pack_freecad.cjs <web folder> [requests.json]: makes <web folder>/freecad/boot.pack and files.json for lazy_files.js.
// Starts the FreeCAD in the folder once, plays the requests (one JSON line each, recorded from the game), and notes every file
// it opens. Python's modules among them are compiled here by that same Python, so the page neither reads nor compiles
// their sources (62 of Napkin's own took 2.5 s and 5 MB at each start). It then starts once more from what it made, and
// adds the files that still had to be fetched while starting.
const fs = require("fs"), path = require("path"), { start } = require("./in_node.cjs");
const [folder, asked, second] = process.argv.slice(2), fc = path.join(folder, "freecad"), opened = new Set();
// FreeCAD's cards for metals, plastics and the like: Napkin's boards are wood, from its own cards, and the first board read all 160 (5 MB)
const LEFT_OUT = /\/Mod\/Material\/Resources\/Materials\/(?!.*Default)/;
const quiet = () => {}; console.warn = quiet; const log = console.log; console.log = quiet;
const lines = asked ? JSON.parse(fs.readFileSync(asked, "utf8")) : [];
const index_of = path.join(fc, "files.json"), pack_of = path.join(fc, "boot.pack");
if (second) {
  const missed = new Set();
  start({ folder, before: () => { self.napkinFiles = { read: (p) => missed.add(p) }; }, onMessage: (m) => { if (m.error) { log(m.error); process.exit(1); } if (m.ready) setTimeout(() => {
    for (const l of lines) self.onmessage({ data: l });
    const index = JSON.parse(fs.readFileSync(index_of, "utf8")), had = new Set(index["boot.pack"].map((f) => f[0])), more = []; let at = fs.statSync(pack_of).size;
    for (const p of [...missed].filter((p) => !had.has(p))) { const b = Buffer.from(self.napkinModule.FS.readFile(p)); more.push(b); index["boot.pack"].push([p, at, b.length]); at += b.length; }
    for (const name of Object.keys(index)) if (name !== "boot.pack") { index[name] = index[name].filter((f) => !missed.has(f[0])); if (!index[name].length) delete index[name]; }
    fs.appendFileSync(pack_of, Buffer.concat(more)); fs.writeFileSync(index_of, JSON.stringify(index));
    log(`${more.length} more files read while starting: boot.pack is ${(at / 1e6).toFixed(1)} MB`); process.exit(0);
  }, 50); } });
} else start({ folder,
  before: (M) => M.preRun.push((m) => { const FS = m.FS, open = FS.open; FS.open = function (p, ...a) { const s = open.call(this, p, ...a); if (s && s.path && !((s.flags & 3))) opened.add(s.path); return s; }; }),
  onMessage: (m) => { if (m.error) { log(m.error); process.exit(1); } if (m.ready) setTimeout(finish, 50); } });
function finish() {
  for (const l of lines) self.onmessage({ data: l });
  const M = self.napkinModule, FS = M.FS, seen = [...opened], run = (code) => { if (M.ccall("freecad_run_python", "number", ["string"], [code])) throw new Error("Python: " + code.slice(0, 80)); };
  const walk = (p, out = []) => { for (const n of FS.readdir(p)) { if (n === "." || n === "..") continue; const q = (p === "/" ? "" : p) + "/" + n; if (/^\/(proc|dev|tmp|home)$/.test(q)) continue; const s = FS.stat(q); FS.isDir(s.mode) ? walk(q, out) : out.push([q, s.size]); } return out; };
  const all = walk("/").filter(([p]) => !p.includes("/__pycache__/") && !LEFT_OUT.test(p)), there = new Map(all);
  run(`import json, marshal, sys, model, op_contracts, serve
json.dump(sorted({m.__file__ for m in list(sys.modules.values()) if (getattr(m, "__file__", None) or "").endswith(".py")}), open("/tmp/modules.json", "w"))
marshal.dump({"identity": serve.worker_identity(), "contracts": op_contracts.collect_contracts(), "mixins": [[c.__module__, c.__name__] for c in model.action_mixins()]}, open("/tmp/ready", "wb"))`);
  const modules = JSON.parse(FS.readFile("/tmp/modules.json", { encoding: "utf8" })).filter((p) => there.has(p));
  FS.writeFile("/tmp/compile.json", JSON.stringify(modules));
  run(`import json, py_compile, importlib.util as u, os
made = {}
for i, p in enumerate(json.load(open("/tmp/compile.json"))):
    c = "/tmp/pyc-%d" % i
    py_compile.compile(p, c, p, doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    made[u.cache_from_source(p)] = c
json.dump(made, open("/tmp/made.json", "w"))`);
  const made = JSON.parse(FS.readFile("/tmp/made.json", { encoding: "utf8" })), boot = [], index = { "boot.pack": [] };
  let at = 0; const put = (p, b) => { index["boot.pack"].push([p, at, b.length]); boot.push(Buffer.from(b)); at += b.length; };
  for (const [p, c] of Object.entries(made)) put(p, FS.readFile(c));
  put("/napkin/ready.marshal", FS.readFile("/tmp/ready"));           // op_contracts.ready_made()
  for (const p of seen) if (there.has(p) && !p.endsWith(".py")) { put(p, FS.readFile(p)); there.delete(p); }
  fs.writeFileSync(pack_of, Buffer.concat(boot));
  // the rest stays where it was: a file's place in python.data and freecad.data, and Napkin's own files by themselves
  for (const name of ["python.data", "freecad.data"]) {
    const text = fs.readFileSync(path.join(fc, name + ".js"), "utf8"), files = JSON.parse(text.slice(text.lastIndexOf('loadPackage({') + 12, text.lastIndexOf("});") + 1)).files;
    index[name] = files.filter((f) => there.has(f.filename)).map((f) => { there.delete(f.filename); return [f.filename, f.start, f.end - f.start]; });
  }
  for (const [p, size] of there) { if (!p.startsWith("/napkin/worker/")) throw new Error("where is " + p + " from?"); index["../worker/" + p.slice(15)] = [[p, 0, size]]; }
  fs.writeFileSync(index_of, JSON.stringify(index));
  // from here the folder works from the pack
  fs.writeFileSync(path.join(fc, "python.data.js"), ["bytes_now.js", "lazy_files.js"].map((f) => fs.readFileSync(path.join(__dirname, f), "utf8")).join(""));
  fs.writeFileSync(path.join(fc, "freecad.data.js"), "// these files are in files.json too (python.data.js is web/lean/lazy_files.js)\n");
  fs.writeFileSync(path.join(folder, "worker", "files.json"), "[]");
  log(`boot.pack: ${index["boot.pack"].length} files, ${(at / 1e6).toFixed(1)} MB (${modules.length} modules compiled); ${all.length} files listed`);
  require("child_process").execFileSync(process.execPath, [__filename, folder, asked || "", "again"], { stdio: "inherit" });
  process.exit(0);
}
