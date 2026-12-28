// Runs FreeCAD's web worker.js in Node and serves it on a TCP port with newline JSON, like serve.py, so desktop Godot can use it.
// Files the worker posts are written to the same absolute path on disk (the viewport reads meshes from there).
const fs = require('fs'), path = require('path'), net = require('net'), vm = require('vm');
const PORT = +process.argv[2] || 7999;
const here = path.join(__dirname, 'fc', 'worker.js');
let sock = null; const pending = [];
global.self = global;
const fixp = (p) => (typeof p === 'string' && p.startsWith('file://')) ? new URL(p).pathname : p;
const fsw = new Proxy(fs, { get: (t, k) => (typeof t[k] === 'function' && /^read|^exist|^stat|^open/.test(k)) ? (p, ...a) => t[k](fixp(p), ...a) : t[k] });
global.require = (m) => m === 'fs' ? fsw : require(m);
global.__filename = here; global.__dirname = path.dirname(here);
self.location = { href: 'file://' + here };
self.importScripts = (...urls) => { for (const u of urls) { const p = new URL(u).pathname; vm.runInThisContext(fs.readFileSync(p, 'utf8'), { filename: p }); } };
const realFetch = global.fetch;
global.fetch = async (u, o) => { const url = new URL(u); if (url.protocol !== 'file:') return realFetch(u, o);
  try { const b = fs.readFileSync(url.pathname); return { ok: true, status: 200, json: async () => JSON.parse(b.toString()), arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.length), text: async () => b.toString() }; }
  catch (e) { return { ok: false, status: 404 }; } };
self.postMessage = (data) => {
  if (typeof data === 'string') { if (sock) sock.write(data.endsWith('\n') ? data : data + '\n'); else pending.push(data); return; }
  if (data.path) { fs.mkdirSync(path.dirname(data.path), { recursive: true }); fs.writeFileSync(data.path, Buffer.from(data.bytes)); return; }
  console.log('[bridge]', JSON.stringify(data));
};
// Emscripten must take the web-worker path, not Node's: hide process for its environment checks only
vm.runInThisContext(fs.readFileSync(here, 'utf8'), { filename: here });
net.createServer((s) => {
  sock = s; let buf = '';
  for (const l of pending.splice(0)) s.write(l.endsWith('\n') ? l : l + '\n');
  s.on('data', (d) => { buf += d.toString(); let i; while ((i = buf.indexOf('\n')) >= 0) { const line = buf.slice(0, i + 1); buf = buf.slice(i + 1); if (line.trim()) self.onmessage({ data: line }); } });
  s.on('close', () => { if (sock === s) sock = null; });
  s.on('error', () => {});
}).listen(PORT, '127.0.0.1', () => console.log('[bridge] listening on', PORT));
