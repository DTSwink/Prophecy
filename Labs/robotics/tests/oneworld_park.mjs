// lab/robotics: the robot parked out of the shared world (js/robot.js park / unpark) across world resets, with the
// characters stepping (the crash after R, Nov 11). node tests/oneworld_park.mjs
import fs from 'fs';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { Policy, Robot } from '../js/robot.js';
import { createSim } from '../js/sim.js';
const here = new URL('..', import.meta.url);
const rig = JSON.parse(fs.readFileSync(new URL('data/robot/rig.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/robot/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const pol = { getup: new Policy(rig.policies.getup, buf('getup.bin')), loco: new Policy(rig.policies.loco, buf(rig.policies.loco.file)) };
const { contract, lower, upper } = loadNode(), nn = new Rig(contract);
const agent = new Agent(nn, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
for (let i = 0; i < 20; i++) { agent.setInput(0, 0, false, null); agent.step(lower, upper); }
const pose = agent.published()[1], boneIndex = Object.fromEntries(contract.body_names.map((n, i) => [n, i]));
const physics = JSON.parse(fs.readFileSync(new URL('data/physics.json', here)));
let sim = await createSim(physics, nn), robot = new Robot(sim.J, rig, pol, sim);
const frames = (n, foe = true) => { for (let k = 0; k < n; k++) { if (foe) sim.setFoePose(pose); sim.step(pose, 1 / 60); } };
sim.reset(pose); frames(30);
console.log('round 1 ok');
for (let round = 2; round <= 4; round++) {
  sim = sim.fresh(); robot = robot.fresh(sim); robot.setRate(sim.hz);
  sim.reset(pose); frames(30);
  if (round === 3) { robot.setState(robot.fromPose(pose, null, 1 / 30, boneIndex)); sim.park(); for (let t = 0; t < 10; t++) robot.act('loco', 0, 1, { gait: -1, dir: [0, 0] }); robot.park(); sim.reset(pose); frames(30); }
  console.log(`round ${round} ok`);
}
console.log('PASS');
