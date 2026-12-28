// Pips at phone size with made-up touches (headless Chromium, 390x844 at 3x): pinch, two- and three-finger drags,
// then level 1 by tap, finger drag and the number pad; then landscape. Paths are this cloud computer's.
// Run: node probes/pips/phone_touch_test.mjs with the tutorial served at http://127.0.0.1:8091/napkin/tutorial/
import { chromium } from '/opt/node-tools/node_modules/playwright/index.mjs';
import sp from '@sparticuz/chromium';
import { execSync } from 'child_process';
const url = 'http://127.0.0.1:8091/napkin/tutorial/';
const dpr = Number(process.env.DPR || 3);
const b = await chromium.launch({ executablePath: '/tmp/chromium', args: [...sp.args, '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'], headless: true });
const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: dpr, isMobile: true, hasTouch: true });
const pg = await ctx.newPage();
const cdp = await ctx.newCDPSession(pg);
const logs = []; pg.on('console', m => logs.push(m.type() + ': ' + m.text())); pg.on('pageerror', e => logs.push('pageerror: ' + e.message));
let peak = 0;
const peaks = {}; const mem = () => { try { const out = execSync('ps -eo rss,args').toString().split('\n').filter(l => /chrom/i.test(l)); let tot = 0; for (const l of out) { const rss = Number(l.trim().split(/ +/)[0]) / 1024; tot += rss; const t = (l.match(/--type=([a-z-]+)/) || [0, 'browser'])[1]; peaks[t] = Math.max(peaks[t] || 0, rss); } peak = Math.max(peak, tot); } catch (e) {} };
const memT = setInterval(mem, 1000);
await pg.goto(url);
await pg.waitForFunction(() => typeof window.pipsState === 'function' && document.getElementById('loading').hidden, null, { timeout: 180000 });
const st = async () => pg.evaluate(() => { window.pipsState(); return JSON.parse(window.pipsOut); });
const scr = async (x, y, z) => pg.evaluate(([x, y, z]) => { window.pipsScreen(x, y, z); return JSON.parse(window.pipsOut); }, [x, y, z]);
const rect = async (n) => pg.evaluate((n) => { window.pipsRect(n); return JSON.parse(window.pipsOut); }, n);
for (let i = 0; i < 90; i++) { const s = await st(); if (s.level === 1 && s.ops >= 5) break; await pg.waitForTimeout(1000); }
await pg.evaluate(() => window.pipsHold(true));
await pg.waitForTimeout(2000);
const touch = async (type, pts) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: pts.map((p, i) => ({ x: p[0], y: p[1], id: i })) });
const tap = async (x, y) => { await touch('touchStart', [[x, y]]); await pg.waitForTimeout(80); await touch('touchEnd', []); await pg.waitForTimeout(250); };
const tapRect = async (n) => { const r = await rect(n); if (!r[2]) { console.log('no ' + n); console.log(logs.filter(l => /DBGT/.test(l)).slice(-30).join('\n')); process.exit(1); } await tap(r[0] + r[2] / 2, r[1] + r[3] / 2); };
const drag = async (from, to, n = 2, steps = 10) => {   // n fingers, spread 60 px apart horizontally
  const pts = (c) => Array.from({ length: n }, (_, i) => [c[0] + (i - (n - 1) / 2) * 60, c[1]]);
  await touch('touchStart', pts(from)); for (let s = 1; s <= steps; s++) { const t = s / steps; await touch('touchMove', pts([from[0] + (to[0] - from[0]) * t, from[1] + (to[1] - from[1]) * t])); await pg.waitForTimeout(30); } await touch('touchEnd', []); await pg.waitForTimeout(300); };
const pinch = async (c, s0, s1, steps = 10) => { await touch('touchStart', [[c[0] - s0, c[1]], [c[0] + s0, c[1]]]); for (let s = 1; s <= steps; s++) { const r = s0 + (s1 - s0) * s / steps; await touch('touchMove', [[c[0] - r, c[1]], [c[0] + r, c[1]]]); await pg.waitForTimeout(30); } await touch('touchEnd', []); await pg.waitForTimeout(300); };
let s0 = await st(); console.log('start', JSON.stringify(s0));
await pg.screenshot({ path: '/tmp/ph_portrait.png' });
// gestures
const c = [195, 420];
await pinch(c, 40, 120); let s1 = await st(); console.log('pinch out: dist', s0.cam[0].toFixed(3), '->', s1.cam[0].toFixed(3));
await pinch(c, 120, 40); let s2 = await st(); console.log('pinch in: dist', s1.cam[0].toFixed(3), '->', s2.cam[0].toFixed(3));
await drag([195, 420], [255, 470], 2); let s3 = await st(); console.log('2-finger drag: yaw', s2.cam[1].toFixed(3), '->', s3.cam[1].toFixed(3), 'pitch', s2.cam[2].toFixed(3), '->', s3.cam[2].toFixed(3), 'dist', s3.cam[0].toFixed(3));
await drag([195, 420], [255, 420], 3); let s4 = await st(); console.log('3-finger drag: target', s3.cam[3].toFixed(3), s3.cam[4].toFixed(3), '->', s4.cam[3].toFixed(3), s4.cam[4].toFixed(3), 'yaw', s4.cam[1].toFixed(3));
// put the view back as the level had it
await pg.evaluate(() => window.pipsLevel(1));
for (let i = 0; i < 60; i++) { const s = await st(); if (s.level === 1 && s.ops >= 5) break; await pg.waitForTimeout(1000); }
await pg.waitForTimeout(2500);
// a second finger landing mid-pull leaves no pull behind
let p = await scr(1400, 700, 0); console.log('rect at', p, 'tool', (await st()).tool);
await touch('touchStart', [[p[0], p[1]]]); await pg.waitForTimeout(400);
await touch('touchMove', [[p[0], p[1] - 20]]); await pg.waitForTimeout(300);
await touch('touchStart', [[p[0], p[1] - 20], [p[0] + 80, p[1]]]); await pg.waitForTimeout(100);
for (let i = 1; i <= 6; i++) { await touch('touchMove', [[p[0] - 5 * i, p[1] - 20], [p[0] + 80 + 10 * i, p[1]]]); await pg.waitForTimeout(40); }
await touch('touchEnd', []); await pg.waitForTimeout(1500);
let sm = await st(); console.log('second finger mid-pull: ops', sm.ops, '(5 = nothing made) dist', sm.cam[0].toFixed(3));
await pg.evaluate(() => window.pipsLevel(1));
for (let i = 0; i < 60; i++) { const s = await st(); if (s.level === 1 && s.ops >= 5) break; await pg.waitForTimeout(1000); }
await pg.waitForTimeout(2500);
// mid-action (after a tap on the face), a pinch whose second finger comes late must not finish the pull
p = await scr(1400, 700, 0);
await tap(p[0], p[1]); await pg.waitForTimeout(500);
let busy1 = await st();
await touch('touchStart', [[p[0], p[1] + 60]]); await pg.waitForTimeout(400);
await touch('touchStart', [[p[0], p[1] + 60], [p[0] + 90, p[1] + 60]]); await pg.waitForTimeout(100);
for (let i = 1; i <= 6; i++) { await touch('touchMove', [[p[0] - 6 * i, p[1] + 60], [p[0] + 90 + 6 * i, p[1] + 60]]); await pg.waitForTimeout(40); }
await touch('touchEnd', []); await pg.waitForTimeout(1500);
let sp1 = await st(); console.log('tap face, then late pinch: ops', busy1.ops, '->', sp1.ops, '(no new board expected)');
// then a one-finger drag up and lift finishes it where it lifts
let q1 = await scr(1400, 700, 50);
await touch('touchStart', [[p[0], p[1] + 40]]); await pg.waitForTimeout(300);
for (let i = 1; i <= 8; i++) { await touch('touchMove', [[p[0], p[1] + 40 + (q1[1] - p[1] - 40) * i / 8]]); await pg.waitForTimeout(60); }
await touch('touchEnd', []); await pg.waitForTimeout(2500);
let sp2 = await st(); console.log('then drag and lift: ops', sp2.ops, '(6 = the board is made)');
await pg.evaluate(() => window.pipsLevel(1));
for (let i = 0; i < 60; i++) { const s = await st(); if (s.level === 1 && s.ops >= 5) break; await pg.waitForTimeout(1000); }
await pg.waitForTimeout(2500);
// level 1 in one gesture: press on the rectangle, drag up off it, let go
p = await scr(1400, 700, 0);
let q = await scr(1400, 700, 50);
await touch('touchStart', [[p[0], p[1]]]); await pg.waitForTimeout(300);
for (let i = 1; i <= 10; i++) { await touch('touchMove', [[p[0], p[1] + (q[1] - p[1]) * i / 10]]); await pg.waitForTimeout(60); }
await pg.screenshot({ path: '/tmp/ph_pulling.png' });
await touch('touchEnd', []);
await pg.waitForTimeout(3000);
console.log('after press-drag-release', JSON.stringify(await st()));
await pg.evaluate(() => window.pipsHold(false)); await pg.evaluate(() => window.pipsGo());
await pg.waitForTimeout(8000);
await pg.screenshot({ path: '/tmp/ph_walking.png' });
let s; for (let i = 0; i < 300; i++) { s = await st(); if (s.ended) break; await pg.waitForTimeout(1000); }   // a 3x phone in software rendering runs the kittens slowly: about 2 minutes
console.log('L1', JSON.stringify(s));
await pg.setViewportSize({ width: 844, height: 390 }); await pg.waitForTimeout(2500); await pg.evaluate(() => window.pipsLevel(2)); await pg.waitForTimeout(6000); await tapRect('keys'); await pg.waitForTimeout(800);
await pg.screenshot({ path: '/tmp/ph_landscape.png' });
console.log('landscape', JSON.stringify(await st()));
console.log('peak chromium RSS MB', Math.round(peak), JSON.stringify(Object.fromEntries(Object.entries(peaks).map(([k, v]) => [k, Math.round(v)]))));
console.log(logs.filter(l => /DBGT/.test(l)).slice(0, 30).join('\n'));
console.log(logs.filter(l => /error|Error|SCRIPT/.test(l) && !/sample playback|start_sample/.test(l)).slice(0, 15).join('\n'));
clearInterval(memT);
await b.close();
