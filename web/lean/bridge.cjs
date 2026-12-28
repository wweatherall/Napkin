#!/usr/bin/env node
// bridge.cjs <port> <the lean tutorial's folder>: that folder's own FreeCAD, split and packed as the page has it, on a TCP
// port for desktop Godot (`-- --pips --pipstest --port=<port>`). Start a fresh one per run: its files outlive the run.
const fs = require("fs"), path = require("path"), net = require("net");
const port = +process.argv[2], folder = process.argv[3];
let sock = null; const waiting = [];
require("./in_node.cjs").start({ folder, onMessage(data) {
  if (typeof data === "string") { const line = data.endsWith("\n") ? data : data + "\n"; if (sock) sock.write(line); else waiting.push(line); return; }
  if (data.path) { fs.mkdirSync(path.dirname(data.path), { recursive: true }); fs.writeFileSync(data.path, Buffer.from(data.bytes)); return; }
  console.log("[bridge]", JSON.stringify(data), "pieces so far:", self.napkinCold.loaded.join(",") || "none");
} });
process.on("SIGTERM", () => { console.log("[bridge] pieces fetched:", self.napkinCold.loaded.join(",") || "none"); process.exit(0); });
net.createServer((s) => {
  sock = s; let text = "";
  for (const line of waiting.splice(0)) s.write(line);
  s.on("data", (d) => { text += d; let i; while ((i = text.indexOf("\n")) >= 0) { const line = text.slice(0, i + 1); text = text.slice(i + 1); if (line.trim()) self.onmessage({ data: line }); } });
  s.on("close", () => { if (sock === s) sock = null; });
  s.on("error", () => {});
}).listen(port, "127.0.0.1", () => console.log("[bridge] listening on", port));
