// lab/robotics: the robot's robustness on an engine (the benchmark's mixed suite, small): RUNS runs of 20 s in the lab's
// shared world at 240 Hz, a random command every 3 s (idle / walk / run, a random direction), falls counted (pelvis
// under 50 cm at any time: Get Up took over). JOLT=<path to a jolt .mjs> compares another build (default vendor/jolt.mjs).
//   node tests/robot_falls.mjs [runs]
import fs from 'fs';
import { pathToFileURL } from 'url';
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { Policy, Robot } from '../js/robot.js';
import { rng } from '../js/attack.js';

const RUNS = +(process.argv[2] || 12);
const here = new URL('..', import.meta.url);
const rig = JSON.parse(fs.readFileSync(new URL('data/robot/rig.json', here)));
const buf = (f) => { const b = fs.readFileSync(new URL('data/robot/' + f, here)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const pol = { getup: new Policy(rig.policies.getup, buf('getup.bin')), loco: new Policy(rig.policies.loco, buf(rig.policies.loco.file)) };
const { contract, lower, upper } = loadNode(), nn = new Rig(contract);
const agent = new Agent(nn, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
for (let i = 0; i < 20; i++) { agent.setInput(0, 0, false, null); agent.step(lower, upper); }
const pose = agent.published()[1], boneIndex = Object.fromEntries(contract.body_names.map((n, i) => [n, i]));
if (process.env.JOLT) {  // another engine build for the characters' world (js/jolt.js reads vendor/jolt.mjs): swap the module
  const mod = await import(pathToFileURL(process.env.JOLT).href); const jolt = await import('../js/jolt.js'); jolt.__set && jolt.__set(mod);
}
const { createSim } = await import('../js/sim.js');
const physics = JSON.parse(fs.readFileSync(new URL('data/physics.json', here)));
let falls = 0, getupTicks = 0, ticks = 0;
for (let run = 0; run < RUNS; run++) {
  const sim = await createSim(physics, nn); sim.park();
  const robot = new Robot(sim.J, rig, pol, sim), rand = rng(1000 + run);
  robot.setState(robot.fromPose(pose, null, 1 / 30, boneIndex)); robot.phase = [1, 0]; robot.anchorFacing();
  let cmd = { gait: -1, dir: [1, 0] }, fell = false;
  for (let t = 0; t < 600; t++) {
    if (t % 90 === 0) { const g = Math.floor(rand() * 3) - 1, a = rand() * 2 * Math.PI; cmd = { gait: g, dir: [Math.cos(a), Math.sin(a)] }; if (g < 0) robot.anchorFacing(true); }
    const z = robot.state()[0].p[2]; if (z < 0.5) { fell = true; getupTicks++; }
    robot.act(z < 0.5 ? 'getup' : 'loco', 0, Math.min(1, (t + 1) / 6), cmd); ticks++;
  }
  if (fell) falls++;
}
console.log(`${process.env.JOLT ? process.env.JOLT : 'vendor/jolt.mjs'}: ${falls} / ${RUNS} runs fell (Get Up ${(getupTicks / ticks * 100).toFixed(1)}% of the time)`);
