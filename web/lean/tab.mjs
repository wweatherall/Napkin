// Shared browser launcher (bare DevTools protocol), process-tree cleanup, and cross-platform memory reader.
// Finds Chrome/Chromium on macOS and Linux (including the Linux cloud box's @sparticuz/chromium) so every web tool
// uses one helper. Bare CDP keeps Network recording off: Playwright's Network domain buffers every download in the
// tab and inflates memory by ~50 MB.
import { execFileSync, spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const SPARTICUZ = '/opt/node-tools/node_modules/@sparticuz/chromium/build/index.js';
const MAC_BROWSERS = [
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
];
const LINUX_BROWSERS = ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'];

let cachedBrowser = null;
const activeCleanups = new Set();
let signalHandlersInstalled = false;

function runAllCleanups() {
  for (const fn of [...activeCleanups]) {
    try { fn(); } catch {}
  }
  activeCleanups.clear();
}

function installSignalHandlers() {
  if (signalHandlersInstalled) return;
  signalHandlersInstalled = true;
  process.on('exit', runAllCleanups);
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) {
    process.on(sig, () => {
      runAllCleanups();
      process.exit(sig === 'SIGINT' ? 130 : sig === 'SIGTERM' ? 143 : 129);
    });
  }
}

export function registerCleanup(fn) {
  installSignalHandlers();
  activeCleanups.add(fn);
  return () => activeCleanups.delete(fn);
}

function isExecutable(p) {
  try { fs.accessSync(p, fs.constants.X_OK); return true; } catch { return false; }
}

function which(name) {
  for (const dir of (process.env.PATH || '').split(path.delimiter)) {
    if (!dir) continue;
    const full = path.join(dir, name);
    if (isExecutable(full)) return full;
  }
  return null;
}

export async function findBrowser() {
  if (cachedBrowser) return cachedBrowser;
  const isMac = process.platform === 'darwin';
  const baseArgs = isMac
    ? ['--headless=new', '--use-angle=metal']
    : ['--headless=new', '--enable-unsafe-swiftshader', '--disable-dev-shm-usage',
       ...(process.getuid?.() === 0 ? ['--no-sandbox'] : [])];

  if (process.env.CHROME) {
    if (!isExecutable(process.env.CHROME)) {
      throw new Error(`CHROME is set to '${process.env.CHROME}', which is not executable`);
    }
    return (cachedBrowser = { executablePath: process.env.CHROME, args: baseArgs, kind: 'env' });
  }
  if (isMac) {
    for (const p of MAC_BROWSERS) {
      if (isExecutable(p)) return (cachedBrowser = { executablePath: p, args: baseArgs, kind: 'mac' });
    }
  } else {
    for (const name of LINUX_BROWSERS) {
      const found = which(name);
      if (found) return (cachedBrowser = { executablePath: found, args: baseArgs, kind: 'linux' });
    }
    if (fs.existsSync(SPARTICUZ)) {
      const sp = (await import(SPARTICUZ)).default;
      const spArgs = sp.args.map((a) => a.replace(/'/g, ''));
      return (cachedBrowser = {
        executablePath: await sp.executablePath(),
        args: [...spArgs, '--enable-unsafe-swiftshader', '--disable-dev-shm-usage'],
        kind: 'sparticuz',
      });
    }
  }
  throw new Error(
    `Couldn't find Chrome or Chromium (${isMac ? MAC_BROWSERS.join(', ') : [...LINUX_BROWSERS, SPARTICUZ].join(', ')}). ` +
    'Install Chrome or set CHROME=/path/to/chrome.'
  );
}

export function browserVersion(executablePath) {
  try {
    return execFileSync(executablePath, ['--version'], { encoding: 'utf8', timeout: 5000 }).trim();
  } catch {
    return path.basename(executablePath);
  }
}

// ---------------- process trees and memory (macOS + Linux) ----------------

const MAC_SNAP_PY = `
import ctypes, json, subprocess, sys
class RUsageInfoV4(ctypes.Structure):
    _fields_ = [("ri_uuid", ctypes.c_uint8 * 16)] + [(f"f{i}", ctypes.c_uint64) for i in range(35)]
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
mode = sys.argv[1]
out = subprocess.check_output(["ps", "-ax", "-o", "pid=,ppid=,command="], text=True)
ch, cmds = {}, {}
for line in out.splitlines():
    parts = line.strip().split(None, 2)
    if len(parts) < 3:
        continue
    pid, ppid, cmd = int(parts[0]), int(parts[1]), parts[2]
    ch.setdefault(ppid, []).append(pid)
    cmds[pid] = cmd
def walk(p):
    res = [p]
    for c in ch.get(p, []):
        res.extend(walk(c))
    return res
def rusage(pid):
    info = RUsageInfoV4()
    if lib.proc_pid_rusage(pid, 4, ctypes.byref(info)) != 0:
        return None
    # f6 = ri_resident_size, f7 = ri_phys_footprint, f28 = ri_lifetime_max_phys_footprint
    return {
        "pid": pid,
        "now": round(info.f7 / 1048576.0, 2),
        "peak": round(info.f28 / 1048576.0, 2),
        "rss": round(info.f6 / 1048576.0, 2),
        "cmd": cmds.get(pid, ""),
    }
if mode == "tree":
    root = int(sys.argv[2])
    pids = walk(root) if root in cmds else []
    print(json.dumps([r for pid in pids if (r := rusage(pid)) is not None]))
else:
    pids = [int(x) for x in sys.argv[2:]]
    print(json.dumps([r for pid in pids if (r := rusage(pid)) is not None]))
`;

function psTable() {
  try {
    const out = execFileSync('ps', ['-ax', '-o', 'pid=,ppid=,command='], { encoding: 'utf8', maxBuffer: 16 * 1024 * 1024 });
    const children = new Map();
    const cmds = new Map();
    for (const line of out.split('\n')) {
      const m = line.trim().match(/^(\d+)\s+(\d+)\s+(.*)$/);
      if (!m) continue;
      const pid = Number(m[1]), ppid = Number(m[2]), command = m[3];
      if (!children.has(ppid)) children.set(ppid, []);
      children.get(ppid).push(pid);
      cmds.set(pid, command);
    }
    return { children, cmds };
  } catch {
    return { children: new Map(), cmds: new Map() };
  }
}

export function kids(pid) {
  if (process.platform === 'linux') {
    try {
      return fs.readdirSync(`/proc/${pid}/task`).flatMap((t) =>
        fs.readFileSync(`/proc/${pid}/task/${t}/children`, 'utf8').trim().split(' ').filter(Boolean).map(Number));
    } catch {
      return [];
    }
  }
  return psTable().children.get(pid) || [];
}

export function tree(pid) {
  if (process.platform === 'linux') return [pid, ...kids(pid).flatMap(tree)];
  const { children, cmds } = psTable();
  if (!cmds.has(pid)) return [];
  const res = [];
  const walk = (p) => { res.push(p); for (const c of children.get(p) || []) walk(c); };
  walk(pid);
  return res;
}

export function cmd(pid) {
  if (process.platform === 'linux') {
    try { return fs.readFileSync(`/proc/${pid}/cmdline`, 'utf8').replace(/\0/g, ' '); } catch { return ''; }
  }
  return psTable().cmds.get(pid) || '';
}

function linuxMem(pid) {
  try {
    const s = fs.readFileSync(`/proc/${pid}/status`, 'utf8');
    const mb = (k) => {
      const m = s.match(new RegExp(k + ':\\s+(\\d+)'));
      return m ? +(Number(m[1]) / 1024).toFixed(2) : 0;
    };
    const now = mb('VmRSS');
    return { pid, now, peak: mb('VmHWM') || now, rss: now, cmd: cmd(pid) };
  } catch {
    return null;
  }
}

export function processMemory(pids) {
  const list = (Array.isArray(pids) ? pids : [pids]).filter((p) => Number.isInteger(p) && p > 0);
  const metric = process.platform === 'darwin' ? 'phys_footprint' : 'VmRSS';
  if (!list.length) return { metric, processes: [] };
  if (process.platform === 'darwin') {
    const raw = execFileSync('python3', ['-c', MAC_SNAP_PY, 'pids', ...list.map(String)], { encoding: 'utf8' });
    return { metric, processes: JSON.parse(raw) };
  }
  return { metric, processes: list.map(linuxMem).filter(Boolean) };
}

function sumBucket(procs) {
  const sum = (k) => +(procs.reduce((a, b) => a + b[k], 0)).toFixed(1);
  return { now: sum('now'), peak: sum('peak'), rss: sum('rss'), pids: procs.map((p) => p.pid) };
}

export function browserMemory(rootPid) {
  const metric = process.platform === 'darwin' ? 'phys_footprint' : 'VmRSS';
  let processes;
  if (process.platform === 'darwin') {
    const raw = execFileSync('python3', ['-c', MAC_SNAP_PY, 'tree', String(rootPid)], { encoding: 'utf8' });
    processes = JSON.parse(raw);
  } else {
    processes = tree(rootPid).map(linuxMem).filter(Boolean);
  }
  // Chrome spawns an internal --top-chrome-webui renderer (e.g. Aperitif Renderer on macOS) alongside the page's tab.
  // Keep that internal UI renderer in `helpers` so `tab` reflects only the page's own renderer process(es).
  const tabProcs = [];
  const gpuProcs = [];
  const helperProcs = [];
  for (const p of processes) {
    if (/--type=renderer/.test(p.cmd) && !/--top-chrome-webui|--extension-process/.test(p.cmd)) tabProcs.push(p);
    else if (/--type=gpu-process/.test(p.cmd)) gpuProcs.push(p);
    else helperProcs.push(p);
  }
  return {
    metric,
    count: processes.length,
    tab: sumBucket(tabProcs),
    gpu: sumBucket(gpuProcs),
    helpers: sumBucket(helperProcs),
    total: sumBucket(processes),
    processes,
  };
}

function isAlive(pid) {
  try { process.kill(pid, 0); return true; } catch { return false; }
}

export function killTreeSync(rootPids, groupPids = []) {
  const roots = (Array.isArray(rootPids) ? rootPids : [rootPids]).filter((p) => Number.isInteger(p) && p > 0);
  const groups = (Array.isArray(groupPids) ? groupPids : [groupPids]).filter((p) => Number.isInteger(p) && p > 0);
  const all = new Set();
  for (const r of roots) {
    for (const p of tree(r)) all.add(p);
    all.add(r);
  }
  for (const g of groups) { try { process.kill(-g, 'SIGTERM'); } catch {} }
  for (const p of all) { try { process.kill(p, 'SIGTERM'); } catch {} }
  const deadline = Date.now() + 400;
  while (Date.now() < deadline && [...all].some(isAlive)) {
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 25);
  }
  for (const g of groups) { try { process.kill(-g, 'SIGKILL'); } catch {} }
  for (const p of all) { try { process.kill(p, 'SIGKILL'); } catch {} }
}

export async function killTree(rootPids, groupPids = []) {
  const roots = (Array.isArray(rootPids) ? rootPids : [rootPids]).filter((p) => Number.isInteger(p) && p > 0);
  const groups = (Array.isArray(groupPids) ? groupPids : [groupPids]).filter((p) => Number.isInteger(p) && p > 0);
  const all = new Set();
  for (const r of roots) {
    for (const p of tree(r)) all.add(p);
    all.add(r);
  }
  for (const g of groups) { try { process.kill(-g, 'SIGTERM'); } catch {} }
  for (const p of all) { try { process.kill(p, 'SIGTERM'); } catch {} }
  const deadline = Date.now() + 500;
  while (Date.now() < deadline && [...all].some(isAlive)) {
    await new Promise((r) => setTimeout(r, 30));
  }
  for (const g of groups) { try { process.kill(-g, 'SIGKILL'); } catch {} }
  for (const p of all) { try { process.kill(p, 'SIGKILL'); } catch {} }
}

// ---------------- bare CDP browser tab ----------------

export async function open({ width = 1280, height = 800, dpr = 1, mobile = false, flags = [], autoAttach = true } = {}) {
  const browser = await findBrowser();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'napkin-cdp-'));
  const args = [
    ...browser.args,
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-extensions',
    '--disable-default-apps',
    '--disable-sync',
    '--disable-background-networking',
    '--disable-component-extensions-with-background-pages',
    '--disable-features=SpareRendererForSitePerProcess',
    '--disable-background-timer-throttling',
    '--disable-backgrounding-occluded-windows',
    '--disable-renderer-backgrounding',
    '--mute-audio',
    `--window-size=${width},${height}`,
    '--remote-debugging-port=0',
    '--user-data-dir=' + dir,
    ...flags,
    'about:blank',
  ];
  const proc = spawn(browser.executablePath, args, { stdio: 'ignore', detached: true });
  let closed = false;
  let ws = null;
  const cleanupSync = () => {
    if (closed) return;
    closed = true;
    try { ws?.close(); } catch {}
    killTreeSync([proc.pid], [proc.pid]);
    fs.rmSync(dir, { recursive: true, force: true });
  };
  const unregister = registerCleanup(cleanupSync);

  let exited = false;
  proc.on('exit', () => { exited = true; });

  const pause = (ms) => new Promise((r) => setTimeout(r, ms));
  try {
    const pf = path.join(dir, 'DevToolsActivePort');
    for (let i = 0; i < 300 && !fs.existsSync(pf); i++) {
      if (exited) throw new Error(`${path.basename(browser.executablePath)} exited before opening DevTools`);
      await pause(50);
    }
    if (!fs.existsSync(pf)) throw new Error('Timed out waiting for DevToolsActivePort');
    await pause(150);
    const port = fs.readFileSync(pf, 'utf8').split('\n')[0].trim();
    let target;
    for (let i = 0; i < 60 && !target; i++) {
      try {
        const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
        target = list.find((x) => x.type === 'page');
      } catch {}
      if (!target) await pause(100);
    }
    if (!target) throw new Error('Browser opened without a page target');

    ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
    let id = 0;
    const wait = new Map(), on = [], workers = [], logs = [], errors = [];
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id) {
        const w = wait.get(m.id);
        wait.delete(m.id);
        if (!w) return;
        m.error ? w[1](new Error(m.error.message)) : w[0](m.result);
      } else {
        for (const f of on) f(m);
      }
    };
    ws.onclose = () => { for (const w of wait.values()) w[1](new Error('the tab closed')); };
    const send = (method, params = {}, sessionId) => new Promise((ok, no) => {
      const i = ++id;
      wait.set(i, [ok, no]);
      ws.send(JSON.stringify({ id: i, method, params, sessionId }));
    });
    on.push((m) => {
      if (m.method === 'Runtime.consoleAPICalled') {
        logs.push(m.params.type + ': ' + m.params.args.map((a) => a.value ?? a.description ?? '').join(' '));
      } else if (m.method === 'Runtime.exceptionThrown') {
        const text = m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text;
        errors.push(text);
        logs.push('pageerror: ' + text);
      } else if (m.method === 'Target.attachedToTarget' && m.params.targetInfo.type === 'worker') {
        workers.push(m.params.sessionId);
      }
    });
    await send('Page.enable');
    await send('Runtime.enable');
    if (autoAttach) await send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true });
    const size = (w, h) => send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile });
    await size(width, height);
    if (mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });

    const evalIn = async (session, f, arg) => {
      const expression = typeof f === 'function' ? `(${f})(${arg === undefined ? '' : JSON.stringify(arg)})` : f;
      const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, session);
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
      return r.result.value;
    };

    const pg = {
      proc, browser, logs, errors, send, size, dir,
      at: [0, 0], held: false,
      on: (f) => on.push(f),
      memory: () => browserMemory(proc.pid),
      gcWorkers: async () => { for (const w of workers) await send('HeapProfiler.collectGarbage', {}, w); },
      workers: () => workers.map((s) => ({ evaluate: (f, a) => evalIn(s, f, a) })),
      evaluate: (f, a) => evalIn(undefined, f, a),
      waitForTimeout: pause,
      init: (source) => send('Page.addScriptToEvaluateOnNewDocument', { source }),
      goto: (url) => send('Page.navigate', { url }),
      async waitForFunction(f, ms = 180000) {
        const t0 = Date.now();
        while (Date.now() - t0 < ms) {
          try { if (await evalIn(undefined, f)) return; } catch {}
          await pause(100);
        }
        throw new Error('waited too long for ' + f);
      },
      async shot(file) {
        fs.writeFileSync(file, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
      },
      touch: (type, pts) => send('Input.dispatchTouchEvent', {
        type, touchPoints: pts.map((p, i) => ({ x: p[0], y: p[1], id: i })),
      }),
      async move(x, y) {
        pg.at = [x, y];
        await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, buttons: pg.held ? 1 : 0 });
      },
      async click(x, y) {
        await pg.move(x, y); await pause(60);
        await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
        await pause(60);
        await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 });
        await pause(120);
      },
      wheel: (dy) => send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: pg.at[0], y: pg.at[1], deltaX: 0, deltaY: dy }),
      async key(k, modifiers = 0) {
        const named = { Enter: 13, Escape: 27, Tab: 9, Delete: 46, Backspace: 8, ' ': 32 };
        const code = named[k] || k.toUpperCase().charCodeAt(0);
        const c = named[k] ? (k === ' ' ? 'Space' : k)
          : /[a-z]/i.test(k) ? 'Key' + k.toUpperCase()
          : /\d/.test(k) ? 'Digit' + k
          : { ',': 'Comma', '-': 'Minus', '/': 'Slash', '.': 'Period' }[k] || '';
        const e = { key: k, code: c, windowsVirtualKeyCode: code, modifiers };
        await send('Input.dispatchKeyEvent', { type: 'keyDown', ...e, ...(k.length === 1 && !modifiers ? { text: k } : {}) });
        await pause(30);
        await send('Input.dispatchKeyEvent', { type: 'keyUp', ...e });
        await pause(40);
      },
      async close() {
        if (closed) return;
        closed = true;
        unregister();
        try { ws?.close(); } catch {}
        await killTree([proc.pid], [proc.pid]);
        fs.rmSync(dir, { recursive: true, force: true });
      },
    };
    return pg;
  } catch (err) {
    unregister();
    cleanupSync();
    throw err;
  }
}
