// A file's bytes, waited for: the program is in the middle of something and can't come back for them. Tried four times over
// two seconds; if the connection is really gone the program can't go on, so the page says so.
self.napkinBytesNow = (url) => {
  const page = typeof document !== "undefined";
  for (let tries = 0; ; tries++) {
    try {
      const x = new XMLHttpRequest();
      x.open("GET", url, false);
      if (page) x.overrideMimeType("text/plain; charset=x-user-defined"); else x.responseType = "arraybuffer";    // a page may not ask for bytes in a blocking request
      x.send();
      if (x.status !== 200) throw new Error(url + ": " + x.status);
      if (!page) return new Uint8Array(x.response);
      const text = x.responseText, out = new Uint8Array(text.length);
      for (let i = 0; i < out.length; i++) out[i] = text.charCodeAt(i);
      return out;
    } catch (e) {
      if (tries >= 3) { if (page) napkinLost(); else self.postMessage({ lost: url }); throw e; }
      for (const until = Date.now() + 350 * (tries + 1); Date.now() < until;);
    }
  }
};
