#!/usr/bin/env node
// measure.mjs <address> [name] [--levels] [--gl] [--play=25] [--dpr=3] [--shot=<png>]: what the tutorial costs in memory on a
// made-up phone (390 x 844 points, 3 pixels to a point, touch). The figure is the browser tab's own process: everything it has in
// real memory (VmRSS), and the most it ever had (VmHWM, kept by Linux, so no short peak is missed). An empty tab is about 90 MB of
// it. The graphics chip's share isn't in it (it's in another process): --gl counts that. The order: page opened, level 1 stands,
// a board pulled up by touch, Go, --play seconds of kittens, then with --levels each level opened in turn.
// Compare two builds only by this same script on the same machine: Playwright, for one, adds 30-50 MB of its own.
import fs from 'fs';
import { open, tree, cmd } from './tab.mjs';
const [url, name = 'page'] = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const has = (n) => process.argv.includes('--' + n), opt = (n, d) => (process.argv.find((a) => a.startsWith(`--${n}=`)) || `=${d}`).split('=')[1];
const tab = await open({ width: 390, height: 844, dpr: +opt('dpr', 3), mobile: true });
if (has('gl')) await tab.init(fs.readFileSync(new URL('./gl_memory.js', import.meta.url), 'utf8'));
await tab.waitForTimeout(700);
const memory = () => tree(tab.proc.pid).filter((p) => /--type=renderer/.test(cmd(p))).map((p) => { const s = fs.readFileSync(`/proc/${p}/status`, 'utf8'), mb = (k) => Math.round(s.match(new RegExp(k + ':\\s+(\\d+)'))[1] / 1024); return { now: mb('VmRSS'), peak: mb('VmHWM') }; }).sort((a, b) => b.now - a.now)[0];
const say = (when) => { const m = memory(); console.log(`${name}: ${when.padEnd(18)} ${m.now} MB, most so far ${m.peak} MB`); };
const game = (call) => tab.evaluate(`(() => { window.${call}; return JSON.parse(window.pipsOut); })()`);
say('empty tab');
const t0 = Date.now();
await tab.goto(url);
await tab.waitForFunction(() => typeof window.pipsState === 'function' && document.getElementById('loading').hidden);
const drawn = Date.now() - t0; say('game drawn');
const ready = async (level) => { for (let i = 0; i < 480; i++) { const s = await game('pipsState()'); if (s.level === level && s.ops >= 5) return; await tab.waitForTimeout(250); } throw new Error(`level ${level} never stood`); };
await ready(1); say('level 1 stands');
console.log(`${name}: drawn after ${(drawn / 1000).toFixed(1)} s, level 1 stands after ${((Date.now() - t0) / 1000).toFixed(1)} s`);
await tab.waitForTimeout(2500);
const p = await game('pipsScreen(1400, 700, 0)'), q = await game('pipsScreen(1400, 700, 50)');
await tab.touch('touchStart', [[p[0], p[1]]]); await tab.waitForTimeout(300);
for (let i = 1; i <= 10; i++) { await tab.touch('touchMove', [[p[0], p[1] + (q[1] - p[1]) * i / 10]]); await tab.waitForTimeout(60); }
await tab.touch('touchEnd', []); await tab.waitForTimeout(2500);
console.log(`${name}: board ${(await game('pipsState()')).ops >= 6 ? 'pulled' : 'NOT PULLED'}`);
await tab.evaluate('window.pipsGo()'); await tab.waitForTimeout(opt('play', 25) * 1000);
const rate = await tab.evaluate(() => new Promise((done) => { let n = 0; const t = performance.now(), step = () => { n++; const d = performance.now() - t; if (d > 4000) done((n * 1000 / d).toFixed(1)); else requestAnimationFrame(step); }; requestAnimationFrame(step); }));
say('level 1 played'); console.log(`${name}: ${rate} pictures a second (drawn without a graphics chip)`);
if (opt('shot', '')) await tab.shot(opt('shot', ''));
if (has('levels')) for (const n of [2, 3, 4, 5, 6, 7, 8, 1]) { await tab.evaluate(`window.pipsLevel(${n})`); await tab.waitForTimeout(6000); say(`level ${n}`); }
if (has('gl')) console.log(`${name}: graphics chip: ${(await tab.evaluate('glReport()')).split('\n')[0]}`);
const bad = tab.logs.filter((l) => /^error|^pageerror|SCRIPT ERROR/.test(l) && !/sample/.test(l));
console.log(`${name}: ${bad.length} errors in the page${bad.length ? '\n' + bad.slice(0, 5).join('\n') : ''}`);
console.log(`${name}: MOST ${memory().peak} MB`);
await tab.close(); process.exit(0);
