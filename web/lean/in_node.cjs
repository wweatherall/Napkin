// Runs FreeCAD's web worker.js in Node (tests, and pack_freecad.cjs). start({folder, onMessage, before}) -> the Module.
const fs = require("fs"), path = require("path"), vm = require("vm");
exports.start = function ({ folder, onMessage, before }) {
  const here = path.join(path.resolve(folder), "freecad", "worker.js");
  const fixp = (p) => (typeof p === "string" && p.startsWith("file://")) ? new URL(p).pathname : p;
  const files = new Proxy(fs, { get: (t, k) => (typeof t[k] === "function" && /^read|^exist|^stat|^open/.test(k)) ? (p, ...a) => t[k](fixp(p), ...a) : t[k] });
  global.self = global;
  global.require = (m) => m === "fs" ? files : require(m);
  global.__filename = here; global.__dirname = path.dirname(here);
  self.location = { href: "file://" + here };
  self.importScripts = (...urls) => { for (const u of urls) { const p = new URL(u, self.location.href).pathname; vm.runInThisContext(fs.readFileSync(p, "utf8"), { filename: p }); } };
  global.fetch = async (u) => { try { const b = fs.readFileSync(new URL(u).pathname); return { ok: true, status: 200, json: async () => JSON.parse(b), arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.length) }; } catch (e) { return { ok: false, status: 404 }; } };
  global.XMLHttpRequest = class { open(m, u) { this.u = u; } send() { try { const b = fs.readFileSync(new URL(this.u).pathname); this.status = 200; this.response = b.buffer.slice(b.byteOffset, b.byteOffset + b.length); } catch (e) { this.status = 404; } } };
  self.postMessage = onMessage;
  const start = path.join(path.dirname(here), "start.js");
  global.napkinBefore = before || (() => {});
  const real = self.importScripts;
  self.importScripts = (...urls) => { for (const u of urls) { if (/worker\.js$/.test(u)) { const p = new URL(u, self.location.href).pathname; let s = fs.readFileSync(p, "utf8"); s = s.replace("importScripts(here + 'python.data.js'", "self.Module.arguments = self.Module.arguments || []; napkinBefore(self.Module); $&").replace("createFreeCAD(self.Module);", "$& self.napkinModule = M;"); vm.runInThisContext(s, { filename: p }); } else real(u); } };
  vm.runInThisContext(fs.readFileSync(start, "utf8"), { filename: start });
};
