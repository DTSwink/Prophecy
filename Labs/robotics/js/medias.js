// In medias res (GENERAL_WORKFLOW.md): the whole lab's state at every live frame since the last reset, so a run can
// loop from an arbitrary frame F to the end frame N (the top bar's  F – N  entries) with the run's keys replayed.
// Work on F80-F90 without anything before F80 changing: a change of code acts from F's kept state on.
//
// Every piece of state that changes while the lab runs is a *part*: medias.part(name, save, restore, ready).
//   save()      -> structured-cloneable data (numbers, arrays, typed arrays, plain objects; no class instances,
//                  functions, three.js or Jolt objects): it is kept in memory every frame and in IndexedDB for F
//   restore(d)  puts it back (in place); d is what save() returned, possibly from before a reload (a field it lacks
//               keeps the page's own value)
//   ready()     (optional) false while the part cannot restore yet (a world still loading)
// State a lab adds and does not register is not restored: the loop then drifts from F on (each lab registers its own).
// Jolt worlds: joltSave / joltRestore (the engine's own StateRecorder, bit exact). Bodies created while the lab runs
// must exist with the same BodyID when restoring: create them with a chosen ID (createBodyWithID) and recreate them
// from the saved part before the world's joltRestore (js/sim.js does it for the cubes).
export const medias = {
  parts: [],
  // the lab's kept-frame format (a lab sets it, and changes it when a part's data changes): a frame kept by another
  // format, or lacking a part, is not restored (fits); restoring it would leave that part where the last pass left it
  version: null,
  part(name, save, restore, ready = () => true) { this.parts = this.parts.filter((p) => p.name !== name); this.parts.push({ name, save, restore, ready }); },
  save() { const s = { __v: this.version }; for (const p of this.parts) s[p.name] = p.save(); return s; },
  fits(s) { return !!s && (s.__v ?? null) === (this.version ?? null) && this.parts.every((p) => s[p.name] !== undefined); },
  restore(s) { for (const p of this.parts) if (s[p.name] !== undefined) p.restore(s[p.name]); },
  ready() { return this.parts.every((p) => p.ready()); },
};

// ---- Jolt: the physics system's state as bytes (bodies, constraints, contacts: everything the next step reads)
export function joltSave(J, system) {
  const parts = [], rec = new J.StateRecorderJS();
  rec.WriteBytes = (ptr, n) => { parts.push(J.HEAPU8.slice(ptr, ptr + n)); };
  rec.ReadBytes = () => {}; rec.IsEOF = () => false; rec.IsFailed = () => false;
  system.SaveState(rec, J.EStateRecorderState_All, null); J.destroy(rec);
  let len = 0; for (const p of parts) len += p.length;
  const out = new Uint8Array(len); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; }
  return out;
}
export function joltRestore(J, system, bytes) {
  let pos = 0, failed = false; const rec = new J.StateRecorderJS();
  rec.WriteBytes = () => {};
  rec.ReadBytes = (ptr, n) => { if (pos + n > bytes.length) { failed = true; return; } J.HEAPU8.set(bytes.subarray(pos, pos + n), ptr); pos += n; };
  rec.IsEOF = () => pos >= bytes.length; rec.IsFailed = () => failed;
  const ok = system.RestoreState(rec, null); J.destroy(rec);
  return ok && !failed;
}
// a body with a chosen ID (index; sequence 0), so a restore can recreate it under the same ID
export function createBodyWithID(J, bi, settings, index) {
  const body = bi.CreateBodyWithoutID(settings), id = new J.BodyID(index), ok = bi.AssignBodyID(body, id); J.destroy(id);
  if (!ok) { bi.DestroyBodyWithoutID(body); return null; }
  return body;
}
export const bodyIndex = (body) => body.GetID().GetIndex();

// ---- the frame F kept across reloads: IndexedDB (typed arrays as they are) and a copy in localStorage (the embedded
// page may not keep IndexedDB across reloads, localStorage it keeps: the options live there); either may fail
// (private window, blocked storage, quota): kept() reads IndexedDB, else the copy; keep() says what it managed
function db() {
  return new Promise((ok, fail) => {
    const r = indexedDB.open('minilab', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('kept');
    r.onsuccess = () => ok(r.result); r.onerror = () => fail(r.error);
  });
}
// JSON that gives back exactly what went in: typed arrays (base64), undefined, NaN / Infinity, -0
const TA = { Uint8Array, Int8Array, Uint16Array, Int16Array, Uint32Array, Int32Array, Float32Array, Float64Array, Uint8ClampedArray };
const b64 = (v) => { const a = new Uint8Array(v.buffer, v.byteOffset, v.byteLength); let x = ''; for (let i = 0; i < a.length; i += 0x8000) x += String.fromCharCode.apply(null, a.subarray(i, i + 0x8000)); return btoa(x); };
export function encodeKept(v) {
  return JSON.stringify(v, function (k, x) {
    const raw = this[k];  // (before toJSON)
    if (ArrayBuffer.isView(raw)) return { __ta: raw.constructor.name, b: b64(raw) };
    if (raw === undefined) return { __u: 1 };
    if (typeof raw === 'number' && (!Number.isFinite(raw) || Object.is(raw, -0))) return { __n: Object.is(raw, -0) ? '-0' : String(raw) };
    if (raw instanceof Map || raw instanceof Set) throw new Error('in medias res: a part saved a Map / Set (not plain data)');
    return x;
  });
}
export function decodeKept(text) {
  const fix = (v) => {
    if (Array.isArray(v)) { for (let i = 0; i < v.length; i++) v[i] = fix(v[i]); return v; }
    if (!v || typeof v !== 'object') return v;
    if (v.__ta && typeof v.b === 'string' && Object.keys(v).length === 2) { const s = atob(v.b), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return new TA[v.__ta](u.buffer); }
    if (v.__u === 1 && Object.keys(v).length === 1) return undefined;
    if (typeof v.__n === 'string' && Object.keys(v).length === 1) return v.__n === '-0' ? -0 : Number(v.__n);
    for (const k of Object.keys(v)) v[k] = fix(v[k]);
    return v;
  };
  return fix(JSON.parse(text));
}
const LS = (key) => 'minilab.kept.' + key;
export async function keep(key, value) {
  let idb = false, ls = false; value = { ...value, keptAt: Date.now() };  // (the newer of the two copies wins)
  try { const d = await db(); await new Promise((ok, fail) => { const t = d.transaction('kept', 'readwrite'); t.objectStore('kept').put(value, key); t.oncomplete = ok; t.onerror = () => fail(t.error); }); d.close(); idb = true; } catch (e) { /* blocked */ }
  try { localStorage.setItem(LS(key), encodeKept(value)); ls = true; } catch (e) { try { localStorage.removeItem(LS(key)); } catch (e2) { /* blocked */ } }
  return { idb, ls, ok: idb || ls };
}
export async function kept(key) {
  let a = null, b = null;
  try { const d = await db(); a = await new Promise((ok, fail) => { const r = d.transaction('kept').objectStore('kept').get(key); r.onsuccess = () => ok(r.result ?? null); r.onerror = () => fail(r.error); }); d.close(); } catch (e) { /* blocked */ }
  try { const t = localStorage.getItem(LS(key)); b = t ? decodeKept(t) : null; } catch (e) { /* blocked */ }
  return !a ? b : !b ? a : (b.keptAt || 0) > (a.keptAt || 0) ? b : a;
}
