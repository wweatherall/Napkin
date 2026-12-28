#!/usr/bin/env node
// Measure start time and memory for /napkin/, /napkin/tutorial/ and the desktop app on this Mac (or Linux).
// Reuses web/lean/tab.mjs (shared browser finder + bare CDP + cross-platform memory) and web/lean/measure.mjs.
//
//   node tools/MEASURE_THE_START.mjs [options]
//   node tools/MEASURE_THE_START.mjs --phone --save=phone-before.json
//   node tools/MEASURE_THE_START.mjs --compare before.json after.json
//   node tools/MEASURE_THE_START.mjs --against before.json --save=after.json
import { execFileSync, spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { performance } from 'node:perf_hooks';
import { fileURLToPath } from 'node:url';
import { browserVersion, findBrowser, killTree, killTreeSync, processMemory, registerCleanup } from '../web/lean/tab.mjs';
import { measurePageStart, serveWebDir } from '../web/lean/measure.mjs';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

const USAGE = `Measure start time and memory for /napkin/, /napkin/tutorial/ and the desktop app.

  node tools/MEASURE_THE_START.mjs [options]
  node tools/MEASURE_THE_START.mjs --compare <before.json> <after.json>

Options:
  --runs=N            Runs per target (default: 3)
  --phone             Emulate a phone (390x844 @ 3x, touch) for web pages (skips desktop app unless in --only)
  --dpr=N             Browser device pixel ratio (default: 1 desktop, 3 with --phone)
  --size=WxH          Browser viewport size (default: 1280x800 desktop, 390x844 with --phone)
  --web=<dir|url>     Web build folder or base URL (default: dist/web)
  --app=<path>        Desktop app bundle or binary (default: dist/Napkin.app)
  --only=<list>       Comma-separated subset: napkin,tutorial,app
  --settle=S          Seconds to wait after ready before settled memory (default: 3)
  --save=<file>       Save full measurement JSON to <file> (alias: -o <file>)
  --against=<file>    Measure now and print a before/after table against <file>
  --compare <a b>     Compare two saved JSON files side by side (no new run)
  -h, --help          Show this help
`;

function parseArgs(argv) {
  const opts = {
    runs: 3,
    phone: false,
    dpr: null,
    size: null,
    web: path.join(REPO, 'dist', 'web'),
    app: path.join(REPO, 'dist', 'Napkin.app'),
    only: null,
    settleS: 3,
    save: null,
    against: null,
    compare: null,
    help: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '-h' || a === '--help') opts.help = true;
    else if (a === '--phone') opts.phone = true;
    else if (a.startsWith('--runs=')) opts.runs = Math.max(1, Number(a.split('=')[1]));
    else if (a === '--runs') opts.runs = Math.max(1, Number(argv[++i]));
    else if (a.startsWith('--dpr=')) opts.dpr = Number(a.split('=')[1]);
    else if (a.startsWith('--size=')) opts.size = a.split('=')[1];
    else if (a.startsWith('--web=')) opts.web = a.slice(6);
    else if (a.startsWith('--app=')) opts.app = a.slice(6);
    else if (a.startsWith('--only=')) opts.only = a.slice(7).split(',').map((s) => s.trim()).filter(Boolean);
    else if (a.startsWith('--settle=')) opts.settleS = Math.max(0, Number(a.split('=')[1]));
    else if (a.startsWith('--save=')) opts.save = a.slice(7);
    else if (a === '--save' || a === '-o') opts.save = argv[++i];
    else if (a.startsWith('--against=')) opts.against = a.slice(10);
    else if (a === '--against') opts.against = argv[++i];
    else if (a === '--compare') {
      opts.compare = [argv[++i], argv[++i]];
    } else {
      throw new Error(`Unknown argument: ${a}`);
    }
  }
  const [width, height] = opts.size
    ? opts.size.split('x').map(Number)
    : (opts.phone ? [390, 844] : [1280, 800]);
  opts.width = width;
  opts.height = height;
  opts.dpr = opts.dpr ?? (opts.phone ? 3 : 1);
  if (!opts.only) opts.only = opts.phone ? ['napkin', 'tutorial'] : ['napkin', 'tutorial', 'app'];
  return opts;
}

// ---------------- machine and busyness ----------------

function safeExec(bin, args) {
  try { return execFileSync(bin, args, { encoding: 'utf8', timeout: 4000 }).trim(); } catch { return ''; }
}

function cpuTotals() {
  let idle = 0, total = 0;
  for (const c of os.cpus()) {
    for (const v of Object.values(c.times)) total += v;
    idle += c.times.idle;
  }
  return { idle, total };
}

async function sampleCpuBusyPct(ms = 300) {
  const a = cpuTotals();
  await new Promise((r) => setTimeout(r, ms));
  const b = cpuTotals();
  const dt = b.total - a.total;
  const di = b.idle - a.idle;
  return dt > 0 ? Math.round(((dt - di) / dt) * 100) : 0;
}

function machineInfo(browserPath) {
  const cores = os.cpus().length;
  const ramGB = Math.round(os.totalmem() / (1024 ** 3));
  let hardware = os.cpus()[0]?.model || os.arch();
  let osDesc = `${os.platform()} ${os.release()}`;
  if (process.platform === 'darwin') {
    const model = safeExec('sysctl', ['-n', 'hw.model']);
    const chip = safeExec('sysctl', ['-n', 'machdep.cpu.brand_string']) || hardware;
    const prod = safeExec('sw_vers', ['-productName']);
    const ver = safeExec('sw_vers', ['-productVersion']);
    hardware = model ? `${chip} (${model})` : chip;
    if (prod && ver) osDesc = `${prod} ${ver}`;
  }
  const commit = safeExec('git', ['-C', REPO, 'rev-parse', '--short', 'HEAD']) || 'unknown';
  const dirty = safeExec('git', ['-C', REPO, 'status', '--porcelain']) ? '-dirty' : '';
  return {
    hardware,
    cores,
    ramGB,
    os: osDesc,
    browser: browserPath ? browserVersion(browserPath) : null,
    commit: commit + dirty,
  };
}

function classifyBusyness(load1m, cores, cpuBusyPct) {
  const ratio = load1m / Math.max(1, cores);
  if (ratio >= 0.75 || cpuBusyPct >= 50) return 'BUSY';
  if (ratio >= 0.35 || cpuBusyPct >= 20) return 'moderate';
  return 'quiet';
}

// ---------------- desktop app measurement ----------------

function resolveAppBinary(appPath) {
  const full = path.resolve(appPath);
  if (full.endsWith('.app')) {
    const macos = path.join(full, 'Contents', 'MacOS');
    const nap = path.join(macos, 'Napkin');
    if (fs.existsSync(nap)) return nap;
    if (fs.existsSync(macos)) {
      const first = fs.readdirSync(macos)[0];
      if (first) return path.join(macos, first);
    }
  }
  return full;
}

function freePort() {
  return new Promise((ok, no) => {
    const srv = net.createServer();
    srv.unref();
    srv.on('error', no);
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address();
      srv.close(() => ok(port));
    });
  });
}

async function measureDesktopAppStart(appBinary, { settleMs = 3000, timeoutMs = 45000 } = {}) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'napkin-measure-app-'));
  const outDir = path.join(tmp, 'out');
  const modelPath = path.join(tmp, 'Untitled.FCStd');
  const workerLog = path.join(tmp, 'worker.log');
  fs.mkdirSync(outDir, { recursive: true });

  // Seed FreeCAD user.cfg from the real profile (read-only copy into our isolated HOME) so startup matches a real launch.
  if (process.platform === 'darwin') {
    const srcCfg = path.join(os.homedir(), 'Library', 'Preferences', 'FreeCAD', 'v1-1', 'user.cfg');
    if (fs.existsSync(srcCfg)) {
      const dstDir = path.join(tmp, 'Library', 'Preferences', 'FreeCAD', 'v1-1');
      fs.mkdirSync(dstDir, { recursive: true });
      fs.copyFileSync(srcCfg, path.join(dstDir, 'user.cfg'));
    }
  }

  const port = await freePort();
  const env = {
    ...process.env,
    HOME: tmp,
    XDG_DATA_HOME: path.join(tmp, 'xdg-data'),
    XDG_CONFIG_HOME: path.join(tmp, 'xdg-config'),
  };
  const args = [
    '--',
    `--shared-port=${port}`,
    `--model=${modelPath}`,
    `--out=${outDir}`,
    `--worker-log=${workerLog}`,
    ...(process.platform === 'darwin' ? ['-ApplePersistenceIgnoreState', 'YES'] : []),
  ];

  let workerPid = null;
  let closed = false;
  const t0 = performance.now();
  const proc = spawn(appBinary, args, { stdio: ['ignore', 'pipe', 'pipe'], detached: true, env });
  const cleanupSync = () => {
    if (closed) return;
    closed = true;
    killTreeSync([proc.pid, workerPid], [proc.pid]);
    fs.rmSync(tmp, { recursive: true, force: true });
  };
  const unregister = registerCleanup(cleanupSync);

  try {
    let readyAt = null;
    let workerSpawnAt = null;
    let helloAt = null;
    let exited = false;
    let exitCode = null;
    let buf = '';

    const onLine = (line) => {
      const now = performance.now();
      const wm = line.match(/NAPKIN worker pid (\d+)/);
      if (wm) {
        workerPid = Number(wm[1]);
        if (workerSpawnAt === null) workerSpawnAt = now;
      }
      if (/NAPKIN window ready/.test(line) && readyAt === null) readyAt = now;
      if (/NAPKIN hello received/.test(line) && helloAt === null) helloAt = now;
    };
    const onChunk = (chunk) => {
      buf += chunk.toString('utf8');
      let nl;
      while ((nl = buf.indexOf('\n')) >= 0) {
        onLine(buf.slice(0, nl));
        buf = buf.slice(nl + 1);
      }
    };
    proc.stdout.on('data', onChunk);
    proc.stderr.on('data', onChunk);
    proc.on('exit', (code) => { exited = true; exitCode = code; });

    while (performance.now() - t0 < timeoutMs) {
      if (helloAt !== null && (readyAt !== null || (workerSpawnAt !== null && performance.now() - helloAt > 300))) break;
      if (exited) throw new Error(`Desktop app exited early (code ${exitCode})`);
      await new Promise((r) => setTimeout(r, 30));
    }
    if (helloAt === null) throw new Error(`Desktop app FreeCAD never answered after ${Math.round(timeoutMs / 1000)} s`);
    const usableFallback = readyAt === null;
    const usableAt = readyAt ?? workerSpawnAt ?? helloAt;

    const readPair = () => {
      const snap = processMemory([proc.pid, workerPid]);
      const byPid = new Map(snap.processes.map((p) => [p.pid, p]));
      const win = byPid.get(proc.pid) || { now: 0, peak: 0, rss: 0 };
      const fc = (workerPid && byPid.get(workerPid)) || { now: 0, peak: 0, rss: 0 };
      return { metric: snap.metric, window: win, freecad: fc };
    };

    const atReady = readPair();
    await new Promise((r) => setTimeout(r, settleMs));
    const atSettled = readPair();

    const win = { peak: +Math.max(atReady.window.peak, atSettled.window.peak).toFixed(1), settled: atSettled.window.now };
    const fc = { peak: +Math.max(atReady.freecad.peak, atSettled.freecad.peak).toFixed(1), settled: atSettled.freecad.now };
    const both = { peak: +(win.peak + fc.peak).toFixed(1), settled: +(win.settled + fc.settled).toFixed(1) };

    return {
      metric: atSettled.metric,
      usableS: +((usableAt - t0) / 1000).toFixed(3),
      freecadS: +((helloAt - t0) / 1000).toFixed(3),
      usableFallback,
      mem: { window: win, freecad: fc, both },
    };
  } finally {
    if (!closed) {
      closed = true;
      unregister();
      await killTree([proc.pid, workerPid], [proc.pid]);
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  }
}

// ---------------- statistics and formatting ----------------

function stats(samples) {
  const clean = samples.filter((v) => typeof v === 'number' && !Number.isNaN(v));
  if (!clean.length) return null;
  const s = [...clean].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  const median = s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  return {
    median: +median.toFixed(3),
    min: +s[0].toFixed(3),
    max: +s[s.length - 1].toFixed(3),
    spread: +(s[s.length - 1] - s[0]).toFixed(3),
    samples: clean,
  };
}

function summarize(raw) {
  const out = {};
  const add = (key, spec) => {
    const entry = {};
    for (const [m, arr] of Object.entries(spec)) {
      const st = stats(arr);
      if (st) entry[m] = st;
    }
    if (Object.keys(entry).length) out[key] = entry;
  };

  if (raw.empty.length) {
    add('empty tab (tab)', { peak: raw.empty.map((r) => r.tab.peak), settled: raw.empty.map((r) => r.tab.settled) });
    if (raw.empty.some((r) => r.gpu.peak > 0)) {
      add('empty tab (GPU)', { peak: raw.empty.map((r) => r.gpu.peak), settled: raw.empty.map((r) => r.gpu.settled) });
    }
    add('empty tab (all)', { peak: raw.empty.map((r) => r.total.peak), settled: raw.empty.map((r) => r.total.settled) });
  }
  for (const [id, label] of [['napkin', '/napkin/'], ['tutorial', '/napkin/tutorial/']]) {
    const list = raw[id];
    if (!list.length) continue;
    add(`${label} (tab)`, {
      usable: list.map((r) => r.usableS),
      freecad: list.map((r) => r.freecadS),
      ...(id === 'tutorial' ? { level1: list.map((r) => r.level1S) } : {}),
      peak: list.map((r) => r.mem.tab.peak),
      settled: list.map((r) => r.mem.tab.settled),
    });
    if (list.some((r) => r.mem.gpu.peak > 0)) {
      add(`${label} (GPU)`, {
        peak: list.map((r) => r.mem.gpu.peak),
        settled: list.map((r) => r.mem.gpu.settled),
      });
    }
    add(`${label} (all)`, {
      peak: list.map((r) => r.mem.total.peak),
      settled: list.map((r) => r.mem.total.settled),
    });
  }
  if (raw.app.length) {
    add('desktop app (window)', {
      usable: raw.app.map((r) => r.usableS),
      peak: raw.app.map((r) => r.mem.window.peak),
      settled: raw.app.map((r) => r.mem.window.settled),
    });
    add('desktop app (FreeCAD)', {
      freecad: raw.app.map((r) => r.freecadS),
      peak: raw.app.map((r) => r.mem.freecad.peak),
      settled: raw.app.map((r) => r.mem.freecad.settled),
    });
    add('desktop app (both)', {
      usable: raw.app.map((r) => r.usableS),
      freecad: raw.app.map((r) => r.freecadS),
      peak: raw.app.map((r) => r.mem.both.peak),
      settled: raw.app.map((r) => r.mem.both.settled),
    });
  }
  return out;
}

function fmtStat(st, kind) {
  if (!st) return '-';
  const f = kind === 's' ? (v) => v.toFixed(2) : (v) => String(Math.round(v));
  if (st.samples.length <= 1) return f(st.median);
  return `${f(st.median)} (${f(st.min)}-${f(st.max)})`;
}

function renderTable(headers, rows, alignRight = []) {
  const widths = headers.map((h, i) => Math.max(h.length, ...rows.map((r) => r[i].length)));
  const fmt = (row) => row.map((c, i) => (alignRight[i] ? c.padStart(widths[i]) : c.padEnd(widths[i]))).join('  ');
  const sep = widths.map((w) => '-'.repeat(w)).join('  ');
  return [fmt(headers), sep, ...rows.map(fmt)].join('\n');
}

function printReport(report) {
  const { machine, busyness, mode, runs, metric, date, summary } = report;
  const modeStr = mode.phone
    ? `pretend phone (${mode.width}x${mode.height} @ ${mode.dpr}x, touch)`
    : `desktop browser (${mode.width}x${mode.height} @ ${mode.dpr}x)`;
  console.log(`Date:     ${date} (commit ${machine.commit})`);
  console.log(`Computer: ${machine.hardware}, ${machine.ramGB} GB, ${machine.cores} cores, ${machine.os}`);
  if (machine.browser) console.log(`Browser:  ${machine.browser}, ${modeStr}`);
  const loadLine = `${busyness.verdict} (1m load ${busyness.loadBefore[0].toFixed(2)} -> ${busyness.loadAfter[0].toFixed(2)} / ${machine.cores} cores, CPU ${busyness.cpuBusyPctBefore}% before / ${busyness.cpuBusyPctAfter}% after)`;
  console.log(`Busyness: ${loadLine}`);
  if (busyness.verdict === 'BUSY') {
    console.log('WARNING:  Computer was BUSY during measurement — numbers may not be comparable.');
  }
  console.log(`Memory:   ${metric === 'phys_footprint' ? 'macOS physical footprint & lifetime max' : 'Linux VmRSS & VmHWM'} (median and min-max across ${runs} run${runs === 1 ? '' : 's'})`);
  console.log('');

  const headers = ['Target', 'Usable (s)', 'FreeCAD (s)', 'Peak (MB)', 'Settled (MB)'];
  const rows = Object.entries(summary).map(([target, m]) => [
    target,
    fmtStat(m.usable, 's'),
    fmtStat(m.freecad, 's'),
    fmtStat(m.peak, 'mb'),
    fmtStat(m.settled, 'mb'),
  ]);
  console.log(renderTable(headers, rows, [false, true, true, true, true]));

  const tut = summary['/napkin/tutorial/ (tab)'];
  if (tut?.level1) {
    console.log(`\nTutorial level 1 stands: ${fmtStat(tut.level1, 's')} s`);
  }
  if (report.notes?.length) {
    for (const n of report.notes) console.log(`Note: ${n}`);
  }
}

function printComparison(before, after, beforeLabel, afterLabel) {
  const tag = (r, lbl) => `${lbl} (${r.date.slice(0, 16)}, ${r.machine.commit}, ${r.busyness.verdict}, load ${r.busyness.loadBefore[0].toFixed(2)}/${r.machine.cores}, ${r.runs}r)`;
  console.log(`Before: ${tag(before, beforeLabel)}`);
  console.log(`After:  ${tag(after, afterLabel)}`);

  const warnings = [];
  if (before.busyness.verdict === 'BUSY' || after.busyness.verdict === 'BUSY') {
    warnings.push('One or both runs were on a BUSY computer — numbers may not be comparable.');
  }
  if (before.machine.hardware !== after.machine.hardware || before.machine.os !== after.machine.os) {
    warnings.push(`Different computers: "${before.machine.hardware}" vs "${after.machine.hardware}".`);
  }
  if (before.mode.phone !== after.mode.phone || before.mode.width !== after.mode.width || before.mode.dpr !== after.mode.dpr) {
    warnings.push(`Different browser modes: ${before.mode.width}x${before.mode.height}@${before.mode.dpr}x vs ${after.mode.width}x${after.mode.height}@${after.mode.dpr}x.`);
  }
  for (const w of warnings) console.log(`WARNING: ${w}`);
  console.log('');

  const METRICS = [
    ['usable', 'usable (s)', 's'],
    ['freecad', 'FreeCAD (s)', 's'],
    ['level1', 'level 1 (s)', 's'],
    ['peak', 'peak (MB)', 'mb'],
    ['settled', 'settled (MB)', 'mb'],
  ];
  const targets = [...new Set([...Object.keys(before.summary), ...Object.keys(after.summary)])];
  const rows = [];
  let total = 0, overlapCount = 0;

  for (const target of targets) {
    const bm = before.summary[target] || {};
    const am = after.summary[target] || {};
    let first = true;
    for (const [key, label, kind] of METRICS) {
      const b = bm[key], a = am[key];
      if (!b && !a) continue;
      let change = '-';
      if (b && a) {
        total++;
        const round = kind === 's' ? (v) => Math.round(v * 100) / 100 : (v) => Math.round(v);
        const diff = round(a.median - b.median);
        const pct = b.median !== 0 ? Math.round(((a.median - b.median) / b.median) * 100) : 0;
        const sign = diff > 0 ? '+' : '';
        const pctSign = pct > 0 ? '+' : '';
        const diffStr = kind === 's' ? `${sign}${diff.toFixed(2)} s` : `${sign}${diff} MB`;
        const overlaps = round(a.min) <= round(b.max) && round(b.min) <= round(a.max);
        if (overlaps) overlapCount++;
        const mark = overlaps ? '' : ' *';
        change = `${diffStr} (${pctSign}${pct}%)${mark}`;
      }
      rows.push([first ? target : '', label, fmtStat(b, kind), fmtStat(a, kind), change]);
      first = false;
    }
  }
  console.log(renderTable(['Target', 'Metric', 'Before', 'After', 'Change'], rows, [false, false, true, true, true]));
  console.log(`\nSpread check: ${overlapCount}/${total} metrics overlap within their min-max spread (* = moved outside spread).`);
}

// ---------------- main ----------------

async function runMeasurement(opts) {
  const wantWeb = opts.only.includes('napkin') || opts.only.includes('tutorial');
  const wantApp = opts.only.includes('app');
  const notes = [];

  let browserInfo = null;
  let webServer = null;
  let webUrl = opts.web;
  if (wantWeb) {
    browserInfo = await findBrowser();
    if (!/^https?:/.test(opts.web)) {
      if (!fs.existsSync(path.join(opts.web, 'index.html'))) {
        throw new Error(`Web build not found at ${opts.web} — run tools/BUILD_THE_WEB_PAGE.sh web/freecad`);
      }
      if (opts.only.includes('tutorial') && !fs.existsSync(path.join(opts.web, 'tutorial', 'index.html'))) {
        throw new Error(`Tutorial not found at ${path.join(opts.web, 'tutorial')} — rebuild with FreeCAD: tools/BUILD_THE_WEB_PAGE.sh web/freecad`);
      }
      webServer = await serveWebDir(opts.web);
      webUrl = webServer.url;
    } else if (!webUrl.endsWith('/')) {
      webUrl += '/';
    }
  }

  let appBinary = null;
  if (wantApp) {
    appBinary = resolveAppBinary(opts.app);
    if (!fs.existsSync(appBinary)) {
      throw new Error(`Desktop app not found at ${opts.app} — run tools/BUILD_THE_APP.sh`);
    }
  }
  if (opts.phone && !wantApp) notes.push('Desktop app skipped under --phone (pass --only=napkin,tutorial,app to include it).');

  try {
    const machine = machineInfo(browserInfo?.executablePath);
    const cpuBusyPctBefore = await sampleCpuBusyPct(300);
    const loadBefore = os.loadavg().map((v) => +v.toFixed(2));
    let maxLoad1m = loadBefore[0];

    const raw = { empty: [], napkin: [], tutorial: [], app: [] };
    let metric = process.platform === 'darwin' ? 'phys_footprint' : 'VmRSS';
    const settleMs = Math.round(opts.settleS * 1000);
    const pageOpts = { width: opts.width, height: opts.height, dpr: opts.dpr, mobile: opts.phone, settleMs };

    for (let i = 1; i <= opts.runs; i++) {
      if (opts.only.includes('napkin')) {
        process.stderr.write(`[run ${i}/${opts.runs}] /napkin/ ... `);
        const r = await measurePageStart(webUrl, { ...pageOpts, kind: 'napkin' });
        metric = r.metric;
        raw.empty.push(r.empty);
        raw.napkin.push(r);
        process.stderr.write(`usable ${r.usableS.toFixed(2)}s, FreeCAD ${r.freecadS.toFixed(2)}s, tab ${Math.round(r.mem.tab.peak)}/${Math.round(r.mem.tab.settled)} MB, GPU ${Math.round(r.mem.gpu.peak)}/${Math.round(r.mem.gpu.settled)} MB\n`);
      }
      if (opts.only.includes('tutorial')) {
        process.stderr.write(`[run ${i}/${opts.runs}] /napkin/tutorial/ ... `);
        const r = await measurePageStart(webUrl + 'tutorial/', { ...pageOpts, kind: 'tutorial' });
        metric = r.metric;
        raw.empty.push(r.empty);
        raw.tutorial.push(r);
        process.stderr.write(`usable ${r.usableS.toFixed(2)}s, FreeCAD ${r.freecadS.toFixed(2)}s, level1 ${r.level1S.toFixed(2)}s, tab ${Math.round(r.mem.tab.peak)}/${Math.round(r.mem.tab.settled)} MB, GPU ${Math.round(r.mem.gpu.peak)}/${Math.round(r.mem.gpu.settled)} MB\n`);
      }
      if (wantApp) {
        process.stderr.write(`[run ${i}/${opts.runs}] desktop app ... `);
        const r = await measureDesktopAppStart(appBinary, { settleMs });
        metric = r.metric;
        raw.app.push(r);
        if (r.usableFallback && !notes.some((n) => n.includes('window ready'))) {
          notes.push('Desktop app build predates "NAPKIN window ready"; usable time fell back to worker launch.');
        }
        process.stderr.write(`usable ${r.usableS.toFixed(2)}s, FreeCAD ${r.freecadS.toFixed(2)}s, window ${Math.round(r.mem.window.peak)}/${Math.round(r.mem.window.settled)} MB, FreeCAD ${Math.round(r.mem.freecad.peak)}/${Math.round(r.mem.freecad.settled)} MB\n`);
      }
      maxLoad1m = Math.max(maxLoad1m, os.loadavg()[0]);
    }

    const loadAfter = os.loadavg().map((v) => +v.toFixed(2));
    const cpuBusyPctAfter = await sampleCpuBusyPct(300);
    // Judge busyness from before-run load and idle CPU sampled before and after our own processes have exited
    // (1m load naturally climbs during the run from Chrome/Godot/FreeCAD themselves).
    const verdict = classifyBusyness(loadBefore[0], machine.cores, Math.max(cpuBusyPctBefore, cpuBusyPctAfter));

    return {
      date: new Date().toISOString().replace('T', ' ').slice(0, 19) + 'Z',
      machine,
      busyness: {
        verdict,
        loadBefore,
        loadAfter,
        maxLoad1m: +maxLoad1m.toFixed(2),
        cpuBusyPctBefore,
        cpuBusyPctAfter,
      },
      mode: { phone: opts.phone, width: opts.width, height: opts.height, dpr: opts.dpr },
      runs: opts.runs,
      settleS: opts.settleS,
      metric,
      notes,
      summary: summarize(raw),
      raw,
    };
  } finally {
    webServer?.close();
  }
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) {
    console.log(USAGE);
    return;
  }
  if (opts.compare) {
    const [aPath, bPath] = opts.compare;
    if (!aPath || !bPath) throw new Error('--compare needs two JSON files: --compare before.json after.json');
    const before = JSON.parse(fs.readFileSync(aPath, 'utf8'));
    const after = JSON.parse(fs.readFileSync(bPath, 'utf8'));
    printComparison(before, after, path.basename(aPath), path.basename(bPath));
    return;
  }
  const report = await runMeasurement(opts);
  if (opts.save) {
    fs.mkdirSync(path.dirname(path.resolve(opts.save)), { recursive: true });
    fs.writeFileSync(opts.save, JSON.stringify(report, null, 2) + '\n');
    process.stderr.write(`Saved ${opts.save}\n`);
  }
  if (opts.against) {
    const before = JSON.parse(fs.readFileSync(opts.against, 'utf8'));
    printComparison(before, report, path.basename(opts.against), opts.save ? path.basename(opts.save) : 'current');
  } else {
    printReport(report);
  }
}

await main().catch((err) => {
  console.error('ERROR:', err.message);
  process.exit(1);
});
