// In medias res (js/medias.js, GENERAL_WORKFLOW.md): a generic capture of a lab's JS state for a part's save / restore.
// save(roots) walks the given objects and copies their state as structured-cloneable data: numbers, strings,
// typed arrays, arrays, plain objects, Maps / Sets, and class instances field by field; shared references stay shared
// (one memo per save). What skip(v, key) names is left out (skip gets null / undefined too: make it null-safe) and kept as the page has it on restore: Jolt objects (pass
// the Jolt module: makeCapture(skip, J)), three.js objects, functions (a function with getState / setState, the seeded random streams, is kept through them),
// networks and configuration. restore(data, roots) puts it back: class instances and the roots in place (same
// objects), plain objects and arrays as new copies; a field the page added since is removed.
const isThree = (v) => !!(v.isObject3D || v.isMaterial || v.isBufferGeometry || v.isTexture || v.isScene || v.isCamera);
const protos = new Map();  // class name -> prototype (an instance missing on restore is rebuilt from it)
// every class whose instances a part keeps registers itself here (its module, at load): after a reload an instance the
// page has not made yet (a hit event before the first hit) is rebuilt from its class, never as plain data without its
// methods; a class not registered and not seen in this page fails the restore loudly
export function registerClasses(...cls) { for (const c of cls) protos.set(c.name, c.prototype); }

// J: the Jolt module (its objects, J.WrapperObject's, are left out: their pointer field is not `ptr` in every build)
export function makeCapture(skip, J = null) {
  const isJolt = (v) => (J && J.WrapperObject && v instanceof J.WrapperObject) || typeof v.ptr === 'number';
  const left = (v, k) => isJolt(v) || isThree(v) || v instanceof DataView || v instanceof ArrayBuffer || (typeof Node !== 'undefined' && v instanceof Node) || skip(v, k);
  function save(v, k, memo) {
    if (typeof k === 'string' && skip(v, k)) return { __skip: 1 };  // a field named in skip, whatever it holds (absent too: the same data)
    if (v === null || v === undefined || (typeof v !== 'object' && typeof v !== 'function')) return v;
    if (typeof v === 'function') return typeof v.getState === 'function' ? { __fn: v.getState() } : { __skip: 1 };
    if (left(v, k)) return { __skip: 1 };
    if (memo.has(v)) return memo.get(v);
    if (ArrayBuffer.isView(v)) { const c = v.slice(); memo.set(v, c); return c; }
    if (Array.isArray(v)) { const out = []; memo.set(v, out); for (let i = 0; i < v.length; i++) out.push(save(v[i], i, memo)); return out; }
    if (v instanceof Map) { const out = { __map: [] }; memo.set(v, out); for (const [mk, x] of v) out.__map.push([mk, save(x, mk, memo)]); return out; }
    if (v instanceof Set) { const out = { __set: [] }; memo.set(v, out); for (const x of v) out.__set.push(save(x, null, memo)); return out; }
    const proto = Object.getPrototypeOf(v), out = { __f: {} };
    if (proto !== Object.prototype && proto !== null) { out.__c = proto.constructor.name; protos.set(out.__c, proto); }
    memo.set(v, out);
    for (const f of Object.keys(v)) out.__f[f] = save(v[f], f, memo);
    return out;
  }
  function load(d, live, memo, inPlace = false) {
    if (d === null || typeof d !== 'object') return d;
    if (memo.has(d)) return memo.get(d);
    if (d.__skip) return live;
    if (d.__fn !== undefined) { if (live && typeof live.setState === 'function') live.setState(d.__fn); return live; }
    if (ArrayBuffer.isView(d)) { const c = d.slice(); memo.set(d, c); return c; }
    if (Array.isArray(d)) { const out = []; memo.set(d, out); for (let i = 0; i < d.length; i++) out.push(load(d[i], Array.isArray(live) ? live[i] : undefined, memo)); return out; }
    if (d.__map) { const old = live instanceof Map ? new Map(live) : new Map(), out = live instanceof Map ? live : new Map(); memo.set(d, out); out.clear(); for (const [mk, x] of d.__map) out.set(mk, load(x, old.get(mk), memo)); return out; }
    if (d.__set) { const out = live instanceof Set ? live : new Set(); memo.set(d, out); out.clear(); for (const x of d.__set) out.add(load(x, undefined, memo)); return out; }
    const cls = d.__c, same = live && typeof live === 'object' && !Array.isArray(live) && (cls ? Object.getPrototypeOf(live).constructor.name === cls : inPlace);
    if (cls && !same && !protos.has(cls)) throw new Error(`in medias res: class ${cls} is not registered (registerClasses in its module)`);
    const t = same ? live : cls ? Object.create(protos.get(cls)) : {};
    memo.set(d, t);
    if (same) for (const f of Object.keys(t)) if (!(f in d.__f)) delete t[f];
    for (const f of Object.keys(d.__f)) t[f] = load(d.__f[f], live && typeof live === 'object' ? live[f] : undefined, memo);  // (a field left out keeps the page's)
    return t;
  }
  return {
    // roots: { name: object } -> data
    save(roots) { const memo = new Map(), out = {}; for (const [n, v] of Object.entries(roots)) out[n] = save(v, n, memo); return out; },
    // data, roots: { name: the live object (restored in place) or undefined }; returns { name: restored value }
    restore(data, roots = {}) { const memo = new Map(), out = {}; for (const n of Object.keys(data)) out[n] = load(data[n], roots[n], memo, true); return out; },
  };
}
