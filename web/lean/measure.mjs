#!/usr/bin/env node
// measure.mjs <address> [name] [--levels] [--gl] [--play=25] [--dpr=3] [--shot=<png>]: what the tutorial costs in memory on a
// made-up phone (390 x 844 points, 3 pixels to a point, touch). Uses tab.mjs for bare-CDP Chrome/Chromium and cross-platform
// memory: physical footprint and lifetime max on macOS (proc_pid_rusage), VmRSS and VmHWM on Linux (/proc). Also exports
// serveWebDir() and measurePageStart() so tools/MEASURE_THE_START.mjs shares this same measuring code.
// Compare two builds only by this same script on the same machine: Playwright, for one, adds 30-50 MB of its own.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { performance } from 'node:perf_hooks';
import { fileURLToPath } from 'node:url';
import { browserMemory, open, registerCleanup } from './tab.mjs';

const MIME = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.mjs': 'text/javascript',
  '.wasm': 'application/wasm',
  '.json': 'application/json',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.txt': 'text/plain',
  '.pck': 'application/octet-stream',
  '.data': 'application/octet-stream',
};

export async function serveWebDir(dir, { transform } = {}) {
  const root = path.resolve(dir);
  const server = http.createServer((q, r) => {
    const clean = path.normalize(decodeURIComponent(q.url.split('?')[0]));
    const rel = clean.endsWith('/') ? clean + 'index.html' : clean;
    const file = path.join(root, rel);
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
      r.statusCode = 404;
      r.end();
      return;
    }
    r.setHeader('content-type', MIME[path.extname(file)] ?? 'application/octet-stream');
    const replaced = transform?.(rel, file);
    if (replaced !== undefined) {
      r.end(replaced);
      return;
    }
    fs.createReadStream(file).pipe(r);
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  const unregister = registerCleanup(() => { try { server.close(); } catch {} });
  return {
    server,
    url: `http://127.0.0.1:${server.address().port}/`,
    close() {
      unregister();
      try { server.close(); } catch {}
    },
  };
}

function mergePeaks(a, b) {
  const out = {};
  for (const k of ['tab', 'gpu', 'helpers', 'total']) {
    out[k] = {
      peak: +Math.max(a[k].peak, b[k].peak).toFixed(1),
      settled: b[k].now,
      rss: b[k].rss,
    };
  }
  return out;
}

/**
 * Measure one cold load of `/napkin/` (`kind: 'napkin'`) or `/napkin/tutorial/` (`kind: 'tutorial'`),
 * including its empty-tab floor first, without spawning memory subprocesses during the timed start.
 */
export async function measurePageStart(url, {
  kind = 'napkin',
  width = 1280,
  height = 800,
  dpr = 1,
  mobile = false,
  settleMs = 3000,
  timeoutMs = 150000,
} = {}) {
  const tab = await open({ width, height, dpr, mobile, autoAttach: false });
  try {
    await tab.waitForTimeout(700);
    const empty = tab.memory();

    let helloAt = null;
    tab.on((m) => {
      if (m.method !== 'Runtime.consoleAPICalled' || helloAt !== null) return;
      const txt = m.params.args.map((a) => a.value ?? a.description ?? '').join(' ');
      if (/NAPKIN hello received/.test(txt)) helloAt = performance.now();
    });

    const t0 = performance.now();
    await tab.goto(url);

    const ask = (js) => tab.evaluate(js).catch(() => undefined);
    const waitUntil = async (fn, why) => {
      while (performance.now() - t0 < timeoutMs) {
        if (await fn()) return performance.now();
        await tab.waitForTimeout(50);
      }
      const err = tab.errors.length ? ` (${tab.errors[0].slice(0, 200)})` : '';
      throw new Error(`${why} after ${Math.round(timeoutMs / 1000)} s${err}`);
    };

    const usableAt = await waitUntil(
      () => ask(kind === 'tutorial'
        ? "Boolean(document.getElementById('loading')?.hidden && typeof window.pipsState === 'function')"
        : "Boolean(document.getElementById('loading')?.hidden)"),
      `${kind} window never became usable`
    );

    const fcAt = await waitUntil(async () => {
      if (helloAt !== null) return true;
      // Fallback only if a custom page doesn't log hello: check napkinWorker.ready.
      return Boolean(await ask('Boolean(window.napkinWorker?.ready)'));
    }, `${kind} FreeCAD never answered`);
    const freecadAt = helloAt ?? fcAt;

    let level1At = null;
    if (kind === 'tutorial') {
      level1At = await waitUntil(
        () => ask("typeof window.pipsState === 'function' && (window.pipsState(), JSON.parse(window.pipsOut).level === 1 && JSON.parse(window.pipsOut).ops >= 5)"),
        'tutorial level 1 never stood'
      );
    }

    const atReady = tab.memory();
    await tab.waitForTimeout(settleMs);
    const atSettled = tab.memory();

    const bad = tab.logs.filter((l) => /^error|^pageerror|SCRIPT ERROR/.test(l) && !/sample/.test(l));
    return {
      browser: tab.browser,
      metric: atSettled.metric,
      empty: {
        tab: { peak: empty.tab.peak, settled: empty.tab.now },
        gpu: { peak: empty.gpu.peak, settled: empty.gpu.now },
        helpers: { peak: empty.helpers.peak, settled: empty.helpers.now },
        total: { peak: empty.total.peak, settled: empty.total.now },
        count: empty.count,
      },
      usableS: +((usableAt - t0) / 1000).toFixed(3),
      freecadS: +((freecadAt - t0) / 1000).toFixed(3),
      level1S: level1At ? +((level1At - t0) / 1000).toFixed(3) : null,
      mem: mergePeaks(atReady, atSettled),
      count: atSettled.count,
      errors: bad,
    };
  } finally {
    await tab.close();
  }
}

async function runCli() {
  const [url, name = 'page'] = process.argv.slice(2).filter((a) => !a.startsWith('--'));
  if (!url) {
    console.error('Usage: node web/lean/measure.mjs <address> [name] [--levels] [--gl] [--play=25] [--dpr=3] [--shot=<png>]');
    process.exit(2);
  }
  const has = (n) => process.argv.includes('--' + n);
  const opt = (n, d) => (process.argv.find((a) => a.startsWith(`--${n}=`)) || `=${d}`).split('=')[1];
  const tab = await open({ width: 390, height: 844, dpr: +opt('dpr', 3), mobile: true });
  try {
    if (has('gl')) await tab.init(fs.readFileSync(new URL('./gl_memory.js', import.meta.url), 'utf8'));
    await tab.waitForTimeout(700);
    const memory = () => browserMemory(tab.proc.pid);
    const say = (when) => {
      const m = memory();
      const gpu = m.gpu.pids.length ? ` | GPU ${Math.round(m.gpu.now)} MB (most ${Math.round(m.gpu.peak)})` : '';
      console.log(`${name}: ${when.padEnd(18)} tab ${Math.round(m.tab.now)} MB, most so far ${Math.round(m.tab.peak)} MB${gpu} [${m.metric}]`);
    };
    const game = (call) => tab.evaluate(`(() => { window.${call}; return JSON.parse(window.pipsOut); })()`);
    say('empty tab');
    const t0 = Date.now();
    await tab.goto(url);
    await tab.waitForFunction(() => typeof window.pipsState === 'function' && document.getElementById('loading').hidden);
    const drawn = Date.now() - t0;
    say('game drawn');
    const ready = async (level) => {
      for (let i = 0; i < 480; i++) {
        const s = await game('pipsState()');
        if (s.level === level && s.ops >= 5) return;
        await tab.waitForTimeout(250);
      }
      throw new Error(`level ${level} never stood`);
    };
    await ready(1);
    say('level 1 stands');
    console.log(`${name}: drawn after ${(drawn / 1000).toFixed(1)} s, level 1 stands after ${((Date.now() - t0) / 1000).toFixed(1)} s`);
    await tab.waitForTimeout(2500);
    const p = await game('pipsScreen(1400, 700, 0)'), q = await game('pipsScreen(1400, 700, 50)');
    await tab.touch('touchStart', [[p[0], p[1]]]);
    await tab.waitForTimeout(300);
    for (let i = 1; i <= 10; i++) {
      await tab.touch('touchMove', [[p[0], p[1] + (q[1] - p[1]) * i / 10]]);
      await tab.waitForTimeout(60);
    }
    await tab.touch('touchEnd', []);
    await tab.waitForTimeout(2500);
    console.log(`${name}: board ${(await game('pipsState()')).ops >= 6 ? 'pulled' : 'NOT PULLED'}`);
    await tab.evaluate('window.pipsGo()');
    await tab.waitForTimeout(+opt('play', 25) * 1000);
    const rate = await tab.evaluate(() => new Promise((done) => {
      let n = 0;
      const t = performance.now();
      const step = () => {
        n++;
        const d = performance.now() - t;
        if (d > 4000) done((n * 1000 / d).toFixed(1));
        else requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }));
    say('level 1 played');
    console.log(`${name}: ${rate} pictures a second`);
    if (opt('shot', '')) await tab.shot(opt('shot', ''));
    if (has('levels')) {
      for (const n of [2, 3, 4, 5, 6, 7, 8, 1]) {
        await tab.evaluate(`window.pipsLevel(${n})`);
        await tab.waitForTimeout(6000);
        say(`level ${n}`);
      }
    }
    if (has('gl')) console.log(`${name}: graphics chip: ${(await tab.evaluate('glReport()')).split('\n')[0]}`);
    const bad = tab.logs.filter((l) => /^error|^pageerror|SCRIPT ERROR/.test(l) && !/sample/.test(l));
    console.log(`${name}: ${bad.length} errors in the page${bad.length ? '\n' + bad.slice(0, 5).join('\n') : ''}`);
    const end = memory();
    console.log(`${name}: MOST tab ${Math.round(end.tab.peak)} MB, all ${Math.round(end.total.peak)} MB`);
  } finally {
    await tab.close();
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await runCli();
  process.exit(0);
}
