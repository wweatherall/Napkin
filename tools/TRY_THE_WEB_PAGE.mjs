// Opens the page in a hidden Chrome with an empty profile, draws a rectangle, pulls it into a box, and waits for FreeCAD's
// mesh of it. Then, when it has a tutorial/ folder, opens that, waits for the first level to stand (meshes and all), and
// checks that its sound worklet receives sliced chunks instead of whole-buffer views.
// Exit 0 when all of it comes, 1 with the reason when it doesn't.
//   node tools/TRY_THE_WEB_PAGE.mjs <dist/web or a link> [picture.png]
import fs from 'node:fs';
import path from 'node:path';
import { open } from '../web/lean/tab.mjs';
import { serveWebDir } from '../web/lean/measure.mjs';

const [what, picture] = process.argv.slice(2);
const LIMIT_S = 480, FREECAD_S = 150;      // a FreeCAD that takes longer than this to start is no use to a visitor
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let tab, srv;
const tutorial = !/^https?:/.test(what) && fs.existsSync(path.join(what, 'tutorial', 'index.html'));

async function end(why) {
  try { await tab?.close(); } catch {}
  try { srv?.close(); } catch {}
  console.log(why ? 'FAILED: ' + why : 'PASSED: the page drew a box and FreeCAD confirmed it' + (tutorial ? '; the tutorial\'s first level stands' : ''));
  process.exit(why ? 1 : 0);
}
setTimeout(() => end(`nothing after ${LIMIT_S} s`), LIMIT_S * 1000).unref();

let url = what;
if (!/^https?:/.test(what)) {
  srv = await serveWebDir(what);
  url = srv.url;
}

tab = await open({ width: 1500, height: 900, dpr: 1, mobile: false, autoAttach: false });
const ask = (js) => tab.evaluate(js).catch(() => undefined);
async function until(js, seconds, why) {
  for (let i = 0; i < seconds * 5; i++) { if (await ask(js)) return; await sleep(200); }
  await end(why + (tab.errors.length ? ' (' + tab.errors[0].slice(0, 300) + ')' : '') + `; the page says: ${await ask("document.body.innerText.trim().slice(0, 300)")}`);
}
const mouse = (type, x, y) => tab.send('Input.dispatchMouseEvent', {
  type, x, y, button: type === 'mouseMoved' ? 'none' : 'left',
  buttons: type === 'mousePressed' ? 1 : 0, clickCount: type === 'mouseMoved' ? 0 : 1,
});
async function click(x, y) {
  await mouse('mouseMoved', x - 6, y + 4); await sleep(200);
  await mouse('mouseMoved', x, y); await sleep(300);
  await mouse('mousePressed', x, y); await sleep(80);
  await mouse('mouseReleased', x, y); await sleep(500);
}

await tab.init(`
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
  };`);
await tab.goto(url);
await until("document.getElementById('loading')?.hidden", 60, 'Napkin never started');
await until('napkinWorker.ready', FREECAD_S, 'FreeCAD never got ready');
await sleep(2500);
await click(600, 560); await click(850, 640); await sleep(1500);       // a rectangle: the tool the window starts with
for (const type of ['keyDown', 'keyUp']) {
  await tab.send('Input.dispatchKeyEvent', {
    type, key: 'p', code: 'KeyP', text: type === 'keyDown' ? 'p' : undefined, windowsVirtualKeyCode: 80,
  });
}
await sleep(500);
await click(720, 610); await click(720, 480);
await until('heard.boxes > 0', 30, "FreeCAD's mesh of the box never came");
await sleep(1500);
if (picture) await tab.shot(picture);
if (tutorial && !tab.errors.length) {
  await tab.goto(url + 'tutorial/');
  await until("location.pathname.endsWith('/tutorial/') && document.getElementById('loading')?.hidden && window.pipsState", 90, 'The tutorial never started');
  await until("(pipsState(), JSON.parse(pipsOut).level === 1 && JSON.parse(pipsOut).ops >= 5 && heard.boxes > 0)", FREECAD_S, "The tutorial's first level never stood");
  await click(1480, 120);      // wake the page's AudioContext so the tutorial's sound worklet runs
  await until('heard.chunks > 0', 15, 'The tutorial sound worklet got no chunks');
  if (await ask('heard.bigChunks > 0')) await end('The tutorial sound worklet posted whole-buffer views instead of sliced chunks');
  await sleep(1500);
  if (picture) await tab.shot(picture.replace(/(\.png)?$/, '-tutorial.png'));
}
await end(tab.errors.length ? 'the page threw: ' + tab.errors[0].slice(0, 300) : '');
