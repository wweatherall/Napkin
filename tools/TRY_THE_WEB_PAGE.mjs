// Opens the page in a hidden Chrome with an empty profile, draws a rectangle, pulls it into a box, and waits for FreeCAD's
// mesh of it. Then, when it has a tutorial/ folder, opens that, waits for the first level to stand (meshes and all), and
// checks that its sound worklet receives sliced chunks instead of whole-buffer views. When testing a local compiled folder,
// also counts .py files compiled in FreeCAD's Python on both pages and fails if any .py was compiled or ready_made() was
// skipped. Also checks a pretend phone (touch, 3x) draws at 2 dots per point with working taps, every tool button inside
// the screen, a <=2-line status bar with full measurements box, and rotation, while desktop and <=2x touch screens stay unchanged.
// Exit 0 when all of it comes, 1 with the reason when it doesn't.
//   node tools/TRY_THE_WEB_PAGE.mjs <dist/web or a link> [picture.png]
import fs from 'node:fs';
import path from 'node:path';
import { open } from '../web/lean/tab.mjs';
import { serveWebDir } from '../web/lean/measure.mjs';

const [what, picture] = process.argv.slice(2);
const _nodeMajor = parseInt(process.versions.node.split('.')[0], 10);
if (_nodeMajor < 22) {
  console.error(`TRY_THE_WEB_PAGE.mjs needs Node >= 22 (found ${process.version})`);
  process.exit(2);
}
// LIMIT_S only ends a try that hangs: each step has its own limit. A busy box takes over 480 s, idle 210 (2026-12-29).
const LIMIT_S = 1200, FREECAD_S = 150;      // a FreeCAD that takes longer than this to start is no use to a visitor
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const tabs = new Set();
let srv;
const tutorial = !/^https?:/.test(what) && fs.existsSync(path.join(what, 'tutorial', 'index.html'));
const checkCompiled = !/^https?:/.test(what) &&
  fs.existsSync(path.join(what, 'freecad', 'start.js')) &&
  /NAPKIN_PACKS\s*=\s*\{/.test(fs.readFileSync(path.join(what, 'freecad', 'start.js'), 'utf8'));

const PY_AUDIT_SC = `
import builtins, importlib._bootstrap_external as _ibe, importlib.util as _iu, os as _os, sys as _sys
_pre = sorted(p for m in list(_sys.modules.values()) for p in [getattr(m, "__file__", None) or ""]
              if p.endswith(".py") and not p.endswith("sitecustomize.py") and not _os.path.isfile(_iu.cache_from_source(p)))
_compiled = []
_orig = _ibe.SourceFileLoader.source_to_code
def _count(self, data, path, *, _optimize=-1):
    p = str(path)
    if not p.endswith("sitecustomize.py"):
        _compiled.append(p)
    return _orig(self, data, path, _optimize=_optimize)
_ibe.SourceFileLoader.source_to_code = _count
builtins._NAPKIN_PY_AUDIT = lambda: {"readyMade": bool(_os.environ.get("NAPKIN_READY_MADE")), "preSite": _pre, "compiled": list(_compiled)}
`;

function instrumentWorkerForAudit(src) {
  const dump = 'import builtins, json; open("/tmp/py_audit.json", "w").write(json.dumps(builtins._NAPKIN_PY_AUDIT()))';
  let out = `const _try_sc = ${JSON.stringify(PY_AUDIT_SC)}; const _try_dump = ${JSON.stringify(dump)};\n` + src;
  out = out.replace(
    "M.ENV.HOME = '/home/web';",
    "M.ENV.HOME = '/home/web'; try { M.FS.mkdir('/lib'); } catch (e) {} try { M.FS.mkdir('/lib/python3.14'); } catch (e) {} M.FS.writeFile('/lib/python3.14/sitecustomize.py', _try_sc);"
  );
  out = out.replace(
    'ready = true;',
    `run(_try_dump); console.log('NAPKIN_PY_AUDIT ' + mod.FS.readFile('/tmp/py_audit.json', { encoding: 'utf8' })); ready = true;`
  );
  out = out.replace(
    '  drain();\n}',
    `  if (line.includes('"sync"')) { run(_try_dump); console.log('NAPKIN_PY_AUDIT ' + M.FS.readFile('/tmp/py_audit.json', { encoding: 'utf8' })); }\n  drain();\n}`
  );
  return out;
}

async function end(why) {
  for (const t of [...tabs]) { tabs.delete(t); try { await t.close(); } catch {} }
  try { srv?.close(); } catch {}
  console.log(why ? 'FAILED: ' + why : 'PASSED: the page drew a box and FreeCAD confirmed it' +
    (tutorial ? "; the tutorial's first level stands" : '') +
    (checkCompiled ? '; 0 .py compiled (ready_made used)' : '') +
    '; phone draws at 2x');
  process.exit(why ? 1 : 0);
}
setTimeout(() => end(`nothing after ${LIMIT_S} s`), LIMIT_S * 1000).unref();

let url = what;
if (!/^https?:/.test(what)) {
  srv = await serveWebDir(what, checkCompiled ? {
    transform: (rel, file) => rel.endsWith('/freecad/worker.js') ? instrumentWorkerForAudit(fs.readFileSync(file, 'utf8')) : undefined,
  } : {});
  url = srv.url;
} else if (!url.endsWith('/')) {
  url += '/';
}

const SPY_INIT = `
  window.heard = { meshes: 0, boxes: 0, chunks: 0, bigChunks: 0 };
  const Plain = Worker;
  window.Worker = class extends Plain { constructor(...a) { super(...a); this.addEventListener('message', ({ data }) => {
    if (data.path?.endsWith('.bin')) heard.meshes++;
    if (typeof data === 'string' && heard.meshes && JSON.parse(data).cmd === 'sync' && JSON.parse(data).ok) heard.boxes++; }); } };
  const post = MessagePort.prototype.postMessage;
  MessagePort.prototype.postMessage = function (msg, ...rest) {
    if (msg?.cmd === 'chunk' && msg.data instanceof Float32Array) {
      heard.chunks++;
      if (msg.data.buffer.byteLength !== msg.data.byteLength) heard.bigChunks++;
    }
    return post.call(this, msg, ...rest);
  };`;

async function openTab(opts) {
  const t = await open({ ...opts, autoAttach: false });
  t.pyAudit = null;
  if (checkCompiled) {
    t.on(async (m) => {
      if (m.method === 'Target.attachedToTarget') {
        try { await t.send('Runtime.enable', {}, m.params.sessionId); } catch {}
      } else if (m.method === 'Runtime.consoleAPICalled') {
        const txt = m.params.args.map((a) => a.value ?? a.description ?? '').join(' ');
        if (txt.startsWith('NAPKIN_PY_AUDIT ')) t.pyAudit = JSON.parse(txt.slice('NAPKIN_PY_AUDIT '.length));
      }
    });
    await t.send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true });
  }
  tabs.add(t);
  return t;
}
async function assertNoPyCompiled(t, label) {
  if (!checkCompiled) return;
  if (!t.pyAudit) await end(`${label}: never received Python compile audit from FreeCAD worker`);
  if (!t.pyAudit.readyMade) await end(`${label}: NAPKIN_READY_MADE was not used`);
  if (t.pyAudit.preSite.length) await end(`${label}: ${t.pyAudit.preSite.length} pre-site .py lacked .pyc (${t.pyAudit.preSite.slice(0, 5).join(', ')})`);
  if (t.pyAudit.compiled.length) await end(`${label}: compiled ${t.pyAudit.compiled.length} .py file(s) (${t.pyAudit.compiled.slice(0, 5).join(', ')})`);
}
async function closeTab(t) {
  tabs.delete(t);
  await t.close();
}
const ask = (t, js) => t.evaluate(js).catch(() => undefined);
async function until(t, js, seconds, why) {
  for (let i = 0; i < seconds * 5; i++) { if (await ask(t, js)) return; await sleep(200); }
  await end(why + (t.errors.length ? ' (' + t.errors[0].slice(0, 300) + ')' : '') + `; the page says: ${await ask(t, "document.body.innerText.trim().slice(0, 300)")}`);
}
async function checkCanvas(t, w, h, dpr, label) {
  await until(t, `(() => { const c = document.getElementById('canvas'); return c && c.width === ${Math.round(w * dpr)} && c.height === ${Math.round(h * dpr)} && window.devicePixelRatio === ${dpr}; })()`, 15,
    `${label}: expected ${Math.round(w * dpr)}x${Math.round(h * dpr)} at dpr=${dpr}, got ${JSON.stringify(await ask(t, "(() => { const c = document.getElementById('canvas'); return { dpr: window.devicePixelRatio, w: c?.width, h: c?.height, coarse: matchMedia('(pointer: coarse)').matches }; })()"))}`);
}
async function checkLayout(t, label, { expectFlow = null, expectPhone = null, maxToolbarRows = null, expectNarrowStatus = null, maxStatusLines = 2 } = {}) {
  await until(t, 'typeof window.napkinLayout === "function"', 15, `${label}: window.napkinLayout missing`);
  let lay = null;
  for (let i = 0; i < 20; i++) {
    lay = await ask(t, '(window.napkinLayout(), JSON.parse(window.napkinOut))');
    if (lay && lay.view && lay.view[0] > 0 &&
        (expectFlow === null || (lay.toolbar_mode === 2) === expectFlow) &&
        (expectPhone === null || !!lay.phone_mode === expectPhone) &&
        (expectNarrowStatus === null || lay.status_narrow === expectNarrowStatus)) break;
    await sleep(150);
  }
  if (!lay) await end(`${label}: napkinLayout returned nothing`);
  const [vw, vh] = lay.view;
  if (expectFlow !== null && (lay.toolbar_mode === 2) !== expectFlow) {
    await end(`${label}: expected toolbar flow=${expectFlow}, got mode=${lay.toolbar_mode} at ${vw}x${vh}`);
  }
  if (expectPhone !== null && !!lay.phone_mode !== expectPhone) {
    await end(`${label}: expected phone_mode=${expectPhone}, got ${lay.phone_mode} (mode=${lay.toolbar_mode}) at ${vw}x${vh}`);
  }
  if (expectNarrowStatus !== null && lay.status_narrow !== expectNarrowStatus) {
    await end(`${label}: expected status_narrow=${expectNarrowStatus}, got ${lay.status_narrow} at ${vw}x${vh}`);
  }
  const toolEntries = Object.entries(lay.tools || {});
  if (expectPhone) {
    const visibleTools = toolEntries.filter(([, r]) => r[2] > 0 && r[3] > 0);
    for (const req of ['select', 'rect', 'circle', 'push', 'move', 'rotate']) {
      const r = lay.tools?.[req];
      if (!r || !(r[2] > 0 && r[3] > 0)) await end(`${label}: pinned phone tool ${req} is not visible`);
    }
    if (visibleTools.length > 7) await end(`${label}: expected <= 7 visible phone tools, got ${visibleTools.length}`);
    const mb = lay.more_button || [0, 0, 0, 0];
    if (!(mb[2] > 0 && mb[3] > 0) || mb[0] < -0.5 || mb[0] + mb[2] > vw + 0.5) {
      await end(`${label}: More button missing or overflows ${vw}x${vh}: ${JSON.stringify(mb)}`);
    }
    const checkRects = [...visibleTools, ...Object.entries(lay.arrows || {}).filter(([, r]) => r[2] > 0 && r[3] > 0).map(([k, v]) => ['arrow:' + k, v])];
    for (const [id, r] of checkRects) {
      const [x, y, w, h] = r;
      if (x < -0.5 || y < -0.5 || x + w > vw + 0.5 || y + h > vh + 0.5) {
        await end(`${label}: button ${id} overflows screen ${vw}x${vh}: ${JSON.stringify(r)}`);
      }
    }
    if (maxToolbarRows !== null) {
      const ys = [];
      for (const r of [...visibleTools.map(([, v]) => v), mb]) {
        if (!ys.some((y) => Math.abs(r[1] - y) < 10)) ys.push(r[1]);
      }
      if (ys.length > maxToolbarRows) {
        await end(`${label}: phone toolbar took ${ys.length} rows (limit ${maxToolbarRows}) at ${vw}x${vh}`);
      }
    }
  } else {
    if (toolEntries.length < 10) await end(`${label}: expected >=10 tool buttons, got ${toolEntries.length}`);
    for (const [id, r] of [...toolEntries, ...Object.entries(lay.arrows || {}).map(([k, v]) => ['arrow:' + k, v])]) {
      const [x, y, w, h] = r;
      if (!(w > 0 && h > 0)) await end(`${label}: button ${id} is not visible (${JSON.stringify(r)})`);
      if (x < -0.5 || y < -0.5 || x + w > vw + 0.5 || y + h > vh + 0.5) {
        await end(`${label}: button ${id} overflows screen ${vw}x${vh}: ${JSON.stringify(r)}`);
      }
    }
  }
  if (lay.status_lines > maxStatusLines) {
    await end(`${label}: status bar wrapped to ${lay.status_lines} lines (limit ${maxStatusLines}), rect=${JSON.stringify(lay.status)}`);
  }
  const [bx, by, bw, bh] = lay.measure_box || [0, 0, 0, 0];
  if (!(bw >= 149.5 && bh > 0 && bh <= 38 && bx >= 0 && bx + bw <= vw + 0.5 && by + bh <= vh + 0.5)) {
    await end(`${label}: measurements box clipped or stretched: ${JSON.stringify(lay.measure_box)} in ${vw}x${vh}`);
  }
  const [sx, sy, sw, sh] = lay.status || [0, 0, 0, 0];
  if (sy + sh > vh + 1.0 || sh > vh * 0.1) {
    await end(`${label}: status bar too tall or off bottom: ${JSON.stringify(lay.status)} in ${vw}x${vh}`);
  }
  const [nx, ny, nw, nh] = lay.note || [0, 0, 0, 0];
  if (nw > 0 && (nx < -0.5 || nx + nw > vw + 0.5)) {
    await end(`${label}: toolbar note overflows screen ${vw}x${vh}: ${JSON.stringify(lay.note)}`);
  }
  return lay;
}
const mouse = (t, type, x, y) => t.send('Input.dispatchMouseEvent', {
  type, x, y, button: type === 'mouseMoved' ? 'none' : 'left',
  buttons: type === 'mousePressed' ? 1 : 0, clickCount: type === 'mouseMoved' ? 0 : 1,
});
async function click(t, x, y) {
  await mouse(t, 'mouseMoved', x - 6, y + 4); await sleep(200);
  await mouse(t, 'mouseMoved', x, y); await sleep(300);
  await mouse(t, 'mousePressed', x, y); await sleep(80);
  await mouse(t, 'mouseReleased', x, y); await sleep(500);
}
async function tap(t, x, y) {
  await t.touch('touchStart', [[x, y]]); await sleep(70);
  await t.touch('touchEnd', []); await sleep(300);
}
async function checkMultiTouch(t, label, getCam) {
  const c0 = await getCam();
  if (!Array.isArray(c0) || c0.length < 5) await end(`${label}: missing camera state (${JSON.stringify(c0)})`);
  // 2-finger pinch (spread apart -> closer)
  await t.touch('touchStart', [[140, 420], [250, 420]]); await sleep(250);
  for (let i = 1; i <= 6; i++) {
    await t.touch('touchMove', [[140 - i * 12, 420], [250 + i * 12, 420]]); await sleep(100);
  }
  await t.touch('touchEnd', []); await sleep(350);
  const c1 = await getCam();
  if (!(c1[0] < c0[0] - 0.01)) await end(`${label}: two-finger pinch did not zoom in (${c0[0]} -> ${c1[0]})`);
  // 2-finger drag to orbit (turn yaw & pitch)
  await t.touch('touchStart', [[160, 420], [240, 420]]); await sleep(250);
  for (let i = 1; i <= 6; i++) {
    await t.touch('touchMove', [[160 + i * 10, 420 - i * 8], [240 + i * 10, 420 - i * 8]]); await sleep(100);
  }
  await t.touch('touchEnd', []); await sleep(350);
  const c2 = await getCam();
  if (!(Math.abs(c2[1] - c1[1]) > 0.02 || Math.abs(c2[2] - c1[2]) > 0.02)) {
    await end(`${label}: two-finger turn did not orbit (${JSON.stringify(c1.slice(1, 3))} -> ${JSON.stringify(c2.slice(1, 3))})`);
  }
  // 3-finger drag to slide target
  await t.touch('touchStart', [[120, 420], [195, 420], [270, 420]]); await sleep(250);
  for (let i = 1; i <= 6; i++) {
    await t.touch('touchMove', [[120 + i * 10, 420 - i * 6], [195 + i * 10, 420 - i * 6], [270 + i * 10, 420 - i * 6]]); await sleep(100);
  }
  await t.touch('touchEnd', []); await sleep(350);
  const c3 = await getCam();
  const moved = c3.slice(3).some((v, idx) => Math.abs(v - c2[3 + idx]) > 0.01);
  if (!moved) {
    await end(`${label}: three-finger slide did not move target (${JSON.stringify(c2.slice(3))} -> ${JSON.stringify(c3.slice(3))})`);
  }
}

// 1. Desktop (1500x900 @ 1x): draw & pull a box, check tutorial + sliced audio chunks
const desk = await openTab({ width: 1500, height: 900, dpr: 1, mobile: false });
await desk.init(SPY_INIT);
await desk.goto(url);
await until(desk, "document.getElementById('loading')?.hidden", 60, 'Napkin never started');
await checkCanvas(desk, 1500, 900, 1, 'desktop 1x');
await until(desk, 'napkinWorker.ready', FREECAD_S, 'FreeCAD never got ready');
await sleep(2500);
await click(desk, 600, 560); await click(desk, 850, 640); await sleep(1500);       // a rectangle: the tool the window starts with
await desk.key('p');
await sleep(500);
await click(desk, 720, 610); await click(desk, 720, 480);
await until(desk, 'heard.boxes > 0', 30, "FreeCAD's mesh of the box never came");
await checkLayout(desk, 'desktop /napkin/', { expectFlow: false, expectNarrowStatus: false, maxStatusLines: 1 });
await assertNoPyCompiled(desk, 'desktop /napkin/');
await sleep(1500);
if (picture) await desk.shot(picture);
if (tutorial && !desk.errors.length) {
  desk.pyAudit = null;
  await desk.goto(url + 'tutorial/');
  await until(desk, "location.pathname.endsWith('/tutorial/') && document.getElementById('loading')?.hidden && window.pipsState", 90, 'The tutorial never started');
  await until(desk, "(pipsState(), JSON.parse(pipsOut).level === 1 && JSON.parse(pipsOut).ops >= 5 && JSON.parse(pipsOut).label === '0/4' && heard.boxes > 0)", FREECAD_S, "The tutorial's first level never stood");
  await assertNoPyCompiled(desk, 'desktop /napkin/tutorial/');
  await checkCanvas(desk, 1500, 900, 1, 'desktop tutorial 1x');
  await click(desk, 1480, 120);      // wake the page's AudioContext so the tutorial's sound worklet runs
  await until(desk, 'heard.chunks > 0', 15, 'The tutorial sound worklet got no chunks');
  if (await ask(desk, 'heard.bigChunks > 0')) await end('The tutorial sound worklet posted whole-buffer views instead of sliced chunks');
  await sleep(1500);
  if (picture) await desk.shot(picture.replace(/(\.png)?$/, '-tutorial.png'));
}
if (desk.errors.length) await end('the page threw: ' + desk.errors[0].slice(0, 300));
await closeTab(desk);

// 2. Pretend phone (390x844 @ 3x, touch): draws at 2x, taps hit what's under them, and rotation keeps 2x
const phone = await openTab({ width: 390, height: 844, dpr: 3, mobile: true });
await phone.init(SPY_INIT);
await phone.goto(url);
await until(phone, "document.getElementById('loading')?.hidden", 60, 'Phone Napkin never started');
await checkCanvas(phone, 390, 844, 2, 'phone 3x portrait');
await until(phone, 'napkinWorker.ready', FREECAD_S, 'Phone FreeCAD never got ready');
await sleep(2000);
const pLay = await checkLayout(phone, 'phone /napkin/ portrait', { expectPhone: true, maxToolbarRows: 2, expectNarrowStatus: true, maxStatusLines: 2 });
if (picture) await phone.shot(picture.replace(/(\.png)?$/, '-phone-portrait.png'));
await checkMultiTouch(phone, 'phone /napkin/', () => ask(phone, '(window.napkinLayout(), JSON.parse(window.napkinOut).cam)'));
if (pLay.keys_button?.[2] > 0) {
  const kb = pLay.keys_button;
  await tap(phone, kb[0] + kb[2] / 2, kb[1] + kb[3] / 2); await sleep(300);
  const padOpenLay = await ask(phone, '(window.napkinLayout(), JSON.parse(window.napkinOut))');
  if (!padOpenLay?.pad_open) await end('Phone /napkin/ Keys button did not open pad');
  if (picture) await phone.shot(picture.replace(/(\.png)?$/, '-phone-portrait-keys.png'));
  await tap(phone, kb[0] + kb[2] / 2, kb[1] + kb[3] / 2); await sleep(300);
} else {
  await end('Phone /napkin/ Keys button missing in portrait');
}
await tap(phone, 130, 570); await tap(phone, 270, 480); await sleep(800);
// Tap Push/Pull directly on the phone toolbar (reachable in one tap on upright phone).
const pushBtn = pLay.tools.push;
await tap(phone, pushBtn[0] + pushBtn[2] / 2, pushBtn[1] + pushBtn[3] / 2); await sleep(400);
await phone.touch('touchStart', [[200, 525]]); await sleep(120);
for (let i = 1; i <= 8; i++) { await phone.touch('touchMove', [[200, 525 - i * 14]]); await sleep(40); }
await phone.touch('touchEnd', []);
await until(phone, 'heard.boxes > 0', 30, 'Phone tap/drag on /napkin/ never made a box');
// Open More, pick Arc, and verify Arc appears in the phone bar.
const mb = pLay.more_button;
await tap(phone, mb[0] + mb[2] / 2, mb[1] + mb[3] / 2); await sleep(400);
const moreLay = await ask(phone, '(window.napkinLayout(), JSON.parse(window.napkinOut))');
if (!moreLay?.more_open) await end('Phone More menu never opened');
if (picture) await phone.shot(picture.replace(/(\.png)?$/, '-phone-more.png'));
const arcR = moreLay.more_items?.arc;
if (!arcR || !(arcR[2] > 0 && arcR[3] >= 40)) await end(`Phone More missing finger-sized Arc button: ${JSON.stringify(arcR)}`);
await tap(phone, arcR[0] + arcR[2] / 2, arcR[1] + arcR[3] / 2); await sleep(400);
const afterMore = await checkLayout(phone, 'phone /napkin/ portrait after More', { expectPhone: true, maxToolbarRows: 2, expectNarrowStatus: true, maxStatusLines: 2 });
if (afterMore.more_open || !(afterMore.tools?.arc?.[2] > 0)) await end('Phone picking Arc from More did not close More and show Arc in bar');
await phone.size(844, 390);
await checkCanvas(phone, 844, 390, 2, 'phone 3x landscape');
const landLay = await checkLayout(phone, 'phone /napkin/ landscape', { expectPhone: true, maxToolbarRows: 1, expectNarrowStatus: false, maxStatusLines: 1 });
if (!(landLay.tools?.arc?.[2] > 0)) await end('Phone rotating to landscape lost Arc from bar');
if (picture) await phone.shot(picture.replace(/(\.png)?$/, '-phone-landscape.png'));
if (landLay.keys_button?.[2] > 0) {
  const lkb = landLay.keys_button;
  await tap(phone, lkb[0] + lkb[2] / 2, lkb[1] + lkb[3] / 2); await sleep(300);
  if (picture) await phone.shot(picture.replace(/(\.png)?$/, '-phone-landscape-keys.png'));
  await tap(phone, lkb[0] + lkb[2] / 2, lkb[1] + lkb[3] / 2); await sleep(300);
}
await phone.size(390, 844);
await checkCanvas(phone, 390, 844, 2, 'phone 3x back to portrait');
await checkLayout(phone, 'phone /napkin/ back to portrait', { expectPhone: true, maxToolbarRows: 2, expectNarrowStatus: true, maxStatusLines: 2 });
if (phone.errors.length) await end('the phone page threw: ' + phone.errors[0].slice(0, 300));
await closeTab(phone);
if (tutorial) {
  const phoneTut = await openTab({ width: 390, height: 844, dpr: 3, mobile: true });
  await phoneTut.init(SPY_INIT);
  await phoneTut.goto(url + 'tutorial/');
  await until(phoneTut, "location.pathname.endsWith('/tutorial/') && document.getElementById('loading')?.hidden && window.pipsState", 90, 'Phone tutorial never started');
  await until(phoneTut, "(pipsState(), JSON.parse(pipsOut).level === 1 && JSON.parse(pipsOut).ops >= 5 && JSON.parse(pipsOut).label === '0/4' && heard.boxes > 0)", FREECAD_S, 'Phone tutorial level 1 never stood');
  await checkCanvas(phoneTut, 390, 844, 2, 'phone tutorial 3x portrait');
  await ask(phoneTut, 'window.pipsHold(true)');
  await until(phoneTut, "(pipsState(), JSON.parse(pipsOut).view === '(390.0, 844.0)')", 10, 'Phone tutorial logical view size changed');
  const tapRect = async (name) => {
    const r = await ask(phoneTut, `(pipsRect(${JSON.stringify(name)}), JSON.parse(pipsOut))`);
    if (!r || !(r[2] > 0 && r[3] > 0)) await end(`Phone tutorial control not found: ${name}`);
    await tap(phoneTut, r[0] + r[2] / 2, r[1] + r[3] / 2);
  };
  await until(phoneTut, "(pipsRect('keys'), JSON.parse(pipsOut)[2] > 0)", 10, 'Phone tutorial Keys button missing in portrait');
  await checkLayout(phoneTut, 'phone /napkin/tutorial/ portrait', { expectPhone: true, maxToolbarRows: 2, expectNarrowStatus: true, maxStatusLines: 2 });
  if (picture) await phoneTut.shot(picture.replace(/(\.png)?$/, '-phone-tutorial.png'));
  await checkMultiTouch(phoneTut, 'phone /napkin/tutorial/', () => ask(phoneTut, '(pipsState(), JSON.parse(pipsOut).cam)'));
  await tapRect('tool:rect');
  await until(phoneTut, "(pipsState(), JSON.parse(pipsOut).tool === 'rect')", 10, 'Phone tap on Rectangle tool button missed');
  await tapRect('tool:push');
  await until(phoneTut, "(pipsState(), JSON.parse(pipsOut).tool === 'push')", 10, 'Phone tap on Push/Pull tool button missed');
  const p = await ask(phoneTut, '(pipsScreen(1400, 700, 0), JSON.parse(pipsOut))');
  const q = await ask(phoneTut, '(pipsScreen(1400, 700, 50), JSON.parse(pipsOut))');
  await phoneTut.touch('touchStart', [[p[0], p[1]]]); await sleep(300);
  for (let i = 1; i <= 10; i++) { await phoneTut.touch('touchMove', [[p[0], p[1] + (q[1] - p[1]) * i / 10]]); await sleep(50); }
  await phoneTut.touch('touchEnd', []);
  await until(phoneTut, '(pipsState(), JSON.parse(pipsOut).ops >= 6)', 15, 'Phone drag on tutorial level-1 rectangle missed');
  await assertNoPyCompiled(phoneTut, 'phone /napkin/tutorial/ after board pull');
  await phoneTut.size(844, 390);
  await checkCanvas(phoneTut, 844, 390, 2, 'phone tutorial 3x landscape');
  await until(phoneTut, "(pipsState(), JSON.parse(pipsOut).view === '(844.0, 390.0)')", 10, 'Phone tutorial landscape view size wrong');
  await checkLayout(phoneTut, 'phone /napkin/tutorial/ landscape', { expectPhone: true, maxToolbarRows: 1, expectNarrowStatus: false, maxStatusLines: 1 });
  await tapRect('keys');
  await until(phoneTut, "(pipsRect('pad:5'), JSON.parse(pipsOut)[2] > 0)", 10, 'Phone tap on Keys button missed after rotation');
  await phoneTut.size(390, 844);
  await checkCanvas(phoneTut, 390, 844, 2, 'phone tutorial 3x back to portrait');
  await checkLayout(phoneTut, 'phone /napkin/tutorial/ back to portrait', { expectPhone: true, maxToolbarRows: 2, expectNarrowStatus: true, maxStatusLines: 2 });
  if (phoneTut.errors.length) await end('the phone tutorial page threw: ' + phoneTut.errors[0].slice(0, 300));
  await closeTab(phoneTut);
}

// 3. Computer screen at 3x (non-touch) and touch screen at <= 2x (1.5x) stay unchanged
for (const [label, opts] of [
  ['desktop 3x (non-touch)', { width: 600, height: 400, dpr: 3, mobile: false }],
  ['touch 1.5x (<=2 unchanged)', { width: 800, height: 600, dpr: 1.5, mobile: true }],
]) {
  const t = await openTab(opts);
  await t.goto(url);
  await until(t, "document.getElementById('loading')?.hidden", 60, `${label} never started`);
  await checkCanvas(t, opts.width, opts.height, opts.dpr, label);
  if (t.errors.length) await end(`${label} threw: ` + t.errors[0].slice(0, 300));
  await closeTab(t);
}

await end('');
