// Takes cold.js's place in a page whose programs are whole. In one made with --count it also reads which functions ran
// (wasmcold count): drop(), where the split page would let its start-up pieces go, keeps the marks so far as start-up's and clears them.
self.napkinCold = { base: "", loaded: [], started: [], used: () => [], drop() {} };
for (const k of ["instantiate", "instantiateStreaming"]) {
  const real = WebAssembly[k];
  WebAssembly[k] = (...a) => real.apply(WebAssembly, a).then((r) => {
    const marks = (r.instance || r).exports?.["cold.used"];
    if (marks) {
      napkinCold.used = () => { const l = []; new Uint8Array(marks.buffer).forEach((m, i) => { if (m) l.push(i); }); return l; };
      napkinCold.drop = () => { napkinCold.started = napkinCold.used(); new Uint8Array(marks.buffer).fill(0); napkinCold.drop = () => {}; };
    }
    return r;
  });
}
// the same as cold.js's
{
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
}
