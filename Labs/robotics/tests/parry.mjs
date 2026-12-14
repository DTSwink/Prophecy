// The parry port (js/parry.js) against the game's references:
//  - the network: the JS MLP vs ONNX Runtime on the exported checkpoint (data/defense/parry.json parity set);
//  - the recurrence: Saved/DefenseIntegration/Models/parry_recurrence_reference.json (tests/fixtures), the original
//    trainer's three-step parry from two primers: every network input (258), and with the reference network output
//    fed back, every decoded bone and the next recurrent upper state (the fixture's network is an older checkpoint,
//    so its expected deltas stand in for the network here; it predates the exact-forearm contract);
//  - the exact-forearm clamp (the checkpoint's contract): the 12 parry trainer cases of the Oct 6 install's
//    validation.json (tests/fixtures/parry_forearms.json).
import fs from 'fs';
import { ParryModel, ParryState, Geometry, newContext, readRoot12 } from '../js/parry.js';
const here = decodeURIComponent(new URL('.', import.meta.url).pathname).replace(/^\/([A-Za-z]:)/, '$1'), root = here + '../';  // (Windows: no leading slash before the drive)
const c = JSON.parse(fs.readFileSync(root + 'data/defense/parry.json'));
const b = fs.readFileSync(root + 'data/defense/parry.bin');
const model = new ParryModel(c, b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
let worst = 0, ok = true;
const check = (name, got, want, tol) => {
  let e = 0; for (let i = 0; i < want.length; i++) e = Math.max(e, Math.abs(got[i] - want[i]));
  const pass = e <= tol; ok = ok && pass; console.log(`${pass ? 'ok  ' : 'FAIL'} ${name.padEnd(34)} max |err| ${e.toExponential(2)} (tol ${tol})`); return e;
};
c.parity.inputs.forEach((x, i) => check(`network sample ${i}`, Array.from(model.net.run(Float64Array.from(x))), c.parity.outputs[i], 2e-5));
const R = JSON.parse(fs.readFileSync(here + 'fixtures/parry_recurrence.json'));
for (const exact of [false]) {
  const st = new ParryState(), p = R.primers;
  st.initialize(p.lower[0], p.upper[0], p.roots[0], p.lower[1], p.upper[1], p.roots[1], p.baseline1);
  const rows9 = (a, o) => [[a[o], a[o + 1], a[o + 2]], [a[o + 3], a[o + 4], a[o + 5]], [a[o + 6], a[o + 7], a[o + 8]]];
  let errs = [];
  for (const f of R.frames) {
    const ctx = newContext(); ctx.pelvis = f.pelvis.map((v) => Float64Array.from(v)); ctx.collider = f.collider.map((v) => Float64Array.from(v));
    ctx.event = f.event; ctx.target = R.target; ctx.controls = Float64Array.from(R.attack_type);
    const root = readRoot12(f.root), input = new Float64Array(258);
    if (!st.prepare(f.lower, f.baseline, root, ctx, R.drawn, input)) { ok = false; console.log('prepare failed'); break; }
    const frozen = { P: Array.from({ length: 25 }, (_, i) => f.frozen_p.slice(3 * i, 3 * i + 3)), R: Array.from({ length: 25 }, (_, i) => rows9(f.frozen_r, 9 * i)) };
    const ei = check(`frame ${f.frame} input${exact ? ' (exact forearms)' : ''}`, input, f.expected_input, 1e-4);
    const pose = st.complete(f.expected_delta, Float64Array.from(f.lower), Float64Array.from(f.baseline), root, frozen, model.geom, exact);
    const P = pose.P.flat(), Rr = pose.R.flatMap((r) => r.flat());
    errs.push([ei, check(`frame ${f.frame} bone positions`, P, f.expected_p, 1e-4), check(`frame ${f.frame} bone rows`, Rr, f.expected_r, 1e-4),
      check(`frame ${f.frame} next upper state`, st.curUpper, f.expected_upper, 1e-4)]);
  }
}
const F = JSON.parse(fs.readFileSync(here + 'fixtures/parry_forearms.json'));
let fe = 0, untouched = true;
for (const k of F.cases) {
  const u = Float64Array.from(k.upper); model.geom.clampExactForearms(Float64Array.from(k.lower), u);
  for (let i = 0; i < 90; i++) { fe = Math.max(fe, Math.abs(u[i] - k.expected[i])); if (!((i >= 60 && i < 63) || (i >= 75 && i < 78)) && u[i] !== k.upper[i]) untouched = false; }
}
const fp = fe <= 2e-5 && untouched; ok = ok && fp;
console.log(`${fp ? 'ok  ' : 'FAIL'} ${'exact forearms (12 trainer cases)'.padEnd(34)} max |err| ${fe.toExponential(2)} m; other channels ${untouched ? 'untouched' : 'CHANGED'}`);
console.log(ok ? 'PASS' : 'FAIL');
process.exit(ok ? 0 : 1);
