// Opens the page in a hidden Chrome with an empty profile, draws a rectangle, pulls it into a box, and waits for FreeCAD's
// mesh of it. Then, when it has a tutorial/ folder, opens that and waits for the first level to stand, meshes and all.
// Exit 0 when all of it comes, 1 with the reason when it doesn't.
//   node tools/TRY_THE_WEB_PAGE.mjs <dist/web or a link> [picture.png]
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const [what, picture] = process.argv.slice(2);
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const LIMIT_S = 480, FREECAD_S = 150;      // a FreeCAD that takes longer than this to start is no use to a visitor
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'napkin-page-'));
let chrome, server;
const tutorial = !/^https?:/.test(what) && fs.existsSync(path.join(what, 'tutorial', 'index.html'));

async function end(why) {
  chrome?.kill('SIGKILL'); server?.close();
  await sleep(500);
  fs.rmSync(profile, { recursive: true, force: true });
  console.log(why ? 'FAILED: ' + why : 'PASSED: the page drew a box and FreeCAD confirmed it' + (tutorial ? '; the tutorial\'s first level stands' : ''));
  process.exit(why ? 1 : 0);
}
setTimeout(() => end(`nothing after ${LIMIT_S} s`), LIMIT_S * 1000);

let url = what;
if (!/^https?:/.test(what)) {
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json' };
  server = http.createServer((q, r) => {
    const name = path.normalize(decodeURIComponent(q.url.split('?')[0])), file = path.join(what, name.endsWith('/') ? name + 'index.html' : name);
    if (!fs.existsSync(file)) { r.statusCode = 404; r.end(); return; }
    r.setHeader('content-type', types[path.extname(file)] ?? 'application/octet-stream');
    fs.createReadStream(file).pipe(r);
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  url = `http://127.0.0.1:${server.address().port}/`;
}

chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + profile, '--no-first-run', '--window-size=1500,900',
  '--use-angle=metal', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const port = await new Promise((r) => { let said = ''; chrome.stderr.on('data', (d) => { said += d; const m = said.match(/ws:\/\/127\.0\.0\.1:(\d+)/); if (m) r(m[1]); }); });
const tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page');
const ws = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((r) => { ws.onopen = r; });
let id = 0;
const waiting = {}, thrown = [];
ws.onmessage = ({ data }) => {
  const m = JSON.parse(data);
  if (m.id) waiting[m.id]?.(m.result ?? {});
  else if (m.method === 'Runtime.exceptionThrown') thrown.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
};
const cdp = (method, params = {}) => new Promise((r) => { waiting[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ask = async (js) => (await cdp('Runtime.evaluate', { expression: js, returnByValue: true })).result?.value;
async function until(js, seconds, why) {
  for (let i = 0; i < seconds * 5; i++) { if (await ask(js)) return; await sleep(200); }
  await end(why + (thrown.length ? ' (' + thrown[0].slice(0, 300) + ')' : '') + `; the page says: ${await ask("document.body.innerText.trim().slice(0, 300)")}`);
}
const mouse = (type, x, y) => cdp('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: type === 'mouseMoved' ? 0 : 1 });
async function click(x, y) {
  await mouse('mouseMoved', x - 6, y + 4); await sleep(200);
  await mouse('mouseMoved', x, y); await sleep(300);
  await mouse('mousePressed', x, y); await sleep(80);
  await mouse('mouseReleased', x, y); await sleep(500);
}

await cdp('Runtime.enable'); await cdp('Page.enable');
await cdp('Page.addScriptToEvaluateOnNewDocument', { source: `
  window.heard = { meshes: 0, boxes: 0 };
  const Plain = Worker;
  window.Worker = class extends Plain { constructor(...a) { super(...a); this.addEventListener('message', ({ data }) => {
    if (data.path?.endsWith('.bin')) heard.meshes++;
    if (typeof data === 'string' && heard.meshes && JSON.parse(data).cmd === 'sync' && JSON.parse(data).ok) heard.boxes++; }); } };` });
await cdp('Page.navigate', { url });
await until("document.getElementById('loading')?.hidden", 60, 'Napkin never started');
await until('napkinWorker.ready', FREECAD_S, 'FreeCAD never got ready');
await sleep(2500);
await click(600, 560); await click(850, 640); await sleep(1500);       // a rectangle: the tool the window starts with
for (const type of ['keyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', { type, key: 'p', code: 'KeyP', text: type === 'keyDown' ? 'p' : undefined, windowsVirtualKeyCode: 80 });
await sleep(500);
await click(720, 610); await click(720, 480);
await until('heard.boxes > 0', 30, "FreeCAD's mesh of the box never came");
await sleep(1500);
if (picture) fs.writeFileSync(picture, Buffer.from((await cdp('Page.captureScreenshot')).data, 'base64'));
if (tutorial && !thrown.length) {
  await cdp('Page.navigate', { url: url + 'tutorial/' });
  await until("location.pathname.endsWith('/tutorial/') && document.getElementById('loading')?.hidden && window.pipsState", 90, 'The tutorial never started');
  await until("(pipsState(), JSON.parse(pipsOut).level === 1 && JSON.parse(pipsOut).ops >= 5 && heard.boxes > 0)", FREECAD_S, "The tutorial's first level never stood");
  await sleep(1500);
  if (picture) fs.writeFileSync(picture.replace(/(\.png)?$/, '-tutorial.png'), Buffer.from((await cdp('Page.captureScreenshot')).data, 'base64'));
}
await end(thrown.length ? 'the page threw: ' + thrown[0].slice(0, 300) : '');
