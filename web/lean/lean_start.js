// The Web Worker's first lines, for the tutorial with less memory: web/freecad_start.js, FreeCAD split by wasmcold (cold.js),
// and what only starting up needed let go once it's ready.
delete WebAssembly.promising;
delete WebAssembly.Suspending;
importScripts("../cold.js");
napkinCold.base = new URL("FreeCADCmd", self.location.href).href;
const collect = () => { for (let i = 0; i < 8; i++) new ArrayBuffer(1 << 24); };      // lean.js napkinCollect()
const post = self.postMessage.bind(self);
self.postMessage = (m, ...rest) => {
  post(m, ...rest);
  if (!m || !m.ready) return;
  setTimeout(() => { napkinCold.drop(); collect(); }, 0);
  setTimeout(() => napkinFiles.letGo(), 20000);        // the first board still reads a few modules from boot.pack
};
importScripts("worker.js");
const heard = self.onmessage;
self.onmessage = (e) => { if (String(e.data).includes('"open"')) setTimeout(collect, 2000); heard(e); };
