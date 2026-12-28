// The page's side of the tutorial's smaller memory (docs/web-preview.md, "Less memory"). Loaded before Godot's index.js.
// A phone with three pixels to a point draws the game at two: each picture takes 5 MB in place of 11, and there are about nine
// of them with the edges smoothed. At arm's length the difference is hard to see.
if (matchMedia("(pointer: coarse)").matches && devicePixelRatio > 2) Object.defineProperty(window, "devicePixelRatio", { get: () => 2, configurable: true });
napkinCold.base = "index";
// The browser frees the start-up pieces when it next collects garbage, which a game that makes no garbage of its own puts off.
// Asking for memory and leaving it untouched makes it look sooner, and costs none.
self.napkinCollect = () => { for (let i = 0; i < 8; i++) new ArrayBuffer(1 << 24); };
// FreeCAD starts when Godot has let its start-up pieces go, so the two don't peak together.
self.napkinStarted = (startFreeCAD) => setTimeout(() => {
  napkinCold.drop();
  setTimeout(() => { napkinCollect(); setTimeout(startFreeCAD, 100); }, 50);
  const send = napkinWorker.send;                     // each level opens a fresh model: a good moment to clear up after the last one
  napkinWorker.send = function (line) { if (line.includes('"open"')) setTimeout(napkinCollect, 2000); return send.call(this, line); };
  setTimeout(() => { for (const letGo of napkinPacks) letGo(); }, 15000);
}, 300);
// The woods' pictures (2.5 MB) are in the file list from the start and fetched when the paint tool first opens one. Godot's own
// loader hands copyToFS() to this (make_lean_tutorial.py).
// The game's own pack (index.pck) is read while starting and hardly after: it goes too, and is fetched again if it's asked for.
self.napkinPacks = [];
self.napkinPutFile = (FS, path, what) => {
  FS.writeFile(path, new Uint8Array(what.later ? 0 : what));
  const node = FS.lookupPath(path).node, url = what.later || path.split("/").pop(), size = what.later ? what.size : what.byteLength;
  const plain = (value) => Object.defineProperty(node, "contents", { value, writable: true, configurable: true, enumerable: true });
  const later = (hold) => {
    let bytes = null;
    node.usedBytes = size;
    Object.defineProperty(node, "contents", { configurable: true, enumerable: true, set: plain,
      get() { if (!bytes) { napkinCold.loaded.push(url); bytes = napkinCold.bytesNow(url); if (hold) setTimeout(() => { bytes = null; }, hold); } return bytes; } });
  };
  if (what.later) later(0); else if (path.endsWith(".pck")) napkinPacks.push(() => later(5000));
};
