// lab/robotics: root inertia after the robot (js/rootinertia.js), the game's root window smoothing.
//   node tests/rootinertia.mjs
// 1. all factors at 1 = the plain mover, step for step; 2. a hand-off moving at 1.4 m/s with the stick released, and
// one at rest with the stick on run: the root's speed per NN step with and without the filter; 3. no speed jump when
// the filter removes itself.
import { Rig, Agent, STEP } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import { RootInertia } from '../js/rootinertia.js';

const { contract, lower, upper } = loadNode();
const rig = new Rig(contract);
const opts = { horizon: 0.2, sword: false, clampCalf: true, calfLeeway: 0.02 };
function run({ v = [0, 0], stick = null, from = null, blend = 1, steps = 45 }) {
  const a = new Agent(rig, opts), ri = new RootInertia();
  a.rootCtl = { owns: () => ri.active, future: (x, dt) => ri.future(x, dt), advance: (x, dt) => ri.advance(x, dt) };
  a.reset([0, 0, 0], 0);
  for (let i = 0; i < 20; i++) { a.setInput(0, 0, false, null); a.step(lower, upper); }  // settle at idle
  a.mover.velocity = { x: v[0], z: v[1] }; a.mover.previous_yaw = a.mover.yaw;
  if (from) ri.start(a, from, blend, STEP);
  const speed = [], yaw = [];
  for (let i = 0; i < steps; i++) {
    if (stick) a.setInput(stick[0], stick[1], stick[2], null); else a.setInput(0, 0, false, null);
    const p0 = [...a.curRoot]; a.step(lower, upper);
    speed.push(Math.hypot(a.curRoot[0] - p0[0], a.curRoot[2] - p0[2]) / STEP); yaw.push(a.curYaw);
  }
  return { speed, yaw, active: ri.active };
}
const fmt = (a, k = [0, 3, 6, 9, 15, 21, 30, 44]) => k.map((i) => (a[i] ?? NaN).toFixed(2)).join(' ');
let ok = true;
// 1. identity
const plain = run({ v: [0, 1.4] }), ones = run({ v: [0, 1.4], from: { dist: 1, decel: -1, dir: 1, ori: 1 }, blend: 2 });
const idErr = Math.max(...plain.speed.map((s, i) => Math.abs(s - ones.speed[i])));
console.log(`factors 1: max speed difference to the plain mover ${idErr.toExponential(1)} m/s`); if (idErr > 1e-9) ok = false;
// 2. hand-offs
const F = { dist: 0.15, decel: -1, dir: 0.2, ori: 0.2 };
for (const [label, cfg] of [['moving 1.4 m/s, stick released', { v: [0, 1.4] }], ['at rest, stick on run', { stick: [0, 1, true] }], ['moving 1.4 m/s, stick run to the right', { v: [0, 1.4], stick: [1, 0, true] }]]) {
  const a = run(cfg), b = run({ ...cfg, from: F, blend: 1 });
  console.log(`${label}\n  plain   speed at steps 0 3 6 9 15 21 30 44: ${fmt(a.speed)}\n  inertia speed:                            ${fmt(b.speed)}  (filter still on at the end: ${b.active})`);
}
// 3. continuity when it removes itself (blend 1 s = 30 steps): speed change across steps 28..33 vs the plain mover's
const b = run({ v: [0, 1.4], stick: [0, 1, true], from: F, blend: 1 }), a = run({ v: [0, 1.4], stick: [0, 1, true] });
const jump = (s) => Math.max(...[29, 30, 31, 32].map((i) => Math.abs(s[i + 1] - s[i])));
console.log(`speed change per step around the end of the blend: inertia ${jump(b.speed).toFixed(3)} m/s, plain ${jump(a.speed).toFixed(3)} m/s`);
if (jump(b.speed) > 0.25) ok = false;
console.log(ok ? 'PASS' : 'FAIL'); process.exit(ok ? 0 : 1);
