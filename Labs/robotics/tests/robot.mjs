// lab/robotics: the physical robot (js/robot.js).
//   node tests/robot.mjs     1. actor parity against the handoff's recorded ONNX outputs (32 vectors)
//                            2. handoff: the NN's standing pose -> robot bodies (joint angles inside the limits?)
//                            3. Get Up from lying on the back / front / side (NN pose laid on the floor), 6 s each:
//                               pelvis and head heights, time to stand, motor/limit activity, cost
//                            4. standing start: does the Get Up policy keep it up (the loco slot uses it for now)
import fs from 'fs';
import * as M from '../js/math.js';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { Policy, Robot, Q, W } from '../js/robot.js';

const here = new URL('..', import.meta.url);
const rig = JSON.parse(fs.readFileSync(new URL('data/robot/rig.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/robot/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const getup = new Policy(rig.policies.getup, buf('getup.bin'));

// 1. parity
const vec = JSON.parse(fs.readFileSync(new URL('data/robot/getup_vectors.json', here)));
let em = 0, ep = 0, cost = 0;
vec.observations.forEach((o, i) => {
  const t0 = performance.now(), r = getup.run(o); cost += performance.now() - t0;
  r.motor.forEach((v, k) => { em = Math.max(em, Math.abs(v - vec.joint_velocity_rad_s[i][k])); });
  r.phase.forEach((v, k) => { ep = Math.max(ep, Math.abs(v - vec.next_phase[i][k])); });
});
console.log(`actor parity (${vec.observations.length} recorded observations): motor max error ${em.toExponential(2)} rad/s, phase ${ep.toExponential(2)} · ${(cost / vec.observations.length).toFixed(2)} ms per inference`);

// the robot world: its own (as trained), or HOSTED=1 the characters' world as the lab runs it (js/sim.js: one world for
// everything, the robot mirrored into its Y-up frame, the game's per-contact robot rule and per-body iterations)
let robot, sim = null;
if (process.env.HOSTED) {
  const { createSim } = await import('../js/sim.js'), { contract: c0 } = loadNode();
  sim = await createSim(JSON.parse(fs.readFileSync(new URL('data/physics.json', here))), new Rig(c0)); sim.park();
  robot = new Robot(sim.J, rig, { getup }, sim);
  console.log(`hosted in the characters' world at ${sim.hz} Hz, robot iterations ${robot.iterations.join(' / ')} per body and joint`);
} else {
  const mod = await import('../vendor/jolt.mjs'), J = await mod.default();
  robot = new Robot(J, rig, { getup });
}
// CKPT_GETUP / CKPT_LOCO=<rig.policies key> (e.g. getup_166990, loco_337639; 240 Hz ones): those checkpoints in the
// getup / loco slots for 3-5 (the parity check 1 stays on the handoff's ONNX Get Up)
const CK_GETUP = process.env.CKPT_GETUP, CK_LOCO = process.env.CKPT_LOCO || 'loco';
if (CK_GETUP) { robot.policies.getup = new Policy(rig.policies[CK_GETUP], buf(rig.policies[CK_GETUP].file)); console.log('Get Up checkpoint:', rig.policies[CK_GETUP].checkpoint); }
// ROBOT_HZ=60: the robot's own world at 60 Hz (Robot.setRate: 80 / 16 iterations) with the 60 Hz checkpoints
const HZ = +(process.env.ROBOT_HZ || 240);
if (sim) sim.setHz(HZ);
if (HZ !== 240) {
  for (const k of ['getup60', 'loco60']) if (rig.policies[k]) robot.policies[k] = new Policy(rig.policies[k], buf(rig.policies[k].file));
  robot.setRate(HZ);
  console.log(`robot physics ${HZ} Hz: ${robot.policies[robot.policyKey('getup')].name}, ${rig.policies.loco60 ? rig.policies.loco60.checkpoint : '-'}`);
}
const { contract, lower, upper } = loadNode();
const nn = new Rig(contract), agent = new Agent(nn, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
for (let i = 0; i < 20; i++) { agent.setInput(0, 0, false, null); agent.step(lower, upper); }
const pose = agent.published()[1], boneIndex = Object.fromEntries(contract.body_names.map((n, i) => [n, i]));

// 2. handoff: joint rotation angles vs limits
const st = robot.fromPose(pose, null, 1 / 30, boneIndex);
robot.setState(st);
const worst = rig.joints.map((j) => {
  const a = st[j.parent], b = st[j.child];
  const rel = Q.mul(Q.conj(Q.mul(a.q, j.parentQ)), Q.mul(b.q, j.childQ));
  return { body: rig.names[j.child], angle: Q.axisAngle(rel)[1], radius: Math.max(...j.limits) };
});
console.log('handoff from the NN standing pose: pelvis', st[0].p.map((x) => x.toFixed(3)).join(', '), 'm · head z', st[2].p[2].toFixed(3),
  '· joint angle / limit:', worst.map((w) => `${w.body} ${(w.angle * 57.3).toFixed(0)}/${(w.radius * 57.3).toFixed(0)}°`).join(' '));
// left/right check in the pelvis body frame (at rest it is the training frame: +x forward, +y left): right side y < 0
const inPelvis = (i) => Q.rot(Q.conj(st[0].q), [st[i].p[0] - st[0].p[0], st[i].p[1] - st[0].p[1], st[i].p[2] - st[0].p[2]]);
const side = ['right_upper_arm', 'right_hand', 'right_thigh', 'right_foot', 'left_upper_arm', 'left_hand', 'left_thigh', 'left_foot'].map((n) => `${n} y ${inPelvis(rig.names.indexOf(n))[1].toFixed(2)}`);
const restSide = ['right_upper_arm', 'left_upper_arm'].map((n) => `${n} y ${rig.frames[n].body.position[1].toFixed(2)}`);
console.log('  sides in the pelvis frame:', side.join(' · '), '| rig rest:', restSide.join(' · '), '| head forward of pelvis x', inPelvis(2)[0].toFixed(2), 'up z', inPelvis(2)[2].toFixed(2));

// 3. lying starts: the standing pose rotated about a horizontal axis, dropped to the floor
function laid(axis, angle, yaw = 0) {  // rotation in the training frame (Z up): about Y lies on the back/front, about X on a side
  const h = angle / 2, qa = [axis[0] * Math.sin(h), axis[1] * Math.sin(h), axis[2] * Math.sin(h), Math.cos(h)];
  const qt = Q.mul([0, 0, Math.sin(yaw / 2), Math.cos(yaw / 2)], qa);
  const s = robot.fromPose(pose, null, 1 / 30, boneIndex), c = s[0].p;
  const out = s.map((b) => ({ p: Q.rot(qt, sub3(b.p, c)), q: Q.mul(qt, b.q), v: [0, 0, 0], w: [0, 0, 0] }));
  const low = Math.min(...out.map((b) => b.p[2]));
  out.forEach((b) => { b.p[2] += 0.12 - low; });
  return out;
}
function sub3(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
function run(name, start, ticks = 180, settle = 15) {
  robot.setState(start); robot.phase = [1, 0];
  const zero = new Float32Array(34);
  for (let i = 0; i < settle; i++) robot.step(zero, robot.substepsPerTick());  // let it land, motors holding still
  robot.stats.limitImpulses = 0;
  let stoodAt = -1, upFor = 0, maxPelvis = 0, minHead = 9, pol = 0, phy = 0, nan = false;
  const trace = [];
  let ctl = 'getup';
  for (let t = 0; t < ticks; t++) {
    // RULE=1: the lab's rule (pelvis below 50 cm: Get Up, else the loco checkpoint idle), not Get Up alone
    const next = RULE && robot.state()[0].p[2] >= 0.5 ? 'loco' : 'getup';
    if (next === 'loco' && ctl !== 'loco') robot.anchorFacing(); ctl = next;
    robot.act(ctl, 0, 1, ctl === 'loco' ? { gait: -1, dir: [0, 0] } : null); pol += robot.lastPolicyMs; phy += robot.lastPhysicsMs;
    const s = robot.state(), pz = s[0].p[2], hz = s[2].p[2];
    if (!s.every((b) => b.p.every(Number.isFinite))) { nan = true; break; }
    maxPelvis = Math.max(maxPelvis, pz); if (t > 60) minHead = Math.min(minHead, hz);
    upFor = pz > 0.8 && hz > 1.3 ? upFor + 1 : 0;
    if (upFor === 15 && stoodAt < 0) stoodAt = t - 14;
    if (t % 30 === 29) trace.push(`${((t + 1) / 30).toFixed(0)}s ${pz.toFixed(2)}/${hz.toFixed(2)}`);
  }
  const s = robot.state();
  console.log(`${name.padEnd(22)} ${nan ? 'NaN!' : ''} stood ${stoodAt >= 0 ? 'at ' + (stoodAt / 30).toFixed(2) + ' s' : 'NO'} · end pelvis ${s[0].p[2].toFixed(2)} head ${s[2].p[2].toFixed(2)} m · pelvis/head per s: ${trace.join(' ')} · limit impulses ${robot.stats.limitImpulses} · policy ${(pol / ticks).toFixed(2)} ms + physics ${(phy / ticks).toFixed(2)} ms per tick`);
  return stoodAt >= 0;
}
const RULE = !!process.env.RULE;
if (RULE) { robot.policies.loco = new Policy(rig.policies[CK_LOCO], buf(rig.policies[CK_LOCO].file)); console.log('RULE: Get Up below 50 cm (pelvis), else', rig.policies[CK_LOCO].checkpoint, 'idle'); }
let ok = 0, n = 0;
for (const [name, axis, angle, yaw] of [['on the back', [0, 1, 0], -Math.PI / 2, 0], ['on the front', [0, 1, 0], Math.PI / 2, 0],
  ['on the back, yaw 90', [0, 1, 0], -Math.PI / 2, Math.PI / 2], ['on the front, yaw 135', [0, 1, 0], Math.PI / 2, 2.4],
  ['on the right side', [1, 0, 0], Math.PI / 2, 0], ['on the left side', [1, 0, 0], -Math.PI / 2, 0]]) { n++; if (run(name, laid(axis, angle, yaw))) ok++; }
console.log(`${RULE ? 'Get Up + loco' : 'Get Up'}: ${ok}/${n} lying starts stand within 6 s`);
// 4. standing start (the loco slot uses Get Up for now): does it stay up, how far does it wander
import { SHAPES } from '../js/scene.js';
import { Cylinder } from '../js/cylinder.js';
function standing(label, ticks, bar = null) {
  robot.setState(robot.fromPose(pose, null, 1 / 30, boneIndex)); robot.phase = [1, 0];
  const cyl = bar ? new Cylinder(SHAPES.cylinder) : null;
  if (cyl) { cyl.speed = bar; if (!robot.bar) robot.setBar(SHAPES.cylinder); robot.placeBar(cyl.yaw); } else if (robot.bar) robot.placeBar(100);
  const p0 = robot.state()[0].p;
  let below = 0, firstBelow = -1, minP = 9, getup = 0, cost = 0;
  for (let t = 0; t < ticks; t++) {
    if (cyl) { cyl.advance(1 / 30); robot.sweepBar(cyl.prevYaw, cyl.yaw); }
    const z = robot.state()[0].p[2], ctl = z < 0.5 ? 'getup' : 'getup';  // the rule; loco = Get Up until the loco checkpoint is in
    if (z < 0.5) { below++; if (firstBelow < 0) firstBelow = t; getup++; }
    const t0 = performance.now(); robot.act(ctl); cost += performance.now() - t0;
    minP = Math.min(minP, robot.state()[0].p[2]);
  }
  const p1 = robot.state()[0].p;
  console.log(`${label.padEnd(34)} pelvis min ${minP.toFixed(2)} end ${p1[2].toFixed(2)} m · below 50 cm ${(below / 30).toFixed(1)} s${firstBelow >= 0 ? ' (first at ' + (firstBelow / 30).toFixed(1) + ' s)' : ''} · travelled ${Math.hypot(p1[0] - p0[0], p1[1] - p0[1]).toFixed(2)} m · ${(cost / ticks).toFixed(1)} ms/step`);
}
standing('standing, Get Up, 10 s', 300);
standing('standing, bar at 90°/s, 10 s', 300, 90);
standing('standing, bar at 180°/s, 10 s', 300, 180);

// 5. the loco checkpoint (when exported): idle / walk / run in several directions, rule pelvis < 50 cm = Get Up
if (rig.policies[CK_LOCO]) {
  robot.policies.loco = new Policy(rig.policies[CK_LOCO], buf(rig.policies[CK_LOCO].file));
  const start = robot.fromPose(pose, null, 1 / 30, boneIndex);
  const drive = (label, plan, ticks = 300) => {
    robot.setState(start); robot.phase = [1, 0]; robot.anchorFacing(); if (robot.bar) robot.placeBar(100);  // as app.js: idle holds the facing it starts with
    const p0 = robot.state()[0].p; let minP = 9, getup = 0, cost = 0;
    for (let t = 0; t < ticks; t++) {
      const z = robot.state()[0].p[2], ctl = z < 0.5 ? 'getup' : 'loco'; if (ctl === 'getup') getup++;
      const t0 = performance.now(); robot.act(ctl, 0, Math.min(1, (t + 1) / 6), plan(t / 30)); cost += performance.now() - t0;
      minP = Math.min(minP, robot.state()[0].p[2]);
    }
    const p1 = robot.state()[0].p, d = [p1[0] - p0[0], p1[1] - p0[1]];
    console.log(`loco ${label.padEnd(22)} pelvis min ${minP.toFixed(2)} m · Get Up ${(getup / 30).toFixed(1)} s · moved (${d[0].toFixed(1)}, ${d[1].toFixed(1)}) m, ${(Math.hypot(...d) / (ticks / 30)).toFixed(2)} m/s · ${(cost / ticks).toFixed(1)} ms/step`);
  };
  console.log(`loco checkpoint: ${rig.policies[CK_LOCO].checkpoint} (training x, y; the lab stick (x, z) feeds it as (x, y))`);
  drive('idle 10 s', () => ({ gait: -1, dir: [0, 0] }));
  for (const [n, d] of [['+x', [1, 0]], ['+y', [0, 1]], ['-x', [-1, 0]]]) drive('walk ' + n + ' 10 s', () => ({ gait: 0, dir: d }));
  for (const [n, d] of [['+x', [1, 0]], ['-y', [0, -1]]]) drive('run ' + n + ' 10 s', () => ({ gait: 1, dir: d }));
  drive('walk, run, stop, turn', (t) => t < 3 ? { gait: 0, dir: [1, 0] } : t < 6 ? { gait: 1, dir: [1, 0] } : t < 7.5 ? { gait: -1, dir: [0, 0] } : { gait: 0, dir: [0, 1] });
}
