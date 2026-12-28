// Loads the rarely used parts of a WebAssembly program only when one is first called (docs/web-preview.md, "Less memory").
// tools/wasmcold cuts index.wasm and FreeCADCmd.wasm: the functions the game was seen to use stay, with a stub for each of the
// others, and the others wait in <name>.cold-<n>.wasm. Nothing is removed. A stub calls load(n), which fetches that piece there
// and then (the program can't wait, so the request blocks) and puts its functions in the program's table. The static data
// waits in <name>.data: a browser keeps a program's bytes for as long as it runs, so what is only copied once doesn't belong there.
// What only start-up uses comes in pieces of its own, fetched with the program; drop() puts their stubs back once the
// program is up, and the browser frees them (a later call would fetch its piece again).
// The page sets napkinCold.base (say "../index") before the program starts; Emscripten's own loader needs no change.
self.napkinCold = { base: "", loaded: [], drop() {} };
(() => {
  const plain = WebAssembly.instantiate, streaming = WebAssembly.instantiateStreaming;
  const inPage = typeof document !== "undefined";
  function bytesNow(url) {
    for (let tries = 0; ; tries++) {
      try {
        const x = new XMLHttpRequest();
        x.open("GET", url, false);
        if (inPage) x.overrideMimeType("text/plain; charset=x-user-defined"); else x.responseType = "arraybuffer";    // a page may not ask for bytes in a blocking request
        x.send();
        if (x.status !== 200) throw new Error(url + ": " + x.status);
        if (!inPage) return x.response;
        const text = x.responseText, out = new Uint8Array(text.length);
        for (let i = 0; i < out.length; i++) out[i] = text.charCodeAt(i);
        return out;
      } catch (e) { if (tries >= 3) throw e; }
    }
  }
  napkinCold.bytesNow = bytesNow;
  async function start(make, imports) {
    const base = napkinCold.base;
    let main = null;
    const put = (piece) => new WebAssembly.Instance(piece, { ...imports, main });
    const load = (n) => { napkinCold.loaded.push(n); put(new WebAssembly.Module(bytesNow(`${base}.cold-${n}.wasm`))); };
    const get = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(url + ": " + r.status); return r.arrayBuffer(); });
    // <name>.data: how many pieces only start-up needs, how many stretches of data, each one's place and length, then the bytes
    const data = get(base + ".data").then(async (from) => ({ from, boot: await Promise.all(Array.from({ length: new DataView(from).getUint32(0, true) },
      (_, n) => get(`${base}.cold-${n}.wasm`).then((b) => WebAssembly.compile(b)))) }));
    data.catch(() => {});
    const made = await make({ ...imports, cold: { load } });
    main = (made.instance || made).exports;
    const { from, boot } = await data, count = new DataView(from).getUint32(4, true), at = new Uint32Array(from, 8, count * 2);
    const memory = new Uint8Array(main["cold.memory"].buffer);
    for (let i = 0, p = 8 + count * 8; i < count; p += at[i * 2 + 1], i++) memory.set(new Uint8Array(from, p, at[i * 2 + 1]), at[i * 2]);
    for (const piece of boot) put(piece);
    main["cold.booted"]();
    napkinCold.drop = () => { main["cold.drop"](); napkinCold.drop = () => {}; };      // only between the program's own turns: never from inside one
    return made;
  }
  WebAssembly.instantiateStreaming = (response, imports) => napkinCold.base
    ? start((all) => streaming.call(WebAssembly, response, all), imports) : streaming.call(WebAssembly, response, imports);
  WebAssembly.instantiate = (bytes, imports) => napkinCold.base && !(bytes instanceof WebAssembly.Module)
    ? start((all) => plain.call(WebAssembly, bytes, all), imports) : plain.call(WebAssembly, bytes, imports);
})();
