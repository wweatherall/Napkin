#!/usr/bin/env node
// record_used.mjs <address of a --count page> <name> <suite|desk|phone> [suite's own arguments]: plays the game and notes which
// functions ran: used/<name>.json {page: {started, used}, freecad: {started, used}}. merge_used.py makes the splitter's lists.
//   suite  the game's own tests inside the page (needs an export with viewport/tests in it, see README.md)
//   desk   a desktop window: every key and toolbar button, typed sizes, undo, menus, panels
//   phone  a phone: the level 1 pull by touch, the number pad, all eight levels
import { open } from './tab.mjs'; import fs from 'fs'; import path from 'path';
const [url, name, kind, more = ''] = process.argv.slice(2), dir = path.join(path.dirname(new URL(import.meta.url).pathname), 'used');
const phone = kind === 'phone', t0 = Date.now(), limit = Number(process.env.LIMIT || 900) * 1000;
const pg = await open(phone ? { width: 390, height: 844, dpr: 3, mobile: true } : kind === 'desk' ? { width: 1000, height: 640 } : { width: 900, height: 640 });
let over = false; pg.on((m) => { if (m.method === 'Runtime.consoleAPICalled' && /PIPSTEST \d/.test(m.params.args[0]?.value || '')) over = true; });
await pg.goto(url + '?pips' + (kind === 'suite' ? '&args=--pipstest+--fast&' + more : ''));
let best = 0;
const save = async () => { const get = () => ({ started: napkinCold.started, used: napkinCold.used() }); let page, freecad; try { page = await pg.evaluate(get); freecad = await pg.workers()[0].evaluate(get); } catch (e) { return; }
  const n = page.used.length + page.started.length + freecad.used.length + freecad.started.length; if (n < best || !page.started.length) return; best = n; fs.writeFileSync(path.join(dir, name + '.json'), JSON.stringify({ page, freecad })); return [page.started.length, page.used.length, freecad.started.length, freecad.used.length]; };
let n; const state = () => pg.evaluate(() => { if (typeof window.pipsState !== 'function') return {}; window.pipsState(); return JSON.parse(window.pipsOut); }).catch(() => ({}));
const until = async (f, ms = 90000) => { const t = Date.now(); while (Date.now() - t < ms) { if (f(await state())) return true; await pg.waitForTimeout(300); } };
if (kind === 'suite') { while (!over && Date.now() - t0 < limit) { await pg.waitForTimeout(8000); n = await save() || n; } }
else {
  await until((s) => s.level === 1 && s.ops >= 5); await pg.waitForTimeout(3000);
  const spot = (x, y, z) => pg.evaluate(([x, y, z]) => { window.pipsScreen(x, y, z); return JSON.parse(window.pipsOut); }, [x, y, z]), typed = async (t) => { for (const c of t) await pg.key(c === '\n' ? 'Enter' : c); await pg.waitForTimeout(400); };
  if (phone) {
    const p = await spot(1400, 700, 0), q = await spot(1400, 700, 50); await pg.touch('touchStart', [[p[0], p[1]]]); await pg.waitForTimeout(300);
    for (let i = 1; i <= 10; i++) { await pg.touch('touchMove', [[p[0], p[1] + (q[1] - p[1]) * i / 10]]); await pg.waitForTimeout(60); } await pg.touch('touchEnd', []); await pg.waitForTimeout(2500);
    await pg.touch('touchStart', [[120, 400], [220, 400]]); for (let i = 0; i < 6; i++) { await pg.touch('touchMove', [[120 - 6 * i, 400], [220 + 6 * i, 410]]); await pg.waitForTimeout(40); } await pg.touch('touchEnd', []);
    await pg.evaluate(() => window.pipsGo()); await until((s) => s.ended, 200000); n = await save();
    for (let l = 2; l <= 8; l++) { await pg.evaluate((l) => window.pipsLevel(l), l); await pg.waitForTimeout(9000); n = await save() || n; }
    await pg.size(844, 390); await pg.waitForTimeout(4000);
  } else {
    await pg.evaluate(() => window.pipsHold(true));
    const click = async (x, y, z) => { const p = await spot(x, y, z); await pg.move(p[0], p[1]); await pg.waitForTimeout(100); await pg.click(p[0], p[1]); }, over_ = async (x, y, z) => { const p = await spot(x, y, z); await pg.move(p[0], p[1]); await pg.waitForTimeout(150); };
    await click(1400, 700, 0); await over_(1400, 700, 60); await typed('50\n'); await pg.waitForTimeout(1500); await pg.wheel(200); await pg.wheel(-200); console.log(name, 'ops', (await state()).ops); n = await save();
    for (const k of 'rcglatmqsfpbeovhdwkuiyxnzj') { await pg.key(k); await click(1400, 650, 50); await over_(1450, 720, 50); await click(1500, 800, 50); await typed('20\n'); await pg.key('Escape'); if (Date.now() - t0 > limit) break; }
    n = await save(); for (const [k, m] of [['z', 2], ['z', 2], ['z', 2], ['z', 2], ['z', 10], ['z', 10], ['a', 2]]) { await pg.key(k, m); await pg.waitForTimeout(500); }
    await pg.key('Escape'); for (let x = 20; x < 990 && Date.now() - t0 < limit; x += 38) { await pg.click(x, 22); await pg.waitForTimeout(250); await pg.key('Escape'); } n = await save();
    await click(1400, 650, 50); for (const x of [860, 60]) for (let y = 80; y < 600 && Date.now() - t0 < limit; y += 40) { await pg.click(x, y); await pg.waitForTimeout(150); } await pg.key('Escape');
    await pg.size(700, 900); await pg.waitForTimeout(1500); await pg.evaluate(() => window.pipsHold(false)); await pg.evaluate(() => window.pipsLevel(3)); await pg.waitForTimeout(20000);
  }
  n = await save() || n;
}
console.log(name, kind === 'suite' ? (over ? 'finished' : 'ran out of time') : 'done', 'functions, start-up then play: page', n?.slice(0, 2), 'FreeCAD', n?.slice(2), Math.round((Date.now() - t0) / 1000), 's');
console.log(pg.logs.filter((l) => /PIPSTEST|SCRIPT|FAIL/.test(l)).slice(0, 6).join('\n').slice(0, 900)); await pg.close();
