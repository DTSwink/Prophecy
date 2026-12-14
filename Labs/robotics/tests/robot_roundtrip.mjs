// lab/robotics: repeated NN <-> robot switches in idle (what the user does with Backspace).
//   node tests/robot_roundtrip.mjs [cycles] [robotTicks] [nnTicks]
// Per cycle: entry pop (pelvis / lowest body vertical speed, lift), feet travel while the robot idles (steps),
// robot heading change, and the NN facing after each switch (drift); after leaving: the NN's feet travel and torso
// lean (pelvis -> spine_05, forward of its facing) over the NN ticks. SEED=1 leaves the old way (NN from its seed phase);
// LIMIT=0 switches in without the joint limit blend.
import fs from 'fs';
import * as M from '../js/math.js';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { Policy, Robot, Q, W } from '../js/robot.js';
import { packRobot, robotRoot, BoneMap } from '../js/robotview.js';
import { trainToBone } from '../js/robot.js';

const [cycles = 8, RT = 60, NT = 45] = process.argv.slice(2).map(Number);
const here = new URL('..', import.meta.url);
const rig = JSON.parse(fs.readFileSync(new URL('data/robot/rig.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/robot/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const mod = await import('../vendor/jolt.mjs'), J = await mod.default();
const robot = new Robot(J, rig, { getup: new Policy(rig.policies.getup, buf('getup.bin')), loco: new Policy(rig.policies.loco, buf('loco.bin')) });
const { contract, lower, upper } = loadNode();
const nn = new Rig(contract), agent = new Agent(nn, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
const boneIndex = Object.fromEntries(contract.body_names.map((n, i) => [n, i]));
const FIXED = process.env.FIXED_OFFSET, D = 180 / Math.PI;  // FIXED_OFFSET=3.019: the old constant (app.js measures it at each entry)
const feet = [rig.names.indexOf('right_foot'), rig.names.indexOf('left_foot')];
const lab = (yaw) => (yaw * D).toFixed(1);
const boneMap = new BoneMap(rig, M, contract.body_names, trainToBone, W), B = (n) => contract.body_names.indexOf(n);
const lean = (P, yaw) => { const v = M.sub(P[B('spine_05')], P[0]); return Math.atan2(v[0] * Math.sin(yaw) + v[2] * Math.cos(yaw), v[1]) * D; };
for (let i = 0; i < NT; i++) { agent.setInput(0, 0, false, null); agent.step(lower, upper); }
for (let c = 0; c < cycles; c++) {
  const [prev, pose] = agent.published(), nnYaw = agent.pubYaw;
  const LB = Number(process.env.LIMIT ?? 1), st = robot.fromPose(pose, prev, 1 / 30, boneIndex, !(LB > 0));  // LIMIT: joint limit blend s (app default 1; 0 = fit at once)
  const OFFSET = FIXED ? Number(FIXED) : M.wrapAngle(robotRoot(packRobot(st)).yaw - nnYaw), yawFromPose = robotRoot(packRobot(st)).yaw - 3.019;
  robot.setState(st); robot.blendLimits(LB, st); robot.phase = [1, 0]; robot.anchorFacing(); boneMap.capture(pose);
  const low0 = Math.min(...robot.state().map((b) => b.p[2])), pz0 = st[0].p[2], h0 = robot.heading();
  let pop = 0, popV = 0, foot = [0, 0], fp = feet.map((i) => robot.state()[i].p.slice(0, 2)), lift = 0;
  const hs = []; let sPrev = robot.state();
  for (let t = 0; t < RT; t++) {
    sPrev = robot.state();
    const ctl = robot.state()[0].p[2] < 0.5 ? 'getup' : 'loco';
    robot.act(ctl, 0, (t + 1) / 6, { gait: -1, dir: [0, 0] });
    const s = robot.state();
    if (t < 6) { pop = Math.max(pop, s[0].p[2] - pz0); popV = Math.max(popV, s[0].v[2]); }
    feet.forEach((i, k) => { const p = s[i].p; foot[k] += Math.hypot(p[0] - fp[k][0], p[1] - fp[k][1]); fp[k] = p.slice(0, 2); lift = Math.max(lift, p[2] - st[i].p[2]); });
    hs.push(robot.heading());
  }
  const s = robot.state(), r = robotRoot(packRobot(s)), dh = M.wrapAngle(robot.heading() - h0);
  // leave: as app.js leaveRobot (no momentum here: idle)
  const mo = robot.momentum(s), v = W(mo.v);
  const root = [r.p[0], 0, r.p[2]], yaw = M.wrapAngle(r.yaw - OFFSET), rt = -mo.w[2];
  if (process.env.SEED) agent.reset(root, yaw);
  else agent.resetToPose(boneMap.pose(packRobot(s)), root, yaw, boneMap.pose(packRobot(sPrev)), [root[0] - v[0] / 30, 0, root[2] - v[2] / 30], yaw - rt / 30);
  agent.mover.velocity = { x: v[0], z: v[2] }; const rate = -mo.w[2]; agent.mover.previous_yaw = agent.mover.yaw - rate / 30; agent.intent.orientation_yaw = agent.mover.yaw;
  const out = agent.mover.yaw;
  const robotLean = lean(boneMap.pose(packRobot(s)).P, yaw);
  { const want = boneMap.pose(packRobot(s)), got = agent.published()[1]; let e = 0, eb = '';
    want.P.forEach((p, k) => { const d = M.len(M.sub(p, got.P[k])); if (d > e) { e = d; eb = contract.body_names[k]; } });
    if (!process.env.SEED) console.log(`  hand-off mismatch (NN's first pose vs the robot's): max ${(e * 100).toFixed(2)} cm at ${eb}; legs ${(Math.max(...['pelvis', 'thigh_l', 'calf_l', 'foot_l', 'ball_l', 'thigh_r', 'calf_r', 'foot_r', 'ball_r'].map((n) => M.len(M.sub(want.P[B(n)], got.P[B(n)])))) * 100).toFixed(2)} cm`); }
  let nnFeet = [0, 0], fp2 = null, leanMax = -99, leanMin = 99, footUp = 0;
  for (let i = 0; i < NT; i++) {
    agent.setInput(0, 0, false, null); agent.step(lower, upper);
    const P = agent.published()[1].P, f = [P[B('foot_l')], P[B('foot_r')]];
    if (fp2) f.forEach((p, k) => { nnFeet[k] += Math.hypot(p[0] - fp2[k][0], p[2] - fp2[k][2]); });
    fp2 = f; footUp = Math.max(footUp, ...f.map((p) => p[1]));
    const l = lean(P, agent.pubYaw); leanMax = Math.max(leanMax, l); leanMin = Math.min(leanMin, l);
  }
  console.log(`cycle ${c}: NN yaw ${lab(nnYaw)}° · offset ${lab(OFFSET)}° (3.019 rad would be ${lab(M.wrapAngle(yawFromPose - nnYaw))}° off) · entry: pelvis lift ${(pop * 100).toFixed(1)} cm, up ${popV.toFixed(2)} m/s, lowest body ${(low0 * 100).toFixed(1)} cm` +
    ` · idle ${RT} ticks: robot turned ${lab(dh)}°, feet moved ${foot.map((x) => (x * 100).toFixed(0)).join('/')} cm, lifted ${(lift * 100).toFixed(1)} cm · leave yaw ${lab(out)}° · NN after ${lab(agent.pubYaw)}° · NN after leaving: feet moved ${nnFeet.map((x) => (x * 100).toFixed(0)).join('/')} cm, highest foot ${(footUp * 100).toFixed(0)} cm, lean ${leanMin.toFixed(1)}..${leanMax.toFixed(1)}° (robot ${robotLean.toFixed(1)}°)`);
}
