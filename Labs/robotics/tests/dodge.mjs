// The dodge port (js/dodge.js) against the game's references:
//  - the network: the JS MLP vs ONNX Runtime on the exported upper checkpoint (data/defense/dodge.json parity set);
//  - the trace: Saved/DefenseIntegration/Models/dodge_trace_inputs.json + ue_dodge_trace_flat.json (tests/fixtures/
//    dodge_trace.json), the native episode the original comparator matched at 1e-5 (Prophecy.NN.Defense.DodgeFull
//    Trace): from two primers, every lower input (152), cleaned lower + pins, upper input (362), decoded bone and the
//    recurrent state after each step, padding frames not advancing it. The trace's networks are older checkpoints,
//    so its recorded network outputs stand in for them here (the lower settings are that run's: minimum pin 1).
import fs from 'fs';
import { DodgeModel, DodgeState, dodgeLowerInput, cleanDodgeLower, LOWER_SETTINGS, newContext } from '../js/dodge.js';
const here = decodeURIComponent(new URL('.', import.meta.url).pathname).replace(/^\/([A-Za-z]:)/, '$1'), root = here + '../';  // (Windows: no leading slash before the drive)
const c = JSON.parse(fs.readFileSync(root + 'data/defense/dodge.json')), b = fs.readFileSync(root + 'data/defense/dodge.bin');
const model = new DodgeModel(c, b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
let ok = true;
const check = (name, got, want, tol) => {
  let e = 0; for (let i = 0; i < want.length; i++) e = Math.max(e, Math.abs(got[i] - want[i]));
  const pass = e <= tol; ok = ok && pass; if (!pass || /sample|frame 0?(2|7) /.test(name)) console.log(`${pass ? 'ok  ' : 'FAIL'} ${name.padEnd(36)} max |err| ${e.toExponential(2)} (tol ${tol})`); return e;
};
c.parity.inputs.forEach((x, i) => check(`network sample ${i}`, Array.from(model.net.run(Float64Array.from(x))), c.parity.outputs[i], 2e-5));
const F = JSON.parse(fs.readFileSync(here + 'fixtures/dodge_trace.json')), I = F.inputs, G = model.geom;
const settings = { ...LOWER_SETTINGS, minimumPin: 1 };
const S = new DodgeState(), L = I['episode/lower_primers'], U = I['episode/upper_primers'], R = I['episode/root_primers'];
S.initialize(L.slice(0, 41), U.slice(0, 90), R.slice(0, 12), L.slice(41), U.slice(90), R.slice(12), I.limits);
const worst = {};
const note = (k, e) => { worst[k] = Math.max(worst[k] || 0, e); };
for (const f of F.frames) {
  const before = { ...S, prevLower: Float64Array.from(S.prevLower), prevUpper: Float64Array.from(S.prevUpper), curLower: Float64Array.from(S.curLower),
    curUpper: Float64Array.from(S.curUpper), remaining: [...S.remaining], rootShift: [...S.rootShift] };
  const inp = new Float64Array(152); dodgeLowerInput(S, settings, inp);
  note('lower input', check(`frame ${f.frame} lower input`, inp, f['run/input/0'], 1e-4));
  const cl = cleanDodgeLower(f['run/output'], S.curLower, G, settings);
  note('cleaned lower', check(`frame ${f.frame} cleaned lower`, cl.lower, f['frozen_cleaned/output/0'], 1e-4));
  note('pins', check(`frame ${f.frame} pins`, cl.pins, f['frozen_cleaned/output/1'], 1e-5));
  const ctx = newContext(), p = I['episode/pelvis'], k = I['episode/collider'], j = f.frame;
  ctx.pelvis = [Float64Array.from(p.slice(9 * (j - 1), 9 * j)), Float64Array.from(p.slice(9 * j, 9 * j + 9))];
  ctx.collider = [Float64Array.from(k.slice(9 * (j - 1), 9 * j)), Float64Array.from(k.slice(9 * j, 9 * j + 9))];
  ctx.event = I['episode/event'][j]; ctx.target = I['episode/target_world']; ctx.controls = Float64Array.from(I['episode/attack_type']);
  const up = new Float64Array(362);
  if (!S.prepare(cl.lower, ctx, up)) { ok = false; console.log('prepare failed'); break; }
  note('upper input', check(`frame ${f.frame} upper input`, up, f['upper/input/0'], 1e-4));
  const r = S.complete(cl.lower, f['upper/output/0'], G);
  note('bone positions', check(`frame ${f.frame} bone positions`, r.pose.P.flat(), f['proposal/positions'], 1e-4));
  note('bone rows', check(`frame ${f.frame} bone rows`, r.pose.R.flatMap((x) => x.flat()), f['proposal/rotations'], 1e-4));
  note('state lower', check(`frame ${f.frame} next lower state`, S.curLower, f['proposal/state/current_lower'], 1e-4));
  note('state upper', check(`frame ${f.frame} next upper state`, S.curUpper, f['proposal/state/current_upper'], 1e-4));
  note('state root', check(`frame ${f.frame} next root`, [...S.curRoot.P, ...S.curRoot.R.flat()], [...f['proposal/state/current_root'], ...f['proposal/state/current_axes']], 1e-4));
  note('budgets', check(`frame ${f.frame} budgets`, S.remaining, f['proposal/state/remaining'], 1e-5));
  if (!I['episode/valid'][j]) Object.assign(S, before);  // padding does not advance the recurrent state
}
console.log(`steps completed ${S.steps} (the trace: 6)`); if (S.steps !== 6) ok = false;
for (const [k, e] of Object.entries(worst)) console.log(`  worst ${k.padEnd(16)} ${e.toExponential(2)}`);
console.log(ok ? 'PASS' : 'FAIL');
process.exit(ok ? 0 : 1);
