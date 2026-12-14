import fs from 'node:fs';
import zlib from 'node:zlib';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { MLP } from '../js/mlp.js';
const here = path.dirname(fileURLToPath(import.meta.url));
export function loadNode() {
  const d = path.join(here, '..', 'data');
  const c = JSON.parse(fs.readFileSync(path.join(d, 'contract.json')));
  const buf = (f) => { const b = fs.readFileSync(path.join(d, f)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
  return { contract: c, lower: new MLP(buf(c.lower_model.file), c.lower_model), upper: new MLP(buf(c.upper_model.file), c.upper_model) };
}
export function readDump(p) { const b = fs.readFileSync(p); return (p.endsWith('.gz') ? zlib.gunzipSync(b) : b).toString('utf8').trim().split('\n').map((l) => JSON.parse(l)); }
export function maxAbs(a, b) { let m = 0; for (let i = 0; i < a.length; i++) m = Math.max(m, Math.abs(a[i] - b[i])); return m; }
