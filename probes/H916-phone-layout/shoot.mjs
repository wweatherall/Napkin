// Captures portrait (390x844) and landscape (844x390) pretend-phone screenshots of /napkin/ and /napkin/tutorial/.
//   node probes/H916-phone-layout/shoot.mjs <dist/web> <prefix>
import fs from 'node:fs';
import path from 'node:path';
import { open } from '../../web/lean/tab.mjs';
import { serveWebDir } from '../../web/lean/measure.mjs';

const [webDir, prefix] = process.argv.slice(2);
if (!webDir || !prefix) {
  console.error('Usage: node probes/H916-phone-layout/shoot.mjs <dist/web> <prefix>');
  process.exit(1);
}

const outDir = path.dirname(path.resolve(prefix));
fs.mkdirSync(outDir, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ask = (t, js) => t.evaluate(js).catch(() => undefined);
async function until(t, js, seconds, why) {
  for (let i = 0; i < seconds * 5; i++) {
    if (await ask(t, js)) return;
    await sleep(200);
  }
  throw new Error(why);
}

const srv = await serveWebDir(webDir);
const t = await open({ width: 390, height: 844, dpr: 3, mobile: true, autoAttach: false });
try {
  // 1. /napkin/ portrait & landscape
  await t.goto(srv.url);
  await until(t, "document.getElementById('loading')?.hidden", 60, 'Napkin never started');
  await until(t, 'napkinWorker.ready', 150, 'FreeCAD never got ready');
  await sleep(1500);
  await t.shot(`${prefix}-napkin-portrait.png`);
  console.log('saved', `${prefix}-napkin-portrait.png`);
  if (await ask(t, 'typeof window.napkinLayout === "function"')) {
    console.log('napkin portrait layout:', await ask(t, '(window.napkinLayout(), window.napkinOut)'));
  }

  await t.size(844, 390);
  await sleep(800);
  await t.shot(`${prefix}-napkin-landscape.png`);
  console.log('saved', `${prefix}-napkin-landscape.png`);
  if (await ask(t, 'typeof window.napkinLayout === "function"')) {
    console.log('napkin landscape layout:', await ask(t, '(window.napkinLayout(), window.napkinOut)'));
  }

  // 2. /napkin/tutorial/ portrait & landscape
  await t.size(390, 844);
  await t.goto(srv.url + 'tutorial/');
  await until(t, "location.pathname.endsWith('/tutorial/') && document.getElementById('loading')?.hidden && window.pipsState", 90, 'Tutorial never started');
  await until(t, "(pipsState(), JSON.parse(pipsOut).level === 1 && JSON.parse(pipsOut).ops >= 5 && JSON.parse(pipsOut).label === '0/4')", 150, 'Tutorial level 1 never stood');
  await sleep(1500);
  await t.shot(`${prefix}-tutorial-portrait.png`);
  console.log('saved', `${prefix}-tutorial-portrait.png`);
  console.log('tutorial portrait state:', await ask(t, '(pipsState(), pipsOut)'));
  if (await ask(t, 'typeof window.napkinLayout === "function"')) {
    console.log('tutorial portrait layout:', await ask(t, '(window.napkinLayout(), window.napkinOut)'));
  }

  await t.size(844, 390);
  await sleep(800);
  await t.shot(`${prefix}-tutorial-landscape.png`);
  console.log('saved', `${prefix}-tutorial-landscape.png`);
  console.log('tutorial landscape state:', await ask(t, '(pipsState(), pipsOut)'));
  if (await ask(t, 'typeof window.napkinLayout === "function"')) {
    console.log('tutorial landscape layout:', await ask(t, '(window.napkinLayout(), window.napkinOut)'));
  }
} finally {
  await t.close();
  srv.close();
}
