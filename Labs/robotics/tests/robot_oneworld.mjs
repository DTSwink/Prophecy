// lab/robotics: the robot in its own world vs hosted in the characters' world (js/robot.js host: its training frame
// mirrored into the lab's Y-up frame, the game's per-contact robot rule, per-body iterations). node tests/robot_oneworld.mjs
// 1. the mirror adapter, exact: one tick in the air (joints, motors, drag, the 32 Hz limits, inertia; no contacts) must
//    match to float rounding (< 1e-5)
// 2. on the floor the two solve the same contacts in mirrored order (a flat foot's corners: Jolt's sequential impulses
//    depend on the order), ~0.05 mm on the first tick, which a walk amplifies like any perturbation: so the walk is
//    compared by its outcome (speed, height, no fall), with the robot world's settings, then as the lab runs it
//    (slop 0, the shared world's floor at -0.5 cm, speculative contacts ignored per robot contact)
import fs from 'fs';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { Policy, Robot } from '../js/robot.js';
import { createSim } from '../js/sim.js';

const here = new URL('..', import.meta.url);
const rig = JSON.parse(fs.readFileSync(new URL('data/robot/rig.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/robot/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const pol = () => ({ getup: new Policy(rig.policies.getup, buf('getup.bin')), loco: new Policy(rig.policies.loco, buf(rig.policies.loco.file)) });
const { contract, lower, upper } = loadNode(), nn = new Rig(contract);
const agent = new Agent(nn, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
for (let i = 0; i < 20; i++) { agent.setInput(0, 0, false, null); agent.step(lower, upper); }
const pose = agent.published()[1], boneIndex = Object.fromEntries(contract.body_names.map((n, i) => [n, i]));
const physics = JSON.parse(fs.readFileSync(new URL('data/physics.json', here)));
const mod = await import('../vendor/jolt.mjs'), J = await mod.default();
async function hosted(same) {
  if (same) { globalThis.__floorY = 0; globalThis.__staticRadius = 0; globalThis.__floorHalf = [100, 0.1, 100]; }  // the robot world's floor
  const sim = await createSim(physics, nn); sim.park();
  delete globalThis.__floorY; delete globalThis.__staticRadius; delete globalThis.__floorHalf;
  if (same) {  // the robot world's own world-wide settings
    const ps = sim.system.GetPhysicsSettings();
    ps.mNumVelocitySteps = rig.profile.velocity_iterations; ps.mNumPositionSteps = rig.profile.position_iterations; ps.mSpeculativeContactDistance = 0; ps.mPenetrationSlop = 0.02;
    sim.system.SetPhysicsSettings(ps);
  }
  return new Robot(sim.J, rig, pol(), sim);
}
let ok = true;
// 1. in the air
{
  const own = new Robot(J, rig, pol()), hst = await hosted(true);
  const st = own.fromPose(pose, null, 1 / 30, boneIndex).map((s) => ({ ...s, p: [s.p[0], s.p[1], s.p[2] + 3], v: [0.3, -0.2, 0.1], w: [0.5, -1, 2] }));
  const acts = new Float32Array(34); for (let i = 0; i < 34; i++) acts[i] = Math.sin(i * 1.7) * 2;
  const res = [own, hst].map((r) => { r.setState(st); r.step(acts, 8); return r.state(); });
  const d = (k) => Math.max(...res[0].map((s, i) => Math.max(...s[k].map((x, j) => Math.abs(x - res[1][i][k][j])))));
  const worst = Math.max(d('p'), d('q'), d('v'), d('w'));
  console.log(`1. one tick in the air, own vs hosted: max difference p ${d('p').toExponential(1)} m, q ${d('q').toExponential(1)}, v ${d('v').toExponential(1)} m/s, w ${d('w').toExponential(1)} rad/s`);
  if (!(worst < 1e-5)) { ok = false; console.log('FAIL the mirror adapter'); }
}
// 2. walk, run, stop, turn: 10 s
const plan = (t) => (t < 3 ? { gait: 0, dir: [1, 0] } : t < 6 ? { gait: 1, dir: [1, 0] } : t < 7.5 ? { gait: -1, dir: [0, 0] } : { gait: 0, dir: [0, 1] });
function run(robot, ticks = 300) {
  robot.setState(robot.fromPose(pose, null, 1 / 30, boneIndex)); robot.phase = [1, 0]; robot.anchorFacing();
  let minZ = 9, getup = 0; const at = [];
  for (let t = 0; t < ticks; t++) {
    const z = robot.state()[0].p[2]; if (z < 0.5) getup++;
    robot.act(z < 0.5 ? 'getup' : 'loco', 0, Math.min(1, (t + 1) / 6), plan(t / 30));
    const s = robot.state()[0]; minZ = Math.min(minZ, s.p[2]); at.push(s.p);
  }
  const d = (a, b) => Math.hypot(at[b][0] - at[a][0], at[b][1] - at[a][1]);
  return { walk: d(29, 89) / 2, run: d(119, 179) / 2, minZ, getup: getup / 30 };
}
const fmt = (r) => `walk ${r.walk.toFixed(2)} m/s, run ${r.run.toFixed(2)} m/s, pelvis min ${r.minZ.toFixed(2)} m, Get Up ${r.getup.toFixed(1)} s`;
const A = run(new Robot(J, rig, pol())), B = run(await hosted(true)), C = run(await hosted(false));
console.log(`2. own world:                 ${fmt(A)}\n   hosted, robot settings:     ${fmt(B)}\n   hosted, the lab's world:    ${fmt(C)}`);
for (const [n, r] of [['robot settings', B], ["the lab's world", C]]) {
  if (r.minZ < 0.5 || r.getup > 0 || Math.abs(r.walk - A.walk) > 0.15 * A.walk || Math.abs(r.run - A.run) > 0.15 * A.run) { ok = false; console.log(`FAIL hosted (${n}) walks / runs differently`); }
}
console.log(ok ? 'PASS' : 'FAIL'); if (!ok) process.exitCode = 1;
