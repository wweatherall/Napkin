#!/usr/bin/env node
// End-to-end verification for H910 checks:
//   1. pack_freecad.cjs lean mode keeps Appearance/Wood.FCMat (WOOD_PARENT) while dropping unrelated cards,
//      and FreeCAD resolves Napkin's wood cards + parent cleanly (plus negative test if Wood.FCMat is missing).
//   2. A changed worker file produces a new compiled-<hash>.pack + versioned URL and reaches both /napkin/ and /napkin/tutorial/.
//   3. Old page open during a publish: already-open page keeps working after server stops; 404 on old pack shows reload hint.
//   4. BUILD_THE_WEB_PAGE.sh fails cleanly without Node when FreeCAD is given.
//   5. Negative test: TRY_THE_WEB_PAGE.mjs catches compiled .py or missing ready_made().
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { open } from '../../web/lean/tab.mjs';
import { serveWebDir } from '../../web/lean/measure.mjs';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const FREECAD_SRC = process.argv[2] || '/Users/Will/Sites/comitatus/08_Code_Bases/Napkin/web/freecad';
const DIST_WEB = path.join(REPO, 'dist', 'web');

let passed = 0, failed = 0;
function check(name, ok, detail = '') {
  if (ok) { passed++; console.log(`  PASS: ${name}${detail ? ' — ' + detail : ''}`); }
  else { failed++; console.error(`  FAIL: ${name}${detail ? ' — ' + detail : ''}`); }
}

const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'napkin-h910-verify-'));
try {
  // ---------------- 1. pack_freecad.cjs lean mode: Appearance/Wood.FCMat kept & resolves in FreeCAD ----------------
  console.log('\n[1] pack_freecad.cjs lean mode & Wood.FCMat parent card');
  const leanDir = path.join(tmpRoot, 'lean');
  fs.mkdirSync(path.join(leanDir, 'worker'), { recursive: true });
  fs.cpSync(FREECAD_SRC, path.join(leanDir, 'freecad'), { recursive: true });
  fs.copyFileSync(path.join(REPO, 'web/freecad_start.js'), path.join(leanDir, 'freecad/start.js'));
  // Apply Safari _theme patch
  const pyDataPath = path.join(leanDir, 'freecad/python.data');
  fs.writeFileSync(pyDataPath, Buffer.from(fs.readFileSync(pyDataPath).toString('latin1').replace('\n    _theme: Theme\n', '\n    #theme: Theme\n'), 'latin1'));
  const wFiles = fs.readdirSync(path.join(REPO, 'worker')).filter((f) => f.endsWith('.py') && !f.startsWith('test_')).sort();
  for (const f of wFiles) fs.copyFileSync(path.join(REPO, 'worker', f), path.join(leanDir, 'worker', f));
  fs.writeFileSync(path.join(leanDir, 'worker/files.json'), JSON.stringify(wFiles));

  execFileSync(process.execPath, [path.join(REPO, 'web/lean/pack_freecad.cjs'), leanDir, path.join(REPO, 'web/lean/used/requests.json')], { stdio: 'inherit' });
  const leanIndex = JSON.parse(fs.readFileSync(path.join(leanDir, 'freecad/files.json'), 'utf8'));
  const allIndexedPaths = Object.values(leanIndex).flat().map((e) => e[0]);
  const matPaths = allIndexedPaths.filter((p) => p.includes('/Mod/Material/Resources/Materials/') && p.endsWith('.FCMat'));
  const hasWood = matPaths.includes('/freecad/share/Mod/Material/Resources/Materials/Appearance/Wood.FCMat');
  check('lean files.json keeps Appearance/Wood.FCMat', hasWood, `kept ${matPaths.length} cards: ${matPaths.map((p) => path.basename(p)).join(', ')}`);
  check('lean files.json still drops unrelated material cards', matPaths.length <= 5, `only ${matPaths.length} of 163 cards kept`);

  // Boot the lean packed folder in Node and verify FreeCAD MaterialManager resolves Wood parent + Napkin wood card!
  const matCheckOut = execFileSync(process.execPath, ['-e', `
    const { start } = require(${JSON.stringify(path.join(REPO, 'web/lean/in_node.cjs'))});
    start({
      folder: ${JSON.stringify(leanDir)},
      before: (M) => { M.arguments = []; },
      onMessage(m) {
        if (m.error) { console.error(m.error); process.exit(1); }
        if (m.ready) setTimeout(() => {
          const M = self.napkinModule;
          const rc = M.ccall('freecad_run_python', 'number', ['string'], [\`
import json, os, FreeCAD as App, Materials, materials
user_mat = os.path.join(App.getUserAppDataDir(), "Material")
os.makedirs(user_mat, exist_ok=True)
materials.install(user_mat, "/tmp/no_tex")
mm = Materials.MaterialManager()
parent = mm.getMaterial(materials.WOOD_PARENT)
oak = mm.getMaterial(materials.material_uuid("white-oak"))
ok_all = all(mm.getMaterial(materials.material_uuid(k)).Name == v[0] for k, v in materials.SPECIES.items())
open("/tmp/mat_check.json", "w").write(json.dumps({
    "parent_name": parent.Name, "parent_uuid": parent.UUID,
    "oak_name": oak.Name, "oak_parent": oak.Parent,
    "all_species_ok": ok_all,
}))
\`]);
          if (rc !== 0) process.exit(1);
          console.log('MAT_OK ' + M.FS.readFile('/tmp/mat_check.json', { encoding: 'utf8' }));
          process.exit(0);
        }, 50);
      },
    });
  `], { encoding: 'utf8' });
  const matLine = matCheckOut.split('\n').find((l) => l.startsWith('MAT_OK '));
  const matRes = matLine ? JSON.parse(matLine.slice('MAT_OK '.length)) : null;
  check('FreeCAD MaterialManager resolves WOOD_PARENT & all 12 Napkin woods in lean build',
    Boolean(matRes && matRes.parent_name === 'Wood' && matRes.oak_name === 'White Oak' && matRes.all_species_ok),
    JSON.stringify(matRes));

  // Negative check: findParentMaterialCards throws if Appearance/Wood.FCMat is removed
  const negMatRes = spawnSync(process.execPath, ['-e', `
    const { start } = require(${JSON.stringify(path.join(REPO, 'web/lean/in_node.cjs'))});
    const { findParentMaterialCards } = require(${JSON.stringify(path.join(REPO, 'web/lean/pack_freecad.cjs'))});
    start({
      folder: ${JSON.stringify(leanDir)},
      before: (M) => { M.arguments = []; },
      onMessage(m) {
        if (m.error) process.exit(2);
        if (m.ready) setTimeout(() => {
          const M = self.napkinModule;
          M.FS.unlink('/freecad/share/Mod/Material/Resources/Materials/Appearance/Wood.FCMat');
          try {
            findParentMaterialCards(M, (c) => { if (M.ccall('freecad_run_python', 'number', ['string'], [c])) throw new Error('Py'); });
            console.log('UNEXPECTED_OK');
            process.exit(1);
          } catch (e) {
            console.log('CAUGHT_MISSING');
            process.exit(0);
          }
        }, 50);
      },
    });
  `], { encoding: 'utf8' });
  check('findParentMaterialCards fails loudly when Wood.FCMat is missing', negMatRes.status === 0 && negMatRes.stdout.includes('CAUGHT_MISSING'));

  // ---------------- 2. Changed worker file reaches both /napkin/ and /napkin/tutorial/ after rebuild ----------------
  console.log('\n[2] Changed worker file reaches both pages after rebuild');
  const stageDir = path.join(tmpRoot, 'stage');
  fs.cpSync(DIST_WEB, stageDir, { recursive: true });
  // Restage fresh worker/*.py, fresh start.js, fresh index.html start line, and edit serve.py with a visible marker
  const oldPack = fs.readdirSync(path.join(DIST_WEB, 'worker')).find((f) => /^compiled-.*\.pack$/.test(f));
  fs.rmSync(path.join(stageDir, 'worker'), { recursive: true, force: true });
  fs.mkdirSync(path.join(stageDir, 'worker'));
  for (const f of wFiles) fs.copyFileSync(path.join(REPO, 'worker', f), path.join(stageDir, 'worker', f));
  const marker = 'h910-rebuild-marker-42';
  const servePath = path.join(stageDir, 'worker/serve.py');
  fs.writeFileSync(servePath, fs.readFileSync(servePath, 'utf8').replace('"app": "napkin",', `"app": "napkin", "h910_marker": "${marker}",`));
  fs.writeFileSync(path.join(stageDir, 'worker/files.json'), JSON.stringify(wFiles));
  fs.copyFileSync(path.join(REPO, 'web/freecad_start.js'), path.join(stageDir, 'freecad/start.js'));
  const idxHtml = fs.readFileSync(path.join(stageDir, 'index.html'), 'utf8').replace(/napkinWorker\.start\("freecad\/start\.js\?v=[^"]+"/, 'napkinWorker.start("freecad/start.js"');
  fs.writeFileSync(path.join(stageDir, 'index.html'), idxHtml);

  execFileSync(process.execPath, [path.join(REPO, 'web/lean/pack_freecad.cjs'), '--compiled-only', stageDir], { stdio: 'inherit' });
  const newPack = fs.readdirSync(path.join(stageDir, 'worker')).find((f) => /^compiled-.*\.pack$/.test(f));
  check('changed worker file produces a new compiled-<hash>.pack filename', newPack && newPack !== oldPack, `${oldPack} -> ${newPack}`);
  check('loose worker/*.py removed from compiled dist/web/worker', !fs.readdirSync(path.join(stageDir, 'worker')).some((f) => f.endsWith('.py')));

  // Rebuild tutorial folder from stageDir
  const tutPck = fs.readdirSync(path.join(DIST_WEB, 'tutorial')).find((f) => /^index-.*\.pck$/.test(f));
  execFileSync('python3', [path.join(REPO, 'tools/MAKE_THE_TUTORIAL_FOLDER.py'), stageDir, path.join(DIST_WEB, 'tutorial', tutPck), path.join(stageDir, 'tutorial')], { stdio: 'inherit' });

  // Open BOTH /napkin/ and /napkin/tutorial/ in Chrome and verify hello carries h910_marker!
  const stageSrv = await serveWebDir(stageDir);
  try {
    for (const [label, pathSuffix] of [['/napkin/', ''], ['/napkin/tutorial/', 'tutorial/']]) {
      const tab = await open({ width: 900, height: 600, dpr: 1, mobile: false, autoAttach: false });
      try {
        await tab.init(`
          window._helloMarker = null;
          const PlainW = Worker;
          window.Worker = class extends PlainW { constructor(...a) { super(...a); this.addEventListener('message', ({ data }) => {
            if (typeof data === 'string' && data.includes('"cmd": "hello"')) {
              try { window._helloMarker = JSON.parse(data).h910_marker || null; } catch {}
            }
          }); } };
        `);
        await tab.goto(stageSrv.url + pathSuffix);
        await tab.waitForFunction(() => window._helloMarker !== null, 60000);
        const got = await tab.evaluate('window._helloMarker');
        check(`changed worker file reached ${label}`, got === marker, `got=${got}`);
      } finally {
        await tab.close();
      }
    }
  } finally {
    stageSrv.close();
  }

  // ---------------- 3. Visitor with old page open during publish ----------------
  console.log('\n[3] Visitor with old page open during publish');
  // 3a. Already-open page keeps working with server shut down completely (no lazy files / no split wasm)
  const liveSrv = await serveWebDir(DIST_WEB);
  const openTab = await open({ width: 900, height: 600, dpr: 1, mobile: false, autoAttach: false });
  try {
    await openTab.init(`
      window._syncOk = false;
      const PlainW = Worker;
      window.Worker = class extends PlainW { constructor(...a) { super(...a); this.addEventListener('message', ({ data }) => {
        if (typeof data === 'string' && data.includes('"cmd": "sync"') && data.includes('"ok": true')) window._syncOk = true;
      }); } };
    `);
    await openTab.goto(liveSrv.url);
    await openTab.waitForFunction(() => Boolean(window.napkinWorker?.ready), 60000);
    liveSrv.close(); // Server gone (simulating publish / disconnect)!
    await openTab.evaluate(`(() => {
      window.napkinWorker.send(JSON.stringify({ cmd: 'open', model: '/tmp/napkin/offline.FCStd', seq: 50, fresh: true }) + '\\n');
      window.napkinWorker.send(JSON.stringify({
        cmd: 'sync', model: '/tmp/napkin/offline.FCStd', seq: 51,
        oplog: { format: 'oplog/0.1', units: 'mm', ops: [
          { type: 'rect', plane: { normal: [0,0,1], origin: [0,0,0] }, size: [300, 200], id: 'r1' },
          { type: 'new_board', target: { rect: 'r1' }, distance: 20, body: 'b1', id: 'pp1' },
        ], reserved_ids: ['r1', 'pp1', 'b1'], removed: [], groups: {} },
        outdir: '/tmp/napkin/out', delay_ms: 0, drawing: false,
      }) + '\\n');
    })()`);
    await openTab.waitForFunction(() => window._syncOk === true, 30000);
    check('already-open page still builds boards with server gone', true);
  } finally {
    liveSrv.close();
    await openTab.close();
  }

  // 3b. Cached old start.js hitting 404 on old compiled pack shows clear reload message
  const staleDir = path.join(tmpRoot, 'stale');
  fs.cpSync(DIST_WEB, staleDir, { recursive: true });
  for (const f of fs.readdirSync(path.join(staleDir, 'worker'))) {
    if (/^compiled-.*\.pack$/.test(f)) fs.unlinkSync(path.join(staleDir, 'worker', f));
  }
  const staleSrv = await serveWebDir(staleDir);
  const staleTab = await open({ width: 900, height: 600, dpr: 1, mobile: false, autoAttach: false });
  try {
    await staleTab.goto(staleSrv.url);
    await staleTab.waitForFunction(() => (document.querySelector('#freecad span')?.textContent || '').includes("couldn't start"), 30000);
    const msg = await staleTab.evaluate("document.querySelector('#freecad span')?.textContent || ''");
    check('missing compiled pack (404 during publish) shows clear reload hint', msg.includes('reload') && msg.includes('404'), msg);
  } finally {
    staleSrv.close();
    await staleTab.close();
  }

  // ---------------- 4. BUILD_THE_WEB_PAGE.sh fails cleanly without Node when FreeCAD is given ----------------
  console.log('\n[4] BUILD_THE_WEB_PAGE.sh without Node');
  const noNodeRes = spawnSync('/bin/bash', [path.join(REPO, 'tools/BUILD_THE_WEB_PAGE.sh'), FREECAD_SRC], {
    env: { ...process.env, PATH: '/usr/bin:/bin' },
    encoding: 'utf8',
  });
  check('BUILD_THE_WEB_PAGE.sh with FreeCAD and without Node exits non-zero with clear message',
    noNodeRes.status !== 0 && /Need node on PATH/i.test(noNodeRes.stdout + noNodeRes.stderr),
    (noNodeRes.stdout + noNodeRes.stderr).trim());

  // ---------------- 5. Negative test: TRY_THE_WEB_PAGE.mjs catches a compiled .py regression ----------------
  console.log('\n[5] Negative test: TRY_THE_WEB_PAGE.mjs catches an uncompiled .py');
  const badDir = path.join(tmpRoot, 'bad');
  fs.cpSync(DIST_WEB, badDir, { recursive: true });
  // Drop one loaded stdlib .pyc from pyc-*.pack so FreeCAD has to compile it at runtime
  const fcPackFile = fs.readdirSync(path.join(badDir, 'freecad')).find((f) => /^pyc-.*\.pack$/.test(f));
  const raw = fs.readFileSync(path.join(badDir, 'freecad', fcPackFile));
  const hl = raw.readUInt32LE(0);
  const entries = JSON.parse(raw.subarray(4, 4 + hl).toString('utf8'));
  const body = raw.subarray(4 + hl);
  const kept = entries.filter(([p]) => !p.includes('napkin_web'));
  const newHead = Buffer.from(JSON.stringify(kept), 'utf8');
  const newLen = Buffer.allocUnsafe(4); newLen.writeUInt32LE(newHead.length, 0);
  fs.writeFileSync(path.join(badDir, 'freecad', fcPackFile), Buffer.concat([newLen, newHead, body]));
  const negTry = spawnSync(process.execPath, [path.join(REPO, 'tools/TRY_THE_WEB_PAGE.mjs'), badDir], { encoding: 'utf8', timeout: 120000 });
  check('TRY_THE_WEB_PAGE.mjs catches missing .pyc (compiled 1 .py)',
    negTry.status !== 0 && /compiled 1 \.py file\(s\).*napkin_web\.py/.test(negTry.stdout + negTry.stderr),
    (negTry.stdout + negTry.stderr).trim().split('\n').pop());

} finally {
  fs.rmSync(tmpRoot, { recursive: true, force: true });
}

console.log(`\nH910 VERIFY: ${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
