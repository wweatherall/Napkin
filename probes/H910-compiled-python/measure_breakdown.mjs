#!/usr/bin/env node
// Measure FreeCAD's web worker startup breakdown and count every .py file compiled (SourceFileLoader.source_to_code)
// during boot and building a board, on both /napkin/ and /napkin/tutorial/.
// Serves dist/web with an in-memory instrumentation overlay on freecad/worker.js (never modifies dist/web).
//   node probes/H910-compiled-python/measure_breakdown.mjs [dist/web] [runs=3]
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { open, registerCleanup } from '../../web/lean/tab.mjs';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const WEB_DIR = path.resolve(process.argv[2] || path.join(REPO, 'dist', 'web'));
const RUNS = Number(process.argv[3] || 3);

const MIME = {
  '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.wasm': 'application/wasm', '.json': 'application/json', '.png': 'image/png',
  '.svg': 'image/svg+xml', '.txt': 'text/plain', '.pck': 'application/octet-stream',
  '.data': 'application/octet-stream', '.pack': 'application/octet-stream',
};

const SITECUSTOMIZE_PY = `
import builtins, importlib._bootstrap_external as _ibe, sys, time

_orig_s2c = _ibe.SourceFileLoader.source_to_code
_stats = {
    "py_compiled": [],
    "pre_site_py": [],
    "compile_ms_total": 0.0,
    "compile_ms_by_root": {"worker": 0.0, "freecad": 0.0, "stdlib": 0.0, "other": 0.0},
    "compile_count_by_root": {"worker": 0, "freecad": 0, "stdlib": 0, "other": 0},
    "scan_ms": 0.0,
    "identity_ms": 0.0,
    "ready_made_used": False,
}
builtins._H910_STATS = _stats

# Check whether any module loaded BEFORE sitecustomize was missing a .pyc cache (i.e. had to compile .py).
import importlib.util as _iu, os as _os
for _m in list(sys.modules.values()):
    _p = getattr(_m, "__file__", None) or ""
    if _p.endswith(".py") and not _p.endswith("sitecustomize.py"):
        if not _os.path.isfile(_iu.cache_from_source(_p)):
            _stats["pre_site_py"].append(_p)
_stats["pre_site_py"].sort()

def _bucket(path):
    p = str(path or "")
    if p.startswith("/napkin/worker"): return "worker"
    if p.startswith("/freecad"): return "freecad"
    if p.startswith("/lib"): return "stdlib"
    return "other"

def _timed_s2c(self, data, path, *, _optimize=-1):
    t0 = time.perf_counter()
    code = _orig_s2c(self, data, path, _optimize=_optimize)
    dt = (time.perf_counter() - t0) * 1000.0
    p = str(path)
    if not p.endswith("sitecustomize.py"):
        b = _bucket(p)
        _stats["compile_ms_total"] += dt
        _stats["compile_ms_by_root"][b] += dt
        _stats["compile_count_by_root"][b] += 1
        _stats["py_compiled"].append([p, round(dt, 3)])
    return code

_ibe.SourceFileLoader.source_to_code = _timed_s2c

_orig_exec = _ibe.SourceLoader.exec_module
def _timed_exec(self, module):
    name = getattr(module, "__name__", "")
    res = _orig_exec(self, module)
    if name == "op_contracts":
        _orig_scan = module._scan_worker
        def _wrapped_scan(*a, **kw):
            t0 = time.perf_counter()
            out = _orig_scan(*a, **kw)
            _stats["scan_ms"] += (time.perf_counter() - t0) * 1000.0
            return out
        module._scan_worker = _wrapped_scan
        _orig_rm = module.ready_made
        def _wrapped_rm():
            out = _orig_rm()
            if out is not None:
                _stats["ready_made_used"] = True
            return out
        module.ready_made = _wrapped_rm
    return res
_ibe.SourceLoader.exec_module = _timed_exec
`;

const BOOT_DUMP_PY = [
  'import builtins, json, os, time, serve',
  's = builtins._H910_STATS',
  's["ready_made_used"] = bool(os.environ.get("NAPKIN_READY_MADE"))',
  'if not s["ready_made_used"]:',
  '    t0 = time.perf_counter()',
  '    serve._compute_worker_identity()',
  '    s["identity_ms"] = (time.perf_counter() - t0) * 1000.0',
  'open("/tmp/h910_boot.json", "w").write(json.dumps(s))',
].join('\n');

const BOARD_DUMP_PY = 'import builtins, json; open("/tmp/h910_board.json", "w").write(json.dumps(builtins._H910_STATS))';

function instrumentWorkerJs(src) {
  const header =
    `const _h910_t0 = performance.now();\n` +
    `const _h910_marks = {};\n` +
    `const _h910_sc = ${JSON.stringify(SITECUSTOMIZE_PY)};\n` +
    `const _h910_boot_py = ${JSON.stringify(BOOT_DUMP_PY)};\n` +
    `const _h910_board_py = ${JSON.stringify(BOARD_DUMP_PY)};\n` +
    `let _h910_synced = false;\n`;
  let out = header + src;
  const rep = (old, repStr) => {
    if (!out.includes(old)) throw new Error('worker.js pattern not found: ' + old);
    out = out.replace(old, repStr);
  };
  rep(
    "M.ENV.HOME = '/home/web';",
    "M.ENV.HOME = '/home/web'; try { M.FS.mkdir('/lib'); } catch (e) {} try { M.FS.mkdir('/lib/python3.14'); } catch (e) {} M.FS.writeFile('/lib/python3.14/sitecustomize.py', _h910_sc);"
  );
  rep(
    'const mod = M = await createFreeCAD(self.Module);',
    '_h910_marks.beforeCreate = performance.now() - _h910_t0; const mod = M = await createFreeCAD(self.Module); _h910_marks.afterCreate = performance.now() - _h910_t0;'
  );
  rep(
    "mod.FS.writeFile('/tmp/napkin_web.json'",
    "_h910_marks.afterFetch = performance.now() - _h910_t0; mod.FS.writeFile('/tmp/napkin_web.json'"
  );
  rep(
    'ready = true;',
    `_h910_marks.afterStart = performance.now() - _h910_t0; run(_h910_boot_py); _h910_marks.bootPy = JSON.parse(mod.FS.readFile('/tmp/h910_boot.json', { encoding: 'utf8' })); console.log('H910_BOOT ' + JSON.stringify(_h910_marks)); ready = true;`
  );
  rep(
    "run('napkin_web.feed_file(\"/tmp/in.json\")');",
    `run('napkin_web.feed_file("/tmp/in.json")'); if (!_h910_synced && line.includes('new_board')) { _h910_synced = true; run(_h910_board_py); console.log('H910_BOARD ' + M.FS.readFile('/tmp/h910_board.json', { encoding: 'utf8' })); }`
  );
  return out;
}

async function serveInstrumented(dir) {
  const root = path.resolve(dir);
  const server = http.createServer((q, r) => {
    const clean = path.normalize(decodeURIComponent(q.url.split('?')[0]));
    const rel = clean.endsWith('/') ? clean + 'index.html' : clean;
    const file = path.join(root, rel);
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
      r.statusCode = 404; r.end(); return;
    }
    if (rel.endsWith('/freecad/worker.js')) {
      r.setHeader('content-type', 'text/javascript');
      r.end(instrumentWorkerJs(fs.readFileSync(file, 'utf8')));
      return;
    }
    r.setHeader('content-type', MIME[path.extname(file)] ?? 'application/octet-stream');
    fs.createReadStream(file).pipe(r);
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  const unregister = registerCleanup(() => { try { server.close(); } catch {} });
  return { url: `http://127.0.0.1:${server.address().port}/`, close() { unregister(); server.close(); } };
}

async function runOne(url, kind) {
  const tab = await open({ width: 1280, height: 800, dpr: 1, mobile: false, autoAttach: false });
  try {
    let boot = null, board = null, helloAt = null, usableAt = null;
    tab.on(async (m) => {
      if (m.method === 'Target.attachedToTarget') {
        try { await tab.send('Runtime.enable', {}, m.params.sessionId); } catch {}
      } else if (m.method === 'Runtime.consoleAPICalled') {
        const txt = m.params.args.map((a) => a.value ?? a.description ?? '').join(' ');
        if (txt.startsWith('H910_BOOT ')) boot = JSON.parse(txt.slice('H910_BOOT '.length));
        else if (txt.startsWith('H910_BOARD ')) board = JSON.parse(txt.slice('H910_BOARD '.length));
        else if (/NAPKIN hello received/.test(txt) && helloAt === null) helloAt = performance.now();
      }
    });
    await tab.send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true });

    const t0 = performance.now();
    await tab.goto(url);

    const ask = (js) => tab.evaluate(js).catch(() => undefined);
    const deadline = t0 + 45000;
    while (performance.now() < deadline && (!boot || helloAt === null || usableAt === null)) {
      if (usableAt === null && await ask("Boolean(document.getElementById('loading')?.hidden)")) usableAt = performance.now();
      const fcErr = await ask("document.querySelector('#freecad span')?.textContent || ''");
      if (fcErr && fcErr.includes("couldn't start")) {
        console.error('Worker logs:', tab.logs.slice(-25));
        throw new Error(`Worker failed (${kind}): ${fcErr}`);
      }
      await tab.waitForTimeout(40);
    }
    if (!boot) throw new Error(`H910_BOOT never arrived (${kind})`);

    if (kind === 'napkin') {
      // Build and paint a board right through the live Web Worker.
      await tab.evaluate(`(() => {
        window.napkinWorker.send(JSON.stringify({ cmd: 'open', model: '/tmp/napkin/probe.FCStd', seq: 99, fresh: true }) + '\\n');
        window.napkinWorker.send(JSON.stringify({
          cmd: 'sync', model: '/tmp/napkin/probe.FCStd', seq: 100,
          oplog: { format: 'oplog/0.1', units: 'mm', ops: [
            { type: 'rect', plane: { normal: [0,0,1], origin: [0,0,0] }, size: [400, 300], id: 'r1' },
            { type: 'new_board', target: { rect: 'r1' }, distance: 25, body: 'b1', id: 'pp1' },
            { type: 'set_material', targets: ['b1'], material: 'white-oak', id: 'pt1' },
          ], reserved_ids: ['r1', 'pp1', 'b1', 'pt1'], removed: [], groups: {} },
          outdir: '/tmp/napkin/out', delay_ms: 0, drawing: false,
        }) + '\\n');
      })()`);
    }
    while (performance.now() < deadline && !board) await tab.waitForTimeout(40);
    if (!board) throw new Error(`H910_BOARD never arrived (${kind})`);

    return {
      kind,
      pageUsableMs: Math.round(usableAt - t0),
      pageHelloMs: Math.round(helloAt - t0),
      workerTotalMs: Math.round(boot.afterStart),
      createFreeCADMs: Math.round(boot.afterCreate - boot.beforeCreate),
      fetchWorkerMs: Math.round(boot.afterFetch - boot.afterCreate),
      napkinStartMs: Math.round(boot.afterStart - boot.afterFetch),
      readyMadeUsed: boot.bootPy.ready_made_used,
      preSiteUncached: boot.bootPy.pre_site_py,
      bootCompiled: boot.bootPy.py_compiled,
      bootCompileTotalMs: Math.round(boot.bootPy.compile_ms_total),
      bootCompileByRoot: Object.fromEntries(Object.entries(boot.bootPy.compile_ms_by_root).map(([k, v]) => [k, Math.round(v)])),
      bootCompileCountByRoot: boot.bootPy.compile_count_by_root,
      scanMs: Math.round(boot.bootPy.scan_ms),
      identityMs: Math.round(boot.bootPy.identity_ms),
      totalCompiledAfterBoard: board.py_compiled.length,
      boardExtraCompiled: board.py_compiled.slice(boot.bootPy.py_compiled.length),
    };
  } finally {
    await tab.close();
  }
}

const med = (arr) => [...arr].sort((a, b) => a - b)[Math.floor(arr.length / 2)];

const srv = await serveInstrumented(WEB_DIR);
try {
  const targets = [['napkin', srv.url]];
  if (fs.existsSync(path.join(WEB_DIR, 'tutorial', 'index.html'))) targets.push(['tutorial', srv.url + 'tutorial/']);
  for (const [kind, url] of targets) {
    const rs = [];
    for (let i = 1; i <= RUNS; i++) {
      const r = await runOne(url, kind);
      rs.push(r);
      console.error(
        `[${kind} run ${i}/${RUNS}] pageUsable=${r.pageUsableMs}ms pageHello=${r.pageHelloMs}ms ` +
        `worker=${r.workerTotalMs}ms (create=${r.createFreeCADMs} fetch=${r.fetchWorkerMs} start=${r.napkinStartMs}) | ` +
        `ready_made=${r.readyMadeUsed} preSiteUncached=${r.preSiteUncached.length} ` +
        `bootCompiled=${r.bootCompiled.length} (${r.bootCompileTotalMs}ms) scan=${r.scanMs}ms id=${r.identityMs}ms ` +
        `afterBoardCompiled=${r.totalCompiledAfterBoard}`
      );
      if (r.preSiteUncached.length) console.error('  preSiteUncached:', r.preSiteUncached.slice(0, 10));
      if (r.bootCompiled.length) console.error('  bootCompiled:', r.bootCompiled.slice(0, 10));
      if (r.boardExtraCompiled.length) console.error('  boardExtraCompiled:', r.boardExtraCompiled);
    }
    const m = (fn) => med(rs.map(fn));
    console.log(
      `MEDIAN ${kind}: worker=${m((r) => r.workerTotalMs)}ms ` +
      `(create=${m((r) => r.createFreeCADMs)} fetch=${m((r) => r.fetchWorkerMs)} start=${m((r) => r.napkinStartMs)}), ` +
      `ready_made=${rs[0].readyMadeUsed}, preSiteUncached=${rs[0].preSiteUncached.length}, ` +
      `compiledTotalAfterBoard=${rs[0].totalCompiledAfterBoard} (${m((r) => r.bootCompileTotalMs)}ms), ` +
      `scan=${m((r) => r.scanMs)}ms, id=${m((r) => r.identityMs)}ms`
    );
  }
} finally {
  srv.close();
}
