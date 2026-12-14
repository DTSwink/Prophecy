// lab/robotics Attack tab: the pre-robotics Event Hit (js/hitevent.js) on the sim (js/sim.js per-body
// magnetization): a standing NN player in sim mode takes a trunk hit and a lateral head hit; checks the torso servo
// values set and blended back on the Blueprint's clock, the root push (distance and braking), the stun clock, the
// head twist, and that the simulated body stays together (joint anchors).   node tests/hitevent.mjs
import * as M from '../js/math.js';
import { Rig, Agent, STEP } from '../js/runtime.js';
import { createSim } from '../js/sim.js';
import { HitEvent, HIT_DEBUG_FLOATS } from '../js/hitevent.js';
import { loadNode } from './load.mjs';
import fs from 'fs';
const { contract, lower, upper } = loadNode(), rig = new Rig(contract);
const physics = JSON.parse(fs.readFileSync(new URL('../data/physics.json', import.meta.url)));
const sim = await createSim(physics, rig);
let ok = true, armBackAt = null;
const say = (pass, s) => { ok = ok && pass; console.log(`${pass ? 'ok  ' : 'FAIL'} ${s}`); };
say(sim.armMotors && sim.armMotors.size === 3, `the player's right arm has its 3 anti-jiggle motors (${sim.armMotors ? sim.armMotors.size : 0})`);
for (const [label, family, victim] of [['trunk hit (jabR on spine_03)', 'jabR', 'spine_03'], ['lateral head hit (hookR on head)', 'hookR', 'head']]) {
  const a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 }); a.reset([0, 0, 0], 0);
  for (let i = 0; i < 10; i++) { a.setInput(0, 0, false, null); a.step(lower, upper); }
  sim.mode = 1; sim.magReset(); sim.reset(a.published()[1]);
  const ev = new HitEvent(sim), spine = sim.bodyOf('spine_02'), head = sim.bodyOf('head'), clav = sim.bodyOf('clavicle_l');
  const df = HIT_DEBUG_FLOATS, root0 = [...a.curRoot];
  let worst = 0, t = 0, hitAt = 0.3, done = false, rec = [];
  const headW0 = () => sim.bodies[head].GetAngularVelocity().GetY();
  for (let st = 0; st < 30 * 4.5; st++) {
    if (!ev.stunned) a.setInput(0, 0, false, null); else a.setInput(0, 0, false, null);
    a.step(lower, upper); ev.step(a, STEP); t += STEP;
    if (!done && t >= hitAt) {
      const w0 = headW0();
      const r = ev.hit({ attack: {}, family, attackerBone: 'hand_r', victimBone: victim, attackerVel: [0, 0, 6], victimVel: [0, 0, 0] });
      say(r && r.trunk, `${label}: fires once, trunk ${r.trunk}, push ${r.push.toFixed(2)} m/s, stun ${ev.stun.toFixed(2)} s`);
      say(!ev.hit({ attack: ev.last, family, attackerBone: 'hand_r', victimBone: victim, attackerVel: [0, 0, 6], victimVel: [0, 0, 0] }), `${label}: a second contact of the same attack: no second push / stun (the torso values and a head twist again, as every Event Hit)`);
      say(Math.abs(sim.mag.lin[spine] - 0.5) < 1e-9 && Math.abs(sim.mag.mode[spine] - df[0]) < 1e-9 && sim.mag.lin[clav] === 1, `${label}: spine_02 strength .5 (spine_01..03), mode ${df[0]}; clavicle 1`);
      say(sim.armMotors.size === 0 && sim.armHold === 60, `${label}: right-arm anti-jiggle motors removed for 60 ticks (motors ${sim.armMotors.size}, hold ${sim.armHold})`);
      armBackAt = null;
      if (family === 'hookR') say(Math.abs(headW0() - w0 + 2 * Math.min(600 * 5.5, 1500) * Math.PI / 180) < 1e-3, `${label}: head angular velocity about up changed by ${((headW0() - w0) * 180 / Math.PI).toFixed(0)}°/s (hookR: 1500°/s per contact, two contacts, mirrored to -Y)`);
      done = true;
    }
    const pose = a.published()[1];
    for (let k = 0; k < 2; k++) sim.step(pose, STEP / 2);
    worst = Math.max(worst, ...sim.errors(pose).anchor);
    if (done && armBackAt === null && sim.armMotors.size === 3) armBackAt = t - hitAt;
    if (done) rec.push({ t: t - hitAt, lin: sim.mag.lin[spine], mode: sim.mag.mode[spine], root: Math.hypot(a.curRoot[0] - root0[0], a.curRoot[2] - root0[2]) });
  }
  const at = (x) => rec.find((r) => r.t >= x - 1e-9);
  const h = rec[0], mid = at(df[2] + df[3] * 0.5), end = at(df[2] + df[3] + 0.1);
  say(Math.abs(h.lin - 0.5) < 1e-6, `${label}: held through the ${df[2]} s hold (strength ${h.lin.toFixed(3)})`);
  say(mid.lin > 0.55 && mid.lin < 0.95, `${label}: strength halfway back at ${(df[2] + df[3] / 2).toFixed(2)} s: ${mid.lin.toFixed(3)}`);
  say(end.lin === 1 && Number.isNaN(end.mode), `${label}: back to snapshot 1 after ${(df[2] + df[3]).toFixed(2)} s (strength ${end.lin}, mode global)`);
  const pushed = rec[rec.length - 1].root, stopT = rec.find((r, i) => i > 3 && Math.abs(r.root - rec[i - 1].root) < 1e-5);
  say(pushed > 0.2 && pushed < 0.7, `${label}: root pushed ${(pushed * 100).toFixed(0)} cm (4 m/s braked at 18 m/s²; the NN's own motion on top), settled by ${stopT ? stopT.t.toFixed(2) : '-'} s`);
  say(worst < 0.05, `${label}: joint anchors within ${(worst * 100).toFixed(1)} cm`);
  say(armBackAt !== null && Math.abs(armBackAt - 1) < 0.05, `${label}: the three motors back ${armBackAt === null ? 'never' : armBackAt.toFixed(3) + ' s'} after the hit (1 s)`);
}
console.log(ok ? 'PASS' : 'FAIL');
process.exit(ok ? 0 : 1);
