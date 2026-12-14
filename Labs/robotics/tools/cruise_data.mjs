// lab/robotics: data for the cruise model (js/cruise.js, tools/fit_cruise.py), from the lab's own robot in Jolt.
//   node tools/cruise_data.mjs <out dir> [cruise episodes] [perturbed episodes] [seed]
// Cruising: the robot enters from the NN (idle / walk / run, any facing) as app.js does it (pose as is, 1 s joint limit
// blend), then follows random commands (idle / walk / run segments of 1.5-4 s, any direction) for 60 s; the first 2 s
// and anything around a fall (pelvis < 50 cm, then 3 s) are left out. Perturbed: 2-3 s of cruising, then the bar
// sweeping through it (60-300°/s, either way) or a 20 kg cube at 20 m/s at the torso from any side, then 8 s with the
// command kept (Get Up when the pelvis is below 50 cm): every tick labelled with the time since the hit.
// Writes features.bin (float32, n per sample), labels.json ({ kind, ep, t, getup, cmd } per sample), layout.json.
import fs from 'fs';
import path from 'path';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from '../tests/load.mjs';
import { Policy, Robot, W } from '../js/robot.js';
import { Cylinder } from '../js/cylinder.js';
import { SHAPES } from '../js/scene.js';
import { layout, features } from '../js/cruise.js';

const [out = 'cruise-data', NC = 24, NP = 36, seed0 = 1] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
let seed = Number(seed0);
const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
const pick = (a, w) => { let r = rnd() * w.reduce((x, y) => x + y, 0); for (let i = 0; i < a.length; i++) { r -= w[i]; if (r <= 0) return a[i]; } return a[a.length - 1]; };

const here = new URL('..', import.meta.url);
const rig = JSON.parse(fs.readFileSync(new URL('data/robot/rig.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/robot/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const J = await (await import('../vendor/jolt.mjs')).default();
const robot = new Robot(J, rig, { getup: new Policy(rig.policies.getup, buf('getup.bin')), loco: new Policy(rig.policies.loco, buf('loco.bin')) });
robot.setBar(SHAPES.cylinder);
const park = () => { robot.barCfg = { ...SHAPES.cylinder, x: 1000, z: 1000 }; robot.placeBar(0); };  // far from everything
park();
const { contract, lower, upper } = loadNode(), nn = new Rig(contract), agent = new Agent(nn, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
const boneIndex = Object.fromEntries(contract.body_names.map((n, i) => [n, i]));
const lay = layout(rig), N = lay.length;
fs.writeFileSync(path.join(out, 'layout.json'), JSON.stringify(lay));
const feats = [], labels = [];

function enter() {  // an NN state -> the robot, as app.js toggleRobot does it
  agent.reset([0, 0, 0], rnd() * 2 * Math.PI);
  const gait = pick(['idle', 'walk', 'run'], [0.5, 0.3, 0.2]), a = rnd() * 2 * Math.PI, ticks = 20 + Math.floor(rnd() * 60);
  for (let i = 0; i < ticks; i++) { if (gait === 'idle') agent.setInput(0, 0, false, null); else agent.setInput(Math.sin(a), Math.cos(a), gait === 'run', null); agent.step(lower, upper); }
  const [prev, pose] = agent.published();
  const st = robot.fromPose(pose, prev, 1 / 30, boneIndex, false);
  robot.setState(st); robot.blendLimits(1, st); robot.phase = [1, 0]; robot.anchorFacing(); park();
  for (const c of [...(robot.cubes || [])]) robot.removeCube(c);
  return gait === 'idle' ? { gait: -1, dir: [0, 0] } : { gait: gait === 'run' ? 1 : 0, dir: [Math.sin(a), Math.cos(a)] };
}
function newCmd() {
  const g = pick([-1, 0, 1], [0.3, 0.45, 0.25]), a = rnd() * 2 * Math.PI;
  return { gait: g, dir: g < 0 ? [0, 0] : [Math.cos(a), Math.sin(a)] };
}
let lastCtl = 'loco', lastGait = -1;
function tick(t, cmd, ramp) {  // one 30 Hz robot tick with the app's rules (Get Up below 50 cm, re-anchor on changes)
  const ctl = robot.state()[0].p[2] < 0.5 ? 'getup' : 'loco';
  if (ctl !== lastCtl) robot.anchorFacing(); else if (lastGait >= 0 && cmd.gait < 0) robot.anchorFacing(true);
  lastCtl = ctl; lastGait = cmd.gait;
  robot.act(ctl, 0, Math.min(1, ramp), cmd);
  return ctl;
}
const t0 = performance.now();
// ---- cruising
for (let ep = 0; ep < NC; ep++) {
  let cmd = enter(), next = 1.5 + rnd() * 2.5, quietFrom = 2;
  lastCtl = 'loco'; lastGait = cmd.gait;
  for (let k = 0; k < 60 * 30; k++) {
    const t = k / 30;
    if (t >= next) { cmd = newCmd(); next = t + 1.5 + rnd() * 2.5; }
    const ctl = tick(t, cmd, (k + 1) / 6);
    if (ctl === 'getup') quietFrom = t + 3;
    if (t >= quietFrom) { feats.push(features(rig, robot.state(), robot.local)); labels.push({ kind: 'cruise', ep, t: +t.toFixed(3), cmd: cmd.gait }); }
  }
  console.log(`cruise ${ep + 1}/${NC} · ${labels.length} samples · ${((performance.now() - t0) / 1000).toFixed(0)} s`);
}
// ---- perturbed
for (let ep = 0; ep < NP; ep++) {
  let cmd = enter(); lastCtl = 'loco'; lastGait = cmd.gait;
  const lead = 2 + rnd(), kind = ep % 3 === 2 ? 'cube' : 'bar';
  const cyl = new Cylinder(SHAPES.cylinder); cyl.speed = (60 + rnd() * 240) * (rnd() < 0.5 ? -1 : 1);
  let hitAt = null, getup = false, k = 0;
  const pel = () => W(robot.state()[0].p);  // lab
  for (; k < Math.round((lead + 8) * 30); k++) {
    const t = k / 30;
    if (t >= lead && hitAt === null) {
      if (kind === 'bar') {  // pivot 3 m from the robot, the bar along its line: it sweeps through it within ~0.5-1.5 s
        const p = pel(), a = rnd() * 2 * Math.PI;
        robot.barCfg = { ...SHAPES.cylinder, x: p[0] + 3 * Math.sin(a), z: p[2] + 3 * Math.cos(a) };
        cyl.cfg = robot.barCfg; cyl.yaw = cyl.prevYaw = a + Math.PI / 2 - Math.sign(cyl.speed) * 0.35; robot.placeBar(cyl.yaw);
      } else {
        const p = pel(), a = rnd() * 2 * Math.PI, aim = [p[0], p[1] + 0.35, p[2]], from = [aim[0] + 3 * Math.sin(a), aim[1] + 0.3 * (rnd() - 0.3), aim[2] + 3 * Math.cos(a)];
        const d = aim.map((x, i) => x - from[i]), L = Math.hypot(...d);
        robot.addCube({ p: from, q: [0, 0, 0, 1], v: d.map((x) => x / L * 20), w: [0, 0, 0], size: 0.3, mass: 20, v0: 20 });
      }
      hitAt = t;
    }
    if (kind === 'bar' && hitAt !== null && t - hitAt < 2) { cyl.advance(1 / 30); robot.sweepBar(cyl.prevYaw, cyl.yaw); } else if (kind === 'bar' && hitAt !== null) park();
    const ctl = tick(t, cmd, (k + 1) / 6);
    if (ctl === 'getup') getup = true;
    if (t >= 2) { feats.push(features(rig, robot.state(), robot.local)); labels.push({ kind, ep, t: hitAt === null ? -1 : +(t - hitAt).toFixed(3), getup: ctl === 'getup', fell: getup, cmd: cmd.gait }); }
  }
  console.log(`perturbed ${ep + 1}/${NP} (${kind}${kind === 'bar' ? ' ' + cyl.speed.toFixed(0) + '°/s' : ''}) · fell ${getup} · ${labels.length} samples · ${((performance.now() - t0) / 1000).toFixed(0)} s`);
  park();
}
const arr = new Float32Array(feats.length * N); feats.forEach((f, i) => arr.set(f, i * N));
fs.writeFileSync(path.join(out, 'features.bin'), Buffer.from(arr.buffer));
fs.writeFileSync(path.join(out, 'labels.json'), JSON.stringify(labels));
console.log(`wrote ${feats.length} samples x ${N} features to ${out}`);
