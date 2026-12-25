// The page's end of viewport/links/js_link.gd: passes lines between Godot and the Web Worker that runs FreeCAD.
//
// To the Web Worker:    postMessage("<one JSON request>\n")
// From the Web Worker:  postMessage({ready: true})            once, when it can take requests
//                       postMessage({path, bytes}, [bytes])   each new file in outdir, before the reply that names it
//                       postMessage("<one JSON reply>\n")
window.napkinWorker = {
  ready: false,
  worker: null,
  early: [],
  deliver: null,
  start(url) {
    this.worker = new Worker(url);
    this.worker.onmessage = ({ data }) => {
      if (data.ready) { this.ready = true; return; }
      const args = typeof data === "string" ? [data.trimEnd()] : [data.path, data.bytes];
      if (this.deliver) this.deliver(...args); else this.early.push(args);
    };
  },
  listen(callback) {
    this.deliver = callback;
    for (const args of this.early.splice(0)) callback(...args);
  },
  send(line) { this.worker.postMessage(line); },
};
