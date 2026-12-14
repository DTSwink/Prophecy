// Closed-loop smoke test: idle, walk, run, turns; reports speed, foot sliding while pinned, pelvis height, cost.
import { Rig, Agent } from '../js/runtime.js';
import { loadNode } from './load.mjs';
const { contract, lower, upper } = loadNode();
const rig = new Rig(contract), a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
const plan = [[30, 0, 0, false], [60, 0, 1, false], [60, 1, 0, false], [90, 0, 1, true], [60, -1, 0, true], [60, 0, -1, true], [45, 0, 0, false]];
let t = 0, cost = 0, n = 0;
for (const [steps, mx, mz, run] of plan) {
  const s0 = a.snapshot(); let slide = 0, pinned = 0, minP = 9, maxP = 0, prevFeet = null;
  for (let i = 0; i < steps; i++) {
    const yaw = Math.hypot(mx, mz) > 0 ? Math.atan2(mx, mz) : null;
    a.setInput(mx, mz, run, yaw);
    const t0 = performance.now(); a.step(lower, upper); cost += performance.now() - t0; n++;
    const w = a.published()[1], feet = [w.P[19], w.P[23]], pel = w.P[0][1];
    minP = Math.min(minP, pel); maxP = Math.max(maxP, pel);
    if (prevFeet) for (let k = 0; k < 2; k++) if (a.pin[k] > 0.9) { pinned++; slide += Math.hypot(feet[k][0] - prevFeet[k][0], feet[k][2] - prevFeet[k][2]); }
    prevFeet = feet; t++;
  }
  const dx = a.curRoot[0] - s0.curRoot[0], dz = a.curRoot[2] - s0.curRoot[2];
  console.log(`${run ? 'run ' : 'walk'} (${mx},${mz}) ${steps} steps: speed ${(Math.hypot(dx, dz) / (steps / 30)).toFixed(2)} m/s, yaw ${(a.curYaw * 180 / Math.PI).toFixed(0)}, pelvis ${minP.toFixed(3)}-${maxP.toFixed(3)} m, pinned-foot slide ${(pinned ? 1000 * slide / pinned : 0).toFixed(1)} mm/step`);
}
console.log('NN step cost', (cost / n).toFixed(2), 'ms (lower + upper + decode excluded)');
const t1 = performance.now(); for (let i = 0; i < 300; i++) a.published(); console.log('decode pair', ((performance.now() - t1) / 300).toFixed(3), 'ms');
