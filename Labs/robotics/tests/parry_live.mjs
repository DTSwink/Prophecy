// lab/robotics Attack tab: the live parry (js/parry.js LiveParry) on a standing NN victim against every attack
// family, in the app's order (attacker step, victim locomotion step, parry step): does it start at Armed, run, end
// 2 frames after Hit (or with the attack, when its trimmed tail is shorter) and return; the first strike contact with and without it; the fastest victim hand speed on
// the parry's first step and on the hand-back.   node tests/parry_live.mjs [family]
import fs from 'fs';
import * as M from '../js/math.js';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { SlashModel } from '../js/slash.js';
import { Attacker, ATTACKS, strikerSpecs, strikerWorld, strikeHit } from '../js/attack.js';
import { FKReturn } from '../js/fkreturn.js';
import { ParryModel, LiveParry } from '../js/parry.js';
import { limbShapes } from '../js/hits.js';
const here = new URL('..', import.meta.url);
const buf = (f) => { const b = fs.readFileSync(new URL(f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const model = new SlashModel(JSON.parse(fs.readFileSync(new URL('data/attack/attack.json', here))), buf('data/attack/lower.bin'), buf('data/attack/upper.bin'));
const pm = new ParryModel(JSON.parse(fs.readFileSync(new URL('data/defense/parry.json', here))), buf('data/defense/parry.bin'));
const { contract, lower, upper } = loadNode(), rig = new Rig(contract);
const opts = { horizon: 0.2, clampCalf: true, calfLeeway: 0.02 };
const names = contract.body_names, bi = (n) => names.indexOf(n), shapes = limbShapes(contract, names), hands = ['hand_l', 'hand_r'].map(bi);
let ok = true;
const only = process.argv[2];
function run(family, parryOn) {
  const v = new Agent(rig, opts); v.reset([0, 0, 3], Math.PI);
  for (let i = 0; i < 20; i++) { v.setInput(0, 0, false, null); v.step(lower, upper); }
  const atk = new Attacker(rig, { lower, upper }, model, opts); atk.reset([0, 0, 0], 0, { seed: 1 });
  const parry = new LiveParry(pm, rig, new FKReturn(rig.names, rig.parents));
  const opt = { attack: family, bone: 'head', wait: 0.75, half: 'never', sword: 'auto' };
  const out = { start: -1, armed: -1, hit: -1, end: null, steps: 0, contact: null, entry: 0, exit: 0, finite: true };
  let prevShown = v.published()[1], ended = -1;
  for (let k = 0; k < 30 * 8; k++) {
    const [vp, vc] = v.published(), hist = { pair: [vp, vc], roots: [[[...v.prevPubRoot], v.prevPubYaw], [[...v.pubRoot], v.pubYaw]] };
    const env = { opt, target: (b) => vc.P[bi(b)], victimVel: (b) => M.scale(M.sub(vc.P[bi(b)], vp.P[bi(b)]), 30), victimRoot: () => v.pubRoot };
    const pair = atk.step(env), s = atk.slash;
    if (s && parryOn) parry.request(s);
    v.setInput(0, 0, false, null); v.step(lower, upper);
    if (parryOn) parry.step(v, atk, pair, hist, opt);
    const shown = v.published()[1];
    const hs = Math.max(...hands.map((b) => M.len(M.sub(shown.P[b], prevShown.P[b])))) * 30;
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
  const line = `${family.padEnd(8)} armed ${b.armed} hit ${b.hit} | parry ${b.start} -> ${b.end} after ${b.steps} steps | first contact: without ${a.contact || 'none'}, with ${b.contact || 'none'} | hand speed at entry ${b.entry.toFixed(1)}, hand-back ${b.exit.toFixed(1)} m/s`;
  console.log(line);
  if (b.start !== b.armed || !['hit', 'attack ended'].includes(b.end) || b.steps < 1 || !b.finite) ok = false;  // a trim shorter than 2 frames ends the attack first
}
console.log(ok ? 'PASS' : 'FAIL');
process.exit(ok ? 0 : 1);
