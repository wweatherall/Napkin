// Run with SUSPEND=1 to start the AudioContext stopped and refuse a resume() in touchstart, as Safari on an iPhone may.
// Does Pips make sound in a phone-like browser? Autoplay needs a gesture, as on an iPhone. Taps once, then listens.
import { chromium } from '/opt/node-tools/node_modules/playwright/index.mjs';
import sp from '@sparticuz/chromium';
const url = process.env.URL || 'http://127.0.0.1:8091/napkin/tutorial/';
const b = await chromium.launch({ executablePath: '/tmp/chromium', args: [...sp.args, '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=user-gesture-required'], headless: true });
const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
await ctx.addInitScript((suspend) => {
  window.__log = []; window.__rms = []; window.__starts = 0; window.__worklets = [];
  const Orig = window.AudioContext;
  class AC extends Orig {
    constructor(o) {
      super(o); const me = this; window.__ac = me;
      __log.push('new ' + me.state + ' @' + (performance.now() | 0)); if (suspend) { me.suspend(); __log.push('forced suspended, as an iPhone starts it'); }
      const or = me.resume.bind(me); me.resume = () => { __log.push('resume() called' + (window.event ? ' in ' + window.event.type : ' outside an event') + ' @' + (performance.now() | 0)); if (window.__ios && window.event && window.event.type === 'touchstart') { __log.push('refused, as Safari may'); return Promise.resolve(); } return or(); };
      const an = me.createAnalyser(); an.fftSize = 2048; me.__an = an; const buf = new Float32Array(2048);
      setInterval(() => { an.getFloatTimeDomainData(buf); let s = 0; for (const v of buf) s += v * v; __rms.push([performance.now() | 0, Math.sqrt(s / buf.length)]); }, 100);
      me.addEventListener('statechange', () => __log.push(me.state + ' @' + (performance.now() | 0)));
      const am = me.audioWorklet.addModule.bind(me.audioWorklet);
      me.audioWorklet.addModule = (u, ...a) => { __worklets.push(u); return am(u, ...a).then(r => { __log.push('worklet ok ' + u); return r; }, e => { __log.push('worklet FAIL ' + u + ' ' + e); throw e; }); };
    }
  }
  window.AudioContext = AC; window.webkitAudioContext = AC;
  const oc = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (d, ...a) { const r = oc.call(this, d, ...a); if (d instanceof AudioDestinationNode && this.context.__an && this !== this.context.__an) oc.call(this, this.context.__an); return r; };
  window.__suspend = suspend; window.__ios = suspend;
  const os = AudioBufferSourceNode.prototype.start; AudioBufferSourceNode.prototype.start = function (...a) { window.__starts++; return os.apply(this, a); };
}, !!process.env.SUSPEND);
const pg = await ctx.newPage();
const cdp = await ctx.newCDPSession(pg);
const logs = []; pg.on('console', m => logs.push(m.type() + ': ' + m.text())); pg.on('pageerror', e => logs.push('pageerror: ' + e.message));
const bad = []; pg.on('response', r => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
await pg.goto(url);
await pg.waitForFunction(() => typeof window.pipsState === 'function' && document.getElementById('loading').hidden, null, { timeout: 240000 });
const state = () => pg.evaluate(() => window.__ac ? window.__ac.state : 'none');
console.log('loaded; context', await state());
await pg.waitForTimeout(4000);
console.log('before any tap: context', await state(), 'sources started', await pg.evaluate(() => __starts));
const touch = (type, pts) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: pts.map((p, i) => ({ x: p[0], y: p[1], id: i })) });
await touch('touchStart', [[195, 160]]); await pg.waitForTimeout(80); await touch('touchEnd', []);
const tapAt = await pg.evaluate(() => performance.now() | 0);
await pg.waitForTimeout(1500);
console.log('after one tap: context', await state());
await pg.waitForTimeout(Number(process.env.LISTEN || 40000));
const out = await pg.evaluate((t) => ({ log: __log, worklets: __worklets, starts: __starts, before: Math.max(0, ...__rms.filter(x => x[0] < t).map(x => x[1])), after: Math.max(0, ...__rms.filter(x => x[0] > t).map(x => x[1])), loud: __rms.filter(x => x[0] > t && x[1] > 0.01).length }), tapAt);
console.log(JSON.stringify(out, null, 1));
console.log('http errors:', bad.join('\n') || 'none');
console.log(logs.filter(l => /audio|sample|worklet|error/i.test(l)).slice(0, 30).join('\n'));
await b.close();
