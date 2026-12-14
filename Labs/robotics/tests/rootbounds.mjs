// lab/robotics: Set Root Pelvis Bounds (pose-preserving root translation) and Set Root Velocity Limits (js/runtime.js
// boundToPelvis / translateRoot, buildInput's window scaling). node tests/rootbounds.mjs
import * as M from '../js/math.js';
import { Rig, Agent, STEP, ROOT_LIMITS } from '../js/runtime.js';
import { loadNode } from './load.mjs';
const { contract, lower, upper } = loadNode(), rig = new Rig(contract);
let ok = true; const check = (c, msg) => { console.log((c ? 'ok   ' : 'FAIL ') + msg); if (!c) ok = false; };
const maxDiff = (A, B) => Math.max(...A.P.map((p, i) => M.len(M.sub(p, B.P[i]))), ...A.R.map((r, i) => Math.max(...r.map((x, k) => Math.abs(x - B.R[i][k])))));
// 1. translateRoot keeps every world pose
{
  const a = new Agent(rig, { rootLimits: ROOT_LIMITS }); a.reset([0, 0, 0], 0.7);
  for (let i = 0; i < 40; i++) { a.setInput(i < 20 ? 0.6 : 0, i < 20 ? 0.8 : 0, false, null); a.step(lower, upper); }
  const before = a.published(), root = [...a.curRoot];
  a.translateRoot([0.3, 0, -0.25]);
  const after = a.published();
  check(maxDiff(before[1], after[1]) < 1e-9 && maxDiff(before[0], after[0]) < 1e-9, `translateRoot: published poses unchanged (max ${maxDiff(before[1], after[1]).toExponential(1)}), root moved (${(a.curRoot[0] - root[0]).toFixed(2)}, ${(a.curRoot[2] - root[2]).toFixed(2)}) m`);
  let jump = 0, prev = a.published()[1];
  for (let i = 0; i < 30; i++) { a.setInput(0, 0, false, null); a.step(lower, upper); const cur = a.published()[1]; jump = Math.max(jump, M.len(M.sub(cur.P[0], prev.P[0]))); prev = cur; }
  check(jump < 0.08 && a.published()[1].P.every((p) => p.every(Number.isFinite)), `the NN goes on from it: pelvis step at most ${(jump * 100).toFixed(1)} cm per 30 Hz step, finite`);
}
// 2. boundToPelvis: outside the 20 cm circle the root moves onto it; inside, nothing
{
  const a = new Agent(rig, { rootLimits: ROOT_LIMITS }); a.reset([1, 0, 2], 0);
  for (let i = 0; i < 10; i++) { a.setInput(0, 0, false, null); a.step(lower, upper); }
  const pelvis = [a.curRoot[0] + 0.5, 0.9, a.curRoot[2] - 0.3], pose = a.published()[1];
  const d = a.boundToPelvis(pelvis, 0.2), dist = Math.hypot(a.curRoot[0] - pelvis[0], a.curRoot[2] - pelvis[2]);
  check(d && Math.abs(dist - 0.2) < 1e-9 && maxDiff(pose, a.published()[1]) < 1e-9, `pelvis 58 cm away: root moved ${(Math.hypot(d[0], d[2]) * 100).toFixed(1)} cm, now ${(dist * 100).toFixed(1)} cm from it, pose unchanged`);
  check(a.boundToPelvis([a.curRoot[0] + 0.1, 0.9, a.curRoot[2]], 0.2) === null, 'pelvis 10 cm away: no correction');
}
// 3. velocity limits: a magic push of 20 m/s and 30 rad/s; the root moves at most 9 m/s and 800 deg/s
{
  const a = new Agent(rig, { rootLimits: ROOT_LIMITS }), b = new Agent(rig, {}); a.reset([0, 0, 0], 0); b.reset([0, 0, 0], 0);
  for (const x of [a, b]) for (let i = 0; i < 10; i++) { x.setInput(0, 0, false, null); x.step(lower, upper); }
  let vmax = 0, wmax = 0, vfree = 0;
  for (let i = 0; i < 6; i++) for (const x of [a, b]) {
    x.magic = { v: [20, 0, 0], yaw: 30 }; const r0 = [...x.curRoot], y0 = x.curYaw;
    x.setInput(0, 0, false, null); x.step(lower, upper);
    const v = Math.hypot(x.curRoot[0] - r0[0], x.curRoot[2] - r0[2]) / STEP, w = Math.abs(M.wrapAngle(x.curYaw - y0)) / STEP;
    if (x === a) { vmax = Math.max(vmax, v); wmax = Math.max(wmax, w); } else vfree = Math.max(vfree, v);
  }
  check(vmax <= 9 + 1e-6 && wmax <= ROOT_LIMITS.ang + 1e-6 && vfree > 15, `push 20 m/s, 30 rad/s: limited root ${vmax.toFixed(2)} m/s, ${(wmax * 180 / Math.PI).toFixed(0)} deg/s (unlimited ${vfree.toFixed(1)} m/s)`);
  const quiet = new Agent(rig, { rootLimits: ROOT_LIMITS }), plain = new Agent(rig, {}); quiet.reset([0, 0, 0], 0); plain.reset([0, 0, 0], 0);
  for (let i = 0; i < 60; i++) for (const x of [quiet, plain]) { x.setInput(0.3, 1, true, null); x.step(lower, upper); }
  check(quiet.curRoot.every((v, k) => v === plain.curRoot[k]) && quiet.limited === null, 'running at the stick: limits never bind, identical to no limits');
}
console.log(ok ? 'PASS' : 'FAIL'); if (!ok) process.exitCode = 1;
