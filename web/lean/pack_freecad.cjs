#!/usr/bin/env node
// pack_freecad.cjs: compiles Python modules with the page's own FreeCAD Python and builds op_contracts.ready_made().
//   node web/lean/pack_freecad.cjs <web folder> [requests.json]
//     Lean mode (web/lean/make_lean_tutorial.py): makes freecad/boot.pack, freecad/files.json and lazy_files.js.
//   node web/lean/pack_freecad.cjs --compiled-only <web folder> [requests.json]
//     Ordinary web mode (tools/BUILD_THE_WEB_PAGE.sh): makes freecad/pyc-<hash>.pack and worker/compiled-<hash>.pack
//     (no lazy files, no split programs), removes loose worker/*.py, and stamps freecad/start.js and index.html.
const crypto = require("crypto"), fs = require("fs"), path = require("path"), { start } = require("./in_node.cjs");

// FreeCAD's cards for metals, plastics and the like: Napkin's boards are wood, from its own cards, and the first board
// read all 160 (5 MB). Keep Default cards and every parent card Napkin's wood cards inherit (e.g. Appearance/Wood.FCMat).
const LEFT_OUT = /\/Mod\/Material\/Resources\/Materials\/(?!.*Default)/;

// Minimal warmup for --compiled-only: boot, hello, open, units, build + paint a board, and idle save (tick).
const DEFAULT_WARMUP = [
  JSON.stringify({ cmd: "hello" }) + "\n",
  JSON.stringify({ cmd: "open", model: "/tmp/napkin/Untitled.FCStd", seq: 1, fresh: true }) + "\n",
  JSON.stringify({ cmd: "set_units", request_id: 1, model: "/tmp/napkin/Untitled.FCStd", units: "mm:1" }) + "\n",
  JSON.stringify({
    cmd: "sync", model: "/tmp/napkin/Untitled.FCStd", seq: 2,
    oplog: {
      format: "oplog/0.1", units: "mm",
      ops: [
        { type: "rect", plane: { normal: [0, 0, 1], origin: [0, 0, 0] }, size: [400, 300], id: "r1" },
        { type: "new_board", target: { rect: "r1" }, distance: 25, body: "b1", id: "pp1" },
        { type: "set_material", targets: ["b1"], material: "white-oak", id: "pt1" },
      ],
      reserved_ids: ["r1", "pp1", "b1", "pt1"], removed: [], groups: {},
    },
    outdir: "/tmp/napkin/out", delay_ms: 0, drawing: false,
  }) + "\n",
];

// Pack [destPath, Buffer] pairs into one binary blob: [uint32le headerLen][UTF-8 JSON [[path, offset, len], ...]][bytes].
function packEntries(entries) {
  const index = [], chunks = [];
  let at = 0;
  for (const [destPath, buf] of entries) {
    const b = Buffer.from(buf);
    index.push([destPath, at, b.length]);
    chunks.push(b);
    at += b.length;
  }
  const head = Buffer.from(JSON.stringify(index), "utf8");
  const len = Buffer.allocUnsafe(4);
  len.writeUInt32LE(head.length, 0);
  return Buffer.concat([len, head, ...chunks]);
}

function shortHash(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex").slice(0, 8);
}

// Find every FreeCAD .FCMat card that Napkin's own wood cards inherit (transitively), e.g. Appearance/Wood.FCMat.
// Throws if a parent UUID named by worker/materials.py is missing from FreeCAD's material cards.
function findParentMaterialCards(M, run) {
  run(`import json, os, re, materials
wanted = set()
for k in materials.SPECIES:
    text = materials.card_text(k, "")
    m_inh = re.search(r"^Inherits:\\n((?:  .*\\n)+)", text, re.M)
    if m_inh:
        wanted.update(re.findall(r'UUID:\\s*["\\']([0-9a-fA-F-]+)["\\']', m_inh.group(1)))
by_uuid, parents_of = {}, {}
mat_root = "/freecad/share/Mod/Material/Resources/Materials"
for root, _dirs, files in os.walk(mat_root):
    for name in files:
        if not name.endswith(".FCMat"):
            continue
        p = os.path.join(root, name)
        t = open(p, encoding="utf-8", errors="replace").read()
        m_gen = re.search(r"^General:\\n((?:  .*\\n)+)", t, re.M)
        if not m_gen:
            continue
        m_u = re.search(r'UUID:\\s*["\\']([0-9a-fA-F-]+)["\\']', m_gen.group(1))
        if not m_u:
            continue
        u = m_u.group(1)
        by_uuid[u] = p
        m_i = re.search(r"^Inherits:\\n((?:  .*\\n)+)", t, re.M)
        if m_i:
            parents_of[u] = re.findall(r'UUID:\\s*["\\']([0-9a-fA-F-]+)["\\']', m_i.group(1))
keep, seen_u, missing, stack = set(), set(), [], list(wanted)
while stack:
    u = stack.pop()
    if u in seen_u:
        continue
    seen_u.add(u)
    p = by_uuid.get(u)
    if not p:
        missing.append(u)
    else:
        keep.add(p)
        stack.extend(parents_of.get(u, ()))
if missing:
    raise RuntimeError("Missing parent material card(s) in FreeCAD: " + ", ".join(sorted(missing)))
json.dump(sorted(keep), open("/tmp/keep_materials.json", "w"))`);
  return JSON.parse(M.FS.readFile("/tmp/keep_materials.json", { encoding: "utf8" }));
}

// Shared core: inside this FreeCAD's own Python, marshal op_contracts.ready_made() (identity, contracts, mixins)
// and compile every loaded .py module (plus any extraPy paths) with UNCHECKED_HASH.
function compileAndMakeReady(M, run, extraPy = []) {
  const FS = M.FS;
  FS.writeFile("/tmp/extra_py.json", JSON.stringify(extraPy));
  run(`import importlib.util as u, json, marshal, os, py_compile, sys, model, op_contracts, serve
ready = {
    "identity": serve.worker_identity(),
    "contracts": op_contracts.collect_contracts(),
    "mixins": [[c.__module__, c.__name__] for c in model.action_mixins()],
}
marshal.dump(ready, open("/tmp/ready", "wb"))
paths = {m.__file__ for m in list(sys.modules.values()) if (getattr(m, "__file__", None) or "").endswith(".py")}
paths.update(json.load(open("/tmp/extra_py.json")))
paths = sorted(p for p in paths if os.path.isfile(p))
made = {}
for i, p in enumerate(paths):
    c = "/tmp/pyc-%d" % i
    py_compile.compile(p, c, p, doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    made[p] = [u.cache_from_source(p), c]
json.dump(made, open("/tmp/made.json", "w"))`);
  const made = JSON.parse(FS.readFile("/tmp/made.json", { encoding: "utf8" }));
  const compiled = {};
  for (const [src, [cachePath, tmpPath]] of Object.entries(made)) {
    compiled[src] = { cachePath, bytes: Buffer.from(FS.readFile(tmpPath)) };
  }
  return { compiled, readyBytes: Buffer.from(FS.readFile("/tmp/ready")) };
}

function shouldKeepFile(p, keptMaterialPaths) {
  return !p.includes("/__pycache__/") && (!LEFT_OUT.test(p) || keptMaterialPaths.has(p));
}

function replaceOnce(filePath, oldStr, newStr) {
  const text = fs.readFileSync(filePath, "utf8");
  const count = text.split(oldStr).length - 1;
  if (count !== 1) throw new Error(`${filePath}: expected 1 occurrence of ${JSON.stringify(oldStr)}, found ${count}`);
  fs.writeFileSync(filePath, text.replace(oldStr, newStr));
}

function runCli() {
  const args = process.argv.slice(2);
  const compiledOnly = args[0] === "--compiled-only";
  if (compiledOnly) args.shift();
  const [folder, asked, second] = args;
  if (!folder) {
    console.error("Usage: node web/lean/pack_freecad.cjs [--compiled-only] <web folder> [requests.json]");
    process.exit(2);
  }
  const fc = path.join(folder, "freecad"), opened = new Set();
  const quiet = () => {}; console.warn = quiet; const log = console.log; console.log = quiet;
  const lines = asked ? JSON.parse(fs.readFileSync(asked, "utf8")) : (compiledOnly ? DEFAULT_WARMUP : []);
  const index_of = path.join(fc, "files.json"), pack_of = path.join(fc, "boot.pack");

  if (!compiledOnly && second) {
    const missed = new Set();
    start({ folder, before: () => { self.napkinFiles = { read: (p) => missed.add(p) }; }, onMessage: (m) => {
      if (m.error) { log(m.error); process.exit(1); }
      if (m.ready) setTimeout(() => {
        for (const l of lines) self.onmessage({ data: l });
        const index = JSON.parse(fs.readFileSync(index_of, "utf8")), had = new Set(index["boot.pack"].map((f) => f[0])), more = [];
        let at = fs.statSync(pack_of).size;
        for (const p of [...missed].filter((p) => !had.has(p))) {
          const b = Buffer.from(self.napkinModule.FS.readFile(p));
          more.push(b); index["boot.pack"].push([p, at, b.length]); at += b.length;
        }
        for (const name of Object.keys(index)) if (name !== "boot.pack") {
          index[name] = index[name].filter((f) => !missed.has(f[0]));
          if (!index[name].length) delete index[name];
        }
        fs.appendFileSync(pack_of, Buffer.concat(more)); fs.writeFileSync(index_of, JSON.stringify(index));
        log(`${more.length} more files read while starting: boot.pack is ${(at / 1e6).toFixed(1)} MB`);
        process.exit(0);
      }, 50);
    } });
    return;
  }

  if (compiledOnly) {
    const wdir = path.join(folder, "worker");
    const pyFiles = fs.readdirSync(wdir).filter((f) => f.endsWith(".py"));
    if (!pyFiles.length) {
      log(`ERROR: no .py files in ${wdir} (run on a freshly staged dist/web)`);
      process.exit(1);
    }
  }

  start({
    folder,
    before: (M) => {
      M.arguments = [];        // Emscripten reads process.argv.slice(2) in Node; don't pass --compiled-only to FreeCADCmd
      M.preRun.push((m) => {
        const FS = m.FS, open = FS.open;
        FS.open = function (p, ...a) {
          const s = open.call(this, p, ...a);
          if (s && s.path && !((s.flags & 3))) opened.add(s.path);
          return s;
        };
      });
    },
    onMessage: (m) => {
      if (m.error) { log(m.error); process.exit(1); }
      if (m.ready) setTimeout(compiledOnly ? finishCompiledOnly : finishLean, 50);
    },
  });

  function runPy(M, code) {
    if (M.ccall("freecad_run_python", "number", ["string"], [code])) throw new Error("Python: " + code.slice(0, 120));
  }

  function finishCompiledOnly() {
    for (const l of lines) self.onmessage({ data: l });
    const M = self.napkinModule, FS = M.FS;
    const run = (code) => runPy(M, code);
    run("import napkin_web; napkin_web.tick()");
    const wdir = path.join(folder, "worker");
    const allWorkerPy = fs.readdirSync(wdir).filter((f) => f.endsWith(".py")).sort().map((f) => "/napkin/worker/" + f);
    // Include every .py opened during boot/warmup too: modules whose import fails (e.g. ssl, lzma, zstd) are evicted
    // from sys.modules, so they would otherwise recompile on every visit.
    const openedPy = [...opened].filter((p) => p.endsWith(".py"));
    const { compiled, readyBytes } = compileAndMakeReady(M, run, [...allWorkerPy, ...openedPy]);

    const fcEntries = [], workerEntries = [];
    for (const [src, { cachePath, bytes }] of Object.entries(compiled)) {
      if (src.startsWith("/napkin/worker/")) {
        // Sourceless /napkin/worker/<name>.pyc: no loose .py sits beside it, so a stale .pyc can never mask a newer .py.
        workerEntries.push([src.slice(0, -3) + ".pyc", bytes]);
      } else {
        fcEntries.push([cachePath, bytes]);
      }
    }
    workerEntries.push(["/napkin/ready.marshal", readyBytes]);

    const fcPack = packEntries(fcEntries);
    const workerPack = packEntries(workerEntries);
    const fcHash = shortHash(fcPack), wHash = shortHash(workerPack);
    const fcPackName = `pyc-${fcHash}.pack`;
    const workerPackName = `compiled-${wHash}.pack`;

    for (const f of fs.readdirSync(fc)) if (/^pyc-[0-9a-f]+\.pack$/.test(f)) fs.unlinkSync(path.join(fc, f));
    for (const f of fs.readdirSync(wdir)) if (f.endsWith(".py") || /^compiled-[0-9a-f]+\.pack$/.test(f)) fs.unlinkSync(path.join(wdir, f));

    fs.writeFileSync(path.join(fc, fcPackName), fcPack);
    fs.writeFileSync(path.join(wdir, workerPackName), workerPack);
    fs.writeFileSync(path.join(wdir, "files.json"), "[]");
    replaceOnce(path.join(fc, "start.js"), "/*NAPKIN_PACKS*/null", JSON.stringify({ freecad: fcPackName, worker: workerPackName }));
    replaceOnce(path.join(folder, "index.html"), 'napkinWorker.start("freecad/start.js"', `napkinWorker.start("freecad/start.js?v=${wHash}-${fcHash}"`);
    log(`compiled Python: ${fcPackName} (${fcEntries.length} FreeCAD/stdlib .pyc, ${(fcPack.length / 1e6).toFixed(2)} MB) + ${workerPackName} (${workerEntries.length - 1} worker .pyc + ready.marshal, ${(workerPack.length / 1e6).toFixed(2)} MB)`);
    process.exit(0);
  }

  function finishLean() {
    for (const l of lines) self.onmessage({ data: l });
    const M = self.napkinModule, FS = M.FS, seen = [...opened];
    const run = (code) => runPy(M, code);
    const walk = (p, out = []) => {
      for (const n of FS.readdir(p)) {
        if (n === "." || n === "..") continue;
        const q = (p === "/" ? "" : p) + "/" + n;
        if (/^\/(proc|dev|tmp|home)$/.test(q)) continue;
        const s = FS.stat(q);
        FS.isDir(s.mode) ? walk(q, out) : out.push([q, s.size]);
      }
      return out;
    };
    const keptMaterials = new Set(findParentMaterialCards(M, run));
    const all = walk("/").filter(([p]) => shouldKeepFile(p, keptMaterials)), there = new Map(all);
    const openedPy = seen.filter((p) => p.endsWith(".py"));
    const { compiled, readyBytes } = compileAndMakeReady(M, run, openedPy);
    const boot = [], index = { "boot.pack": [] };
    let at = 0;
    const put = (p, b) => { index["boot.pack"].push([p, at, b.length]); boot.push(Buffer.from(b)); at += b.length; };
    let compiledCount = 0;
    for (const [src, { cachePath, bytes }] of Object.entries(compiled)) {
      if (!there.has(src)) continue;
      put(cachePath, bytes);
      compiledCount++;
    }
    put("/napkin/ready.marshal", readyBytes);                        // op_contracts.ready_made()
    for (const p of seen) if (there.has(p) && !p.endsWith(".py")) { put(p, FS.readFile(p)); there.delete(p); }
    for (const p of keptMaterials) if (there.has(p)) { put(p, FS.readFile(p)); there.delete(p); }
    fs.writeFileSync(pack_of, Buffer.concat(boot));
    // the rest stays where it was: a file's place in python.data and freecad.data, and Napkin's own files by themselves
    for (const name of ["python.data", "freecad.data"]) {
      const text = fs.readFileSync(path.join(fc, name + ".js"), "utf8");
      const files = JSON.parse(text.slice(text.lastIndexOf("loadPackage({") + 12, text.lastIndexOf("});") + 1)).files;
      index[name] = files.filter((f) => there.has(f.filename)).map((f) => { there.delete(f.filename); return [f.filename, f.start, f.end - f.start]; });
    }
    for (const [p, size] of there) {
      if (!p.startsWith("/napkin/worker/")) throw new Error("where is " + p + " from?");
      index["../worker/" + p.slice(15)] = [[p, 0, size]];
    }
    fs.writeFileSync(index_of, JSON.stringify(index));
    // from here the folder works from the pack
    fs.writeFileSync(path.join(fc, "python.data.js"), ["bytes_now.js", "lazy_files.js"].map((f) => fs.readFileSync(path.join(__dirname, f), "utf8")).join(""));
    fs.writeFileSync(path.join(fc, "freecad.data.js"), "// these files are in files.json too (python.data.js is web/lean/lazy_files.js)\n");
    fs.writeFileSync(path.join(folder, "worker", "files.json"), "[]");
    log(`boot.pack: ${index["boot.pack"].length} files, ${(at / 1e6).toFixed(1)} MB (${compiledCount} modules compiled, ${keptMaterials.size} parent material card(s) kept); ${all.length} files listed`);
    require("child_process").execFileSync(process.execPath, [__filename, folder, asked || "", "again"], { stdio: "inherit" });
    process.exit(0);
  }
}

module.exports = { LEFT_OUT, DEFAULT_WARMUP, packEntries, shortHash, findParentMaterialCards, compileAndMakeReady, shouldKeepFile };
if (require.main === module) runCli();
