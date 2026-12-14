// lab/robotics: dead mode (Robot.setDead): the robot falls as a ragdoll whose joint motors pull weakly toward a relaxed
// posture, comes to rest, Jolt puts it to sleep; revived, the trained motors come back and Get Up stands it up.
//   node tests/dead.mjs
import fs from 'fs';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { Policy, Robot, Q } from '../js/robot.js';
import { SHAPES } from '../js/scene.js';

const here = new URL('..', import.meta.url);
const rig = JSON.parse(fs.readFileSync(new URL('data/robot/rig.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/robot/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const J = await (await import('../vendor/jolt.mjs')).default();
const robot = new Robot(J, rig, { getup: new Policy(rig.policies.getup, buf('getup.bin')), loco: new Policy(rig.policies.loco, buf('loco.bin')) });
robot.setBar(SHAPES.cylinder); robot.barCfg = { ...SHAPES.cylinder, x: 1000, z: 1000 }; robot.placeBar(0);
const { contract, lower, upper } = loadNode(), nn = new Rig(contract), agent = new Agent(nn, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
const boneIndex = Object.fromEntries(contract.body_names.map((n, i) => [n, i]));
const substeps = rig.physicsHz / rig.policyHz;
const DEAD = { tension: 1.2, damping: 0.7, strength: 0.2, posture: 0.7 };

function enterWalking() {
  agent.reset([0, 0, 0], 0);
  for (let i = 0; i < 40; i++) { agent.setInput(0, 1, false, null); agent.step(lower, upper); }
  const [prev, pose] = agent.published();
  const st = robot.fromPose(pose, prev, 1 / 30, boneIndex, false);
  robot.setState(st); robot.blendLimits(1, st); robot.phase = [1, 0]; robot.anchorFacing();
}
const deadErr = (targets) => {  // mean angle between each joint's constraint-space orientation and its dead target
  const st = robot.state(); let s = 0;
  rig.joints.forEach((j, ji) => {
    const q = Q.mul(Q.conj(Q.mul(st[j.parent].q, j.parentQ)), Q.mul(st[j.child].q, j.childQ));
    s += Q.axisAngle(Q.mul(Q.conj(targets[ji]), q))[1];
  });
  return s / rig.joints.length * 180 / Math.PI;
};
let ok = true;
enterWalking();
// motor settings read back
robot.setDead(DEAD);
const ms = robot.joints[8].c.GetMotorSettings(J.SixDOFConstraintSettings_EAxis_RotationZ);
console.log(`dead motors: mode ${ms.mSpringSettings.mMode === J.ESpringMode_FrequencyAndDamping ? 'frequency' : 'stiffness'} ${ms.mSpringSettings.mFrequency.toFixed(2)} Hz / ${ms.mSpringSettings.mDamping.toFixed(2)}, cap ${ms.mMaxTorqueLimit.toFixed(1)} (trained ${rig.torqueCaps[8][2]})`);
if (Math.abs(ms.mSpringSettings.mFrequency - DEAD.tension) > 1e-4 || Math.abs(ms.mMaxTorqueLimit - rig.torqueCaps[8][2] * DEAD.strength) > 1e-3) ok = false;
const targets = robot.deadTargets(DEAD.posture), rest = robot.deadTargets(0);
let asleepAt = null; const cost = { awake: [], asleep: [] };
for (let k = 0; k < 30 * 8; k++) {
  const t0 = performance.now(); robot.step(robot.actions, substeps); const ms2 = performance.now() - t0;
  const n = robot.sleeping();
  (n === robot.bodies.length ? cost.asleep : cost.awake).push(ms2);
  if (n === robot.bodies.length && asleepAt === null) asleepAt = k / 30;
  if (k % 30 === 29) {
    const st = robot.state(), vmax = Math.max(...st.map((b) => Math.hypot(...b.v)));
    console.log(`  t ${((k + 1) / 30).toFixed(0)} s: pelvis ${st[0].p[2].toFixed(2)} m, fastest body ${vmax.toFixed(3)} m/s, asleep ${n}/15, pose to dead target ${deadErr(targets).toFixed(1)}° (to the rest pose ${deadErr(rest).toFixed(1)}°)`);
  }
}
const mean = (a) => a.length ? a.reduce((x, y) => x + y, 0) / a.length : NaN;
console.log(`asleep after ${asleepAt === null ? 'never (8 s)' : asleepAt.toFixed(2) + ' s'}; physics per 30 Hz tick: awake ${mean(cost.awake).toFixed(3)} ms, all asleep ${mean(cost.asleep).toFixed(3)} ms`);
if (asleepAt === null) ok = false;
// revive: trained motors back, Get Up
robot.setDead(null);
const back = robot.joints[8].c.GetMotorSettings(J.SixDOFConstraintSettings_EAxis_RotationZ);
const restored = back.mSpringSettings.mMode === J.ESpringMode_StiffnessAndDamping && back.mSpringSettings.mStiffness === 0 && Math.abs(back.mSpringSettings.mDamping - rig.joints[8].gains[1]) < 1e-3 && Math.abs(back.mMaxTorqueLimit - rig.torqueCaps[8][2]) < 1e-3;
console.log(`revived: trained motors back ${restored}, awake ${robot.bodies.length - robot.sleeping()}/15, sleeping allowed ${robot.bodies[0].GetAllowSleeping()}`);
if (!restored || robot.sleeping() > 0 || robot.bodies[0].GetAllowSleeping()) ok = false;
robot.anchorFacing(); robot.phase = [1, 0];
let stood = null;
for (let k = 0; k < 30 * 8; k++) {
  const z = robot.state()[0].p[2];
  robot.act(z < 0.5 ? 'getup' : 'loco', 0, 1, { gait: -1, dir: [0, 0] });
  if (z > 0.8 && stood === null) stood = k / 30;
}
console.log(`Get Up: pelvis above 0.8 m after ${stood === null ? 'never (8 s)' : stood.toFixed(2) + ' s'}`);
if (stood === null) ok = false;
console.log(ok ? 'PASS' : 'FAIL'); process.exit(ok ? 0 : 1);
