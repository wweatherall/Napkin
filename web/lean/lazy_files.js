// FreeCAD's files in the page (docs/web-preview.md, "Less memory"), in place of python.data.js. Every file shows in the folder
// lists, but its bytes come from a pack that is fetched only when one of its files is first read, and let go a few
// seconds later. boot.pack holds what starting up reads, Python's modules already compiled; pack_freecad.cjs makes it.
self.napkinFiles = { letGo() {}, ...self.napkinFiles };
{
  const at = new URL("./", self.location.href).href, M = self.Module, HOLD = 3000;      // ms an asked-for pack stays
  const bytesNow = (url) => {
    for (let tries = 0; ; tries++) {
      try {
        const x = new XMLHttpRequest(); x.open("GET", url, false); x.responseType = "arraybuffer"; x.send();
        if (x.status !== 200) throw new Error(url + ": " + x.status);
        return new Uint8Array(x.response);
      } catch (e) { if (tries >= 3) throw e; }
    }
  };
  (M.preRun = [].concat(M.preRun || [])).push(async () => {
    M.addRunDependency("napkin files");
    try {
      const get = async (name) => { const r = await fetch(M.locateFile(name)); if (!r.ok) throw new Error(name + ": " + r.status); return r; };
      const [index, boot] = await Promise.all([get("files.json").then((r) => r.json()), get("boot.pack").then((r) => r.arrayBuffer())]);
      M.ENV.NAPKIN_READY_MADE = "/napkin/ready.marshal";       // worker/op_contracts.py ready_made()
      const FS = M.FS, made = new Set(["/"]);
      const folder = (path) => { if (made.has(path)) return; const up = path.slice(0, path.lastIndexOf("/")) || "/"; folder(up); try { FS.mkdir(path); } catch (e) { /* there */ } made.add(path); };
      for (const [name, files] of Object.entries(index)) {
        const url = name.startsWith("../") ? new URL(name, at).href : M.locateFile(name);
        const pack = { bytes: name === "boot.pack" ? new Uint8Array(boot) : null };
        const bytes = () => { if (!pack.bytes) { pack.bytes = bytesNow(url); setTimeout(() => { pack.bytes = null; }, HOLD); } return pack.bytes; };
        if (name === "boot.pack") napkinFiles.letGo = () => { pack.bytes = null; };
        for (const [path, start, size] of files) {
          const cut = path.lastIndexOf("/"); folder(path.slice(0, cut) || "/");
          const node = FS.createFile(path.slice(0, cut) || "/", path.slice(cut + 1), {}, true, true);
          node.usedBytes = size;
          Object.defineProperty(node, "contents", { configurable: true, enumerable: true, get: () => { napkinFiles.read?.(path); return bytes().subarray(start, start + size); },
            set(v) { Object.defineProperty(node, "contents", { value: v, writable: true, configurable: true, enumerable: true }); } });
        }
      }
    } catch (e) { self.postMessage({ error: String(e && e.message || e) }); throw e; }
    M.removeRunDependency("napkin files");
  });
}
