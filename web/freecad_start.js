// The Web Worker's first lines (put beside FreeCAD's worker.js as freecad/start.js). FreeCAD is built without JSPI, but
// CPython's loader takes a path that needs it wherever the browser has it (Chrome): "resolveGlobalSymbol is not defined".
delete WebAssembly.promising;
delete WebAssembly.Suspending;
// Filled by web/lean/pack_freecad.cjs --compiled-only during tools/BUILD_THE_WEB_PAGE.sh:
//   { freecad: "pyc-<hash>.pack", worker: "compiled-<hash>.pack" }
// Both packs load eagerly in preRun (no lazy files) so FreeCAD boots with zero .py compilation and ready_made() in place.
const NAPKIN_PACKS = /*NAPKIN_PACKS*/null;
if (NAPKIN_PACKS) {
  const loadPack = async (url, M) => {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`couldn't load ${url.split("/").pop()} (${r.status}; if the page was just updated, reload)`);
    const buf = await r.arrayBuffer();
    const headLen = new DataView(buf, 0, 4).getUint32(0, true);
    const entries = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, headLen)));
    const body = new Uint8Array(buf, 4 + headLen);
    const FS = M.FS, dirs = new Set(["/"]);
    const mkdir = (d) => {
      if (dirs.has(d)) return;
      mkdir(d.slice(0, d.lastIndexOf("/")) || "/");
      try { FS.mkdir(d); } catch (e) { /* exists */ }
      dirs.add(d);
    };
    for (const [p, at, len] of entries) {
      const cut = p.lastIndexOf("/");
      mkdir(p.slice(0, cut) || "/");
      M.FS_createDataFile(p, null, body.subarray(at, at + len), true, true, true);
    }
  };
  const origImport = self.importScripts.bind(self);
  self.importScripts = (...urls) => {
    origImport(...urls);
    if (self.Module && !self.Module._napkinCompiled) {
      self.Module._napkinCompiled = true;
      self.importScripts = origImport;
      (self.Module.preRun = self.Module.preRun || []).push((M) => {
        M.ENV.NAPKIN_READY_MADE = "/napkin/ready.marshal";       // worker/op_contracts.py ready_made()
        M.addRunDependency("napkin-compiled");
        const fcUrl = M.locateFile(NAPKIN_PACKS.freecad);
        const wUrl = new URL("../worker/" + NAPKIN_PACKS.worker, self.location.href).href;
        Promise.all([loadPack(fcUrl, M), loadPack(wUrl, M)])
          .then(() => M.removeRunDependency("napkin-compiled"))
          .catch((e) => { self.postMessage({ error: String(e && e.message || e) }); throw e; });
      });
    }
  };
}
importScripts("worker.js");
