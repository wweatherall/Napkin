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
  setTimeout(() => { napkinCollect(); setTimeout(() => { startFreeCAD(); napkinWorker.worker.addEventListener("message", ({ data }) => { if (data.lost) napkinLost(); }); }, 100); }, 50);
  const send = napkinWorker.send;                     // each level opens a fresh model: a good moment to clear up after the last one
  napkinWorker.send = function (line) { if (line.includes('"open"')) setTimeout(napkinCollect, 2000); return send.call(this, line); };
  setTimeout(() => { for (const letGo of napkinPacks) letGo(); }, 15000);
}, 300);
// bytes_now.js calls this when a part of the program can't be fetched: without it the game stands still for no visible reason.
self.napkinLost = () => {
  document.getElementById("bar").hidden = true;
  document.getElementById("says").innerHTML = 'The connection dropped. <a href="">Load the page again</a> to go on.';
  document.getElementById("loading").hidden = false;
};
// The woods' pictures (2.5 MB) are in the file list from the start and fetched when the paint tool first opens one. Godot's own
// loader hands copyToFS() to this (make_lean_tutorial.py).
// The game's own pack (index.pck) is read while starting and little after (a coat nobody has worn yet, a sound): it goes too, and later
// reads fetch the quarter megabyte they're in, a file of its own (index.pck.0, .1, ...). napkinKeep names the few that hold the
// coats: they stay (2 MB), so playing on needs no connection.
self.napkinPacks = [];
self.napkinPutFile = (FS, path, what) => {
  FS.writeFile(path, new Uint8Array(what.later ? 0 : what));
  const node = FS.lookupPath(path).node, url = what.later || path.split("/").pop(), size = what.later ? what.size : what.byteLength;
  const plain = (value) => Object.defineProperty(node, "contents", { value, writable: true, configurable: true, enumerable: true });
  const later = () => {
    let bytes = null;
    node.usedBytes = size;
    Object.defineProperty(node, "contents", { configurable: true, enumerable: true, set: plain,
      get() { if (!bytes) { napkinCold.loaded.push(url); bytes = napkinBytesNow(url); setTimeout(() => { bytes = null; }, 5000); } return bytes; } });
  };
  const inStretches = () => {
    const STRETCH = 1 << 18;          // make_lean_tutorial.py cuts the same
    const all = node.contents, kept = new Map(napkinKeep.map((n) => [n, all.slice(n * STRETCH, (n + 1) * STRETCH)]));
    let at = -1, bytes = null;
    later();
    node.stream_ops = { ...node.stream_ops, read(stream, buffer, offset, length, position) {
      const from = Math.floor(position / STRETCH) * STRETCH, some = Math.min(length, size - position, from + STRETCH - position);
      if (some <= 0) return 0;
      if (at !== from && kept.has(from / STRETCH)) { bytes = kept.get(from / STRETCH); at = from; }
      if (at !== from) { const part = `${url}.${from / STRETCH}`; napkinCold.loaded.push(part); bytes = napkinBytesNow(part); at = from; }
      buffer.set(bytes.subarray(position - from, position - from + some), offset);
      return some + (some < length ? this.read(stream, buffer, offset + some, length - some, position + some) : 0);
    } };
  };
  if (what.later) later(); else if (path.endsWith(".pck")) napkinPacks.push(inStretches);
};
