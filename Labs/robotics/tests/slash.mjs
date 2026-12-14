// lab/robotics Attack tab: the attack model step (js/slash.js) against the game's own startup parity check
// (InitializeSlashNNE: the contract's seed_input must reproduce startup_expected within 0.001).
//   node tests/slash.mjs
import fs from 'fs';
import { SlashModel } from '../js/slash.js';
const here = new URL('..', import.meta.url);
const c = JSON.parse(fs.readFileSync(new URL('data/attack/attack.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/attack/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const model = new SlashModel(c, buf('lower.bin'), buf('upper.bin'));
const t0 = performance.now(), out = model.run(Float64Array.from(c.seed_input)), ms = performance.now() - t0;
let err = 0, at = -1;
for (let i = 0; i < 437; i++) { const e = Math.abs(out[i] - c.startup_expected[i]); if (e > err) { err = e; at = i; } }
const groups = [['lower', 0, 41], ['upper', 41, 131], ['positions', 131, 206], ['rotations', 206, 431], ['latches/gates/pins', 431, 437]];
for (const [n, a, b] of groups) { let e = 0; for (let i = a; i < b; i++) e = Math.max(e, Math.abs(out[i] - c.startup_expected[i])); console.log(`  ${n}: max ${e.toExponential(2)}`); }
let t1 = performance.now(); for (let k = 0; k < 20; k++) model.run(Float64Array.from(c.seed_input)); const per = (performance.now() - t1) / 20;
console.log(`startup parity: max |error| ${err.toExponential(3)} at ${at} (the game requires < 1e-3); step ${per.toFixed(2)} ms (first ${ms.toFixed(1)} ms)`);
const ok = err < 1e-3;
console.log(ok ? 'PASS' : 'FAIL'); process.exit(ok ? 0 : 1);
