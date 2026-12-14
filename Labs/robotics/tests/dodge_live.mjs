// lab/robotics Attack tab: the live dodge (js/dodge.js LiveDodge) on a standing NN victim against every attack
// family, in the app's order (attacker step, victim locomotion step, dodge step): does it start at Armed (+ the
// Blueprint's slash delays), run, end 2 frames after Hit (or with the attack) and return; the first strike contact
// with and without it; how far the victim's root moves; the fastest pelvis / hand speed at the start and the
// hand-back; leg lengths kept.   node tests/dodge_live.mjs [family]
import fs from 'fs';
import * as M from '../js/math.js';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { SlashModel } from '../js/slash.js';
import { Attacker, ATTACKS, strikerSpecs, strikerWorld, strikeHit } from '../js/attack.js';
import { FKReturn } from '../js/fkreturn.js';
import { ParryModel } from '../js/parry.js';
import { DodgeModel, LiveDodge } from '../js/dodge.js';
import { DodgeReturn } from '../js/upperinertia.js';
import { LowerTempering } from '../js/tempering.js';
import { limbShapes } from '../js/hits.js';
const here = new URL('..', import.meta.url);
const buf = (f) => { const b = fs.readFileSync(new URL(f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const model = new SlashModel(JSON.parse(fs.readFileSync(new URL('data/attack/attack.json', here))), buf('data/attack/lower.bin'), buf('data/attack/upper.bin'));
const pm = new ParryModel(JSON.parse(fs.readFileSync(new URL('data/defense/parry.json', here))), buf('data/defense/parry.bin'));
const dm = new DodgeModel(JSON.parse(fs.readFileSync(new URL('data/defense/dodge.json', here))), buf('data/defense/dodge.bin'));
const { contract, lower, upper } = loadNode(), rig = new Rig(contract);
const opts = { horizon: 0.2, clampCalf: true, calfLeeway: 0.02 };
const names = contract.body_names, bi = (n) => names.indexOf(n), shapes = limbShapes(contract, names), hands = ['hand_l', 'hand_r'].map(bi);
let ok = true;
const only = process.argv[2];
function run(family, parryOn) {
  const v = new Agent(rig, opts); v.reset([0, 0, 3], Math.PI);
  for (let i = 0; i < 20; i++) { v.setInput(0, 0, false, null); v.step(lower, upper); }
  const atk = new Attacker(rig, { lower, upper }, model, opts); atk.reset([0, 0, 0], 0, { seed: 1 });
  const temper = new LowerTempering(rig); v.lowerHook = temper;
  const parry = new LiveDodge(dm, pm, rig, lower, new DodgeReturn(rig), temper);
  const opt = { attack: family, bone: 'head', wait: 0.75, half: 'never', sword: 'auto' };
  const out = { start: -1, armed: -1, hit: -1, end: null, steps: 0, contact: null, entry: 0, exit: 0, finite: true, moved: 0, root0: null, legs: 0 };
  let prevShown = v.published()[1], ended = -1;
  for (let k = 0; k < 30 * 8; k++) {
    const [vp, vc] = v.published(), hist = { pair: [vp, vc], roots: [[[...v.prevPubRoot], v.prevPubYaw], [[...v.pubRoot], v.pubYaw]] };
    const env = { opt, target: (b) => vc.P[bi(b)], victimVel: (b) => M.scale(M.sub(vc.P[bi(b)], vp.P[bi(b)]), 30), victimRoot: () => v.pubRoot };
    const pair = atk.step(env), s = atk.slash;
    if (s && parryOn) parry.request(s);
    v.setInput(0, 0, false, null); v.step(lower, upper);
    if (parryOn) parry.step(v, atk, pair, hist, opt);
    const shown = v.published()[1];
    const hs = Math.max(...[0, ...hands].map((b) => M.len(M.sub(shown.P[b], prevShown.P[b])))) * 30;
    if (parry.active) { if (!out.root0) out.root0 = [...v.pubRoot]; out.moved = Math.max(out.moved, Math.hypot(v.pubRoot[0] - out.root0[0], v.pubRoot[2] - out.root0[2]));
      for (const l of rig.limbs) out.legs = Math.max(out.legs, Math.abs(M.len(M.sub(shown.P[l.mid], shown.P[l.start])) - M.len(rig.offsets[l.mid]))); }
    for (const e of parry.events) {
      if (e.t === 'start') { out.start = s.frame; out.entry = hs; }
      if (e.t === 'end') { out.end = e.reason; out.steps = e.steps; ended = k; out.exit = hs; }
    }
    if (ended >= 0 && k === ended + 1) out.exit = Math.max(out.exit, hs);
    if (shown.P.some((p) => p.some((x) => !Number.isFinite(x)))) out.finite = false;
    if (s) { out.armed = s.armedFrame; out.hit = s.hitFrame; }
    if (s && s.armedFrame >= 0 && !out.contact) { const h = strikeHit(shown, shapes, strikerSpecs(family, shapes, names).map((x) => strikerWorld(x, pair[1]))); if (h) out.contact = `${h.name}@${s.frame}`; }
    prevShown = shown;
    if (atk.last && !atk.slash && (ended >= 0 || !parryOn) && k > ended + 12) break;
  }
  return out;
}
for (const family of only ? [only] : ATTACKS) {
  const a = run(family, false), b = run(family, true);
  const line = `${family.padEnd(8)} armed ${b.armed} hit ${b.hit} | dodge ${b.start} -> ${b.end} after ${b.steps} | contact: without ${a.contact || 'none'}, with ${b.contact || 'none'} | root moved ${(b.moved * 100).toFixed(0)} cm | speed at entry ${b.entry.toFixed(1)}, hand-back ${b.exit.toFixed(1)} m/s | thigh ±${(b.legs * 100).toFixed(1)} cm`;
  console.log(line);
  const delay = ({ slashL: 6, slashLD: 4, slashLU: 4, slashR: 4, slashRD: 4, slashRU: 4 })[family] || 0;
  if (b.start !== b.armed + Math.ceil(delay / 2) || !['hit', 'attack ended'].includes(b.end) || b.steps < 1 || !b.finite) ok = false;
}
console.log(ok ? 'PASS' : 'FAIL');
process.exit(ok ? 0 : 1);
