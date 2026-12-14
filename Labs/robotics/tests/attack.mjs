// lab/robotics Attack tab: the attacker (js/attack.js) against a standing NN victim, every attack family, each at a
// few target bones: does it hunt, trigger, arm, hit, finish and hand back to the NN; how close the attacking body
// passes to the target bone.   node tests/attack.mjs
import fs from 'fs';
import * as M from '../js/math.js';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { SlashModel } from '../js/slash.js';
import { Attacker, ATTACKS, attackBones, strikerSpecs, strikerWorld, strikeHit } from '../js/attack.js';
import { limbShapes } from '../js/hits.js';
const here = new URL('..', import.meta.url);
const c = JSON.parse(fs.readFileSync(new URL('data/attack/attack.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/attack/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const model = new SlashModel(c, buf('lower.bin'), buf('upper.bin'));
const { contract, lower, upper } = loadNode(), rig = new Rig(contract);
const opts = { horizon: 0.2, clampCalf: true, calfLeeway: 0.02 };
const victim = new Agent(rig, opts);
const names = contract.body_names, bi = (n) => names.indexOf(n), shapes = limbShapes(contract, names);
let ok = true;
const only = process.argv[2];
for (const family of only ? [only] : ATTACKS) for (const bone of ['head', 'spine_03']) {
  victim.reset([0, 0, 3], Math.PI); for (let i = 0; i < 20; i++) { victim.setInput(0, 0, false, null); victim.step(lower, upper); }
  const vpose = victim.published()[1];
  const atk = new Attacker(rig, { lower, upper }, model, opts);
  atk.reset([0, 0, 0], 0, { seed: 1 });
  const opt = { attack: family, bone, wait: 0.75, half: 'never', sword: 'auto' };
  const env = { opt, target: (b) => vpose.P[bi(b)], victimVel: () => [0, 0, 0] };
  const log = []; let best = Infinity, bestAt = -1, started = -1, contact = null;
  for (let k = 0; k < 30 * 8; k++) {
    const pair = atk.step(env);
    for (const e of atk.events) log.push(`${(k / 30).toFixed(2)} ${e.t}`);
    if (atk.events.some((e) => e.t === 'start')) started = k;
    if (atk.slash && atk.slash.armedFrame >= 0) {
      const ab = attackBones(family).filter((n) => n !== 'sword').map(bi), tp = vpose.P[bi(bone)];
      for (const b of ab) { const d = M.len(M.sub(pair[1].P[b], tp)); if (d < best) { best = d; bestAt = atk.slash.frame; } }
      if (!contact) { const h = strikeHit(vpose, shapes, strikerSpecs(family, shapes, names).map((k) => strikerWorld(k, pair[1]))); if (h) contact = { ...h, frame: atk.slash.frame }; }
    }
    if (atk.last && atk.events.some((e) => e.t === 'end')) break;
  }
  const L = atk.last;
  const line = `${family.padEnd(8)} ${bone.padEnd(8)} start ${(started / 30).toFixed(2)} s, frames ${L ? L.frames : '-'} (hit ${L ? L.hitFrame : '-'}, ${L ? L.reason : 'no end'}), closest attacking bone to target ${(best * 100).toFixed(0)} cm (frame ${bestAt}), first contact ${contact ? contact.name + ' @' + contact.frame + ' ' + (contact.depth * 100).toFixed(0) + ' cm deep' : 'none'}`;
  console.log(line);
  if (!L || L.reason !== 'end' || L.hitFrame < 0) ok = false;
}
// half attacks: the player walks back (the Blueprint's victim loco debug): the attack must be half (the legs keep
// running), finish, and the mounted strike should touch the player
if (!only) for (const family of ['jabR', 'hookL', 'overR', 'slashR', 'slashLD']) {
  const v = new Agent(rig, opts); v.reset([0, 0, 3], Math.PI);
  const atk = new Attacker(rig, { lower, upper }, model, opts); atk.reset([0, 0, 0], 0, { seed: 1 });
  const opt = { attack: family, bone: 'spine_05', wait: 3, half: 'auto', sword: 'auto' };
  let vp = v.published()[1], vc = vp, contact = null;
  for (let k = 0; k < 200 && !atk.last; k++) {
    v.setInput(0, 1, false, Math.PI); v.step(lower, upper); [vp, vc] = v.published();
    const env = { opt, target: (b) => vc.P[bi(b)], victimVel: (b) => M.scale(M.sub(vc.P[bi(b)], vp.P[bi(b)]), 30), victimRoot: () => v.pubRoot };
    const pair = atk.step(env);
    if (!contact && atk.slash && atk.slash.armedFrame >= 0) { const h = strikeHit(vc, shapes, strikerSpecs(family, shapes, names).map((x) => strikerWorld(x, pair[1]))); if (h) contact = h.name; }
  }
  const L = atk.last;
  console.log(`half ${family.padEnd(8)} vs a player walking back: ${L ? (L.half ? 'half' : 'FULL') + `, ${L.frames} frames (hit ${L.hitFrame}), ${L.reason}` : 'never started'}, contact ${contact || 'none'}`);
  if (!L || !L.half || L.reason !== 'end') ok = false;
}
console.log(ok ? 'PASS' : 'FAIL'); process.exit(ok ? 0 : 1);
