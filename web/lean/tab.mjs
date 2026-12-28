// A browser tab driven over the bare DevTools protocol with only what the test needs switched on. Playwright's Network
// recording keeps a copy of every download in the tab, which counts as the game's memory but isn't.
import sp from '/opt/node-tools/node_modules/@sparticuz/chromium/build/index.js'; import { spawn } from 'child_process'; import fs from 'fs'; import os from 'os'; import path from 'path';
export async function open({ width, height, dpr = 1, mobile = false, flags = [] }) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cdp-'));
  const args = [...sp.args.map(a => a.replace(/'/g, '')), '--enable-unsafe-swiftshader', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding', '--disable-dev-shm-usage', '--mute-audio', '--remote-debugging-port=0', '--user-data-dir=' + dir, ...flags, 'about:blank'];
  const proc = spawn(await sp.executablePath(), args, { stdio: 'ignore' });
  process.on('exit', () => proc.kill('SIGKILL')); for (const s of ['SIGTERM', 'SIGINT', 'SIGHUP']) process.on(s, () => process.exit(1));
  const pf = path.join(dir, 'DevToolsActivePort'); for (let i = 0; i < 200 && !fs.existsSync(pf); i++) await new Promise(r => setTimeout(r, 50));
  await new Promise(r => setTimeout(r, 200)); const port = fs.readFileSync(pf, 'utf8').split('\n')[0];
  let t; for (let i = 0; i < 50 && !t; i++) { t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === 'page'); if (!t) await new Promise(r => setTimeout(r, 100)); }
  const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let id = 0; const wait = new Map(), on = []; const workers = [];
  ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { const w = wait.get(m.id); wait.delete(m.id); if (!w) return; m.error ? w[1](new Error(m.error.message)) : w[0](m.result); } else for (const f of on) f(m); };
  ws.onclose = () => { for (const w of wait.values()) w[1](new Error('the tab closed')); };
  const send = (method, params = {}, sessionId) => new Promise((ok, no) => { const i = ++id; wait.set(i, [ok, no]); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
  const logs = [];
  on.push(m => { if (m.method === 'Runtime.consoleAPICalled') logs.push(m.params.type + ': ' + m.params.args.map(a => a.value ?? a.description ?? '').join(' ')); if (m.method === 'Runtime.exceptionThrown') logs.push('pageerror: ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text)); if (m.method === 'Target.attachedToTarget' && m.params.targetInfo.type === 'worker') workers.push(m.params.sessionId); });
  await send('Page.enable'); await send('Runtime.enable'); await send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true });
  const size = (w, h) => send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile });
  await size(width, height); if (mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  const evalIn = async (session, f, arg) => { const expression = typeof f === 'function' ? `(${f})(${arg === undefined ? '' : JSON.stringify(arg)})` : f; const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, session); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const pause = (ms) => new Promise(r => setTimeout(r, ms));
  const pg = {
    proc, logs, send, size, dir, on: (f) => on.push(f), gcWorkers: async () => { for (const w of workers) await send('HeapProfiler.collectGarbage', {}, w); }, workers: () => workers.map(s => ({ evaluate: (f, a) => evalIn(s, f, a) })), evaluate: (f, a) => evalIn(undefined, f, a), waitForTimeout: pause,
    init: (source) => send('Page.addScriptToEvaluateOnNewDocument', { source }), goto: (url) => send('Page.navigate', { url }),
    async waitForFunction(f, ms = 180000) { const t0 = Date.now(); while (Date.now() - t0 < ms) { try { if (await evalIn(undefined, f)) return; } catch (e) {} await pause(100); } throw new Error('waited too long for ' + f); },
    async shot(file) { fs.writeFileSync(file, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64')); },
    touch: (type, pts) => send('Input.dispatchTouchEvent', { type, touchPoints: pts.map((p, i) => ({ x: p[0], y: p[1], id: i })) }),
    async move(x, y) { pg.at = [x, y]; await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, buttons: pg.held ? 1 : 0 }); },
    async click(x, y) { await pg.move(x, y); await pause(60); await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 }); await pause(60); await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 }); await pause(120); },
    wheel: (dy) => send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: pg.at[0], y: pg.at[1], deltaX: 0, deltaY: dy }),
    async key(k, modifiers = 0) { const named = { Enter: 13, Escape: 27, Tab: 9, Delete: 46, Backspace: 8, ' ': 32 }; const code = named[k] || k.toUpperCase().charCodeAt(0), c = named[k] ? (k === ' ' ? 'Space' : k) : /[a-z]/i.test(k) ? 'Key' + k.toUpperCase() : /\d/.test(k) ? 'Digit' + k : { ',': 'Comma', '-': 'Minus', '/': 'Slash', '.': 'Period' }[k] || ''; const e = { key: k, code: c, windowsVirtualKeyCode: code, modifiers }; await send('Input.dispatchKeyEvent', { type: 'keyDown', ...e, ...(k.length === 1 && !modifiers ? { text: k } : {}) }); await pause(30); await send('Input.dispatchKeyEvent', { type: 'keyUp', ...e }); await pause(40); },
    async close() { try { ws.close(); } catch (e) {} proc.kill('SIGKILL'); await pause(200); fs.rmSync(dir, { recursive: true, force: true }); },
  };
  return pg;
}
export const kids = (pid) => { try { return fs.readdirSync(`/proc/${pid}/task`).flatMap(t => fs.readFileSync(`/proc/${pid}/task/${t}/children`, 'utf8').trim().split(' ').filter(Boolean).map(Number)); } catch (e) { return []; } };
export const tree = (pid) => [pid, ...kids(pid).flatMap(tree)];
export const cmd = (pid) => { try { return fs.readFileSync(`/proc/${pid}/cmdline`, 'utf8').replace(/\0/g, ' '); } catch (e) { return ''; } };
