// Always-on history of NN steps: each entry is the agent snapshot (what the clip sent to Claude carries) plus the
// frames that were actually shown during that step; playback shows those, like a movie, and changes nothing.
export class Recorder {
  constructor(maxSeconds = 120, stepHz = 30) { this.max = Math.round(maxSeconds * stepHz); this.hz = stepHz; this.clear(); }
  clear() { this.items = []; this.dropped = 0; this.trimIn = null; this.trimOut = null; }
  push(snapshot, extra) {
    this.items.push({ s: snapshot, frames: [], ...extra });
    if (this.items.length > this.max) {
      this.items.shift(); this.dropped++;
      if (this.trimIn !== null) this.trimIn = Math.max(0, this.trimIn - 1);
      if (this.trimOut !== null) this.trimOut = Math.max(0, this.trimOut - 1);
    }
  }
  get length() { return this.items.length; }
  at(i) { return this.items[Math.max(0, Math.min(this.items.length - 1, i))]; }
  // clip start/end; until set they sit at the last 10 s. Setting one pins the other where it is (it no longer
  // follows), and a bound can't pass the other one, so each handle moves on its own.
  setIn(i) { const [, b] = this.range(); this.trimOut = b; this.trimIn = Math.max(0, Math.min(b, i)); return this.trimIn; }
  setOut(i) { const [a] = this.range(); this.trimIn = a; this.trimOut = Math.max(a, Math.min(this.items.length - 1, i)); return this.trimOut; }
  range() {
    const end = this.items.length - 1, b = this.trimOut ?? end, a = this.trimIn ?? Math.max(0, b - 10 * this.hz);
    return [Math.min(a, b), Math.max(a, b)];
  }
}

// Binary data file (NN weights, skins): the .bin itself, or where only text is served (the published claude.ai page)
// its base64 copy next to it (<name>.bin.b64.txt).
export async function fetchBin(url) {
  const r = await fetch(url);
  if (r.ok) return r.arrayBuffer();
  const t = await fetch(url + '.b64.txt');
  if (!t.ok) throw new Error(url + ' ' + r.status);
  const s = atob((await t.text()).trim()), b = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i);
  return b.buffer;
}
