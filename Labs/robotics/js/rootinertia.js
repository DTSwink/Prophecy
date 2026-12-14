// lab/robotics: root inertia after the robot hands back to the NN. A port of the game's "Set Locomotion Root Window
// Smoothing" (Prophecy: ProphecyNNRootWindowSmoothing.h FSample::Filter, applied in ProphecyNNLocomotionManager.cpp,
// Docs/LocomotionRootWindowSmoothing.md): the three factors (Distance, Direction, Orientation; Distance Deceleration
// -1 = Distance) the user set to 1 (off) in the game. Here they start low when the robot hands back to the NN and
// blend to 1 (the game's current values) over a set time, then the filter removes itself (the game's all-one bypass).
//
// Each NN step (30 Hz) the mover's 8-sample future window is filtered in root0's frame, per sample: its distance from
// root0 moves that fraction toward the new prediction (Deceleration when the prediction is shorter), its travel heading
// and facing yaw likewise along the shortest arc. 0 keeps the previous filtered value, 1 takes the prediction. The NN
// reads the filtered window, and the mover advances to the filtered (encoded) root1: position, velocity = that step /
// dt, yaw (as the game does), so the robot's momentum carries into the NN's root instead of the mover's own
// acceleration snapping to the stick. The history starts as the robot's motion coasting (constant velocity / turn rate:
// the game seeds it from the last window the NN saw).
import * as M from './math.js';
import { predictFutureRoots, stepLocomotion, cloneMover } from './mover.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

const smooth01 = (x) => { const t = Math.min(1, Math.max(0, x)); return t * t * (3 - 2 * t); };

// FSample::Filter on a root0-local offset [x, z] and local yaw; s: { dist, dir, ori, init }
export function filterSample(s, off, yaw, f) {
  const len = Math.hypot(off[0], off[1]);
  const heading = len > 1e-8 ? Math.atan2(off[1], off[0]) : (s.init ? s.dir : yaw);
  if (!s.init) { s.dist = len; s.dir = heading; s.ori = yaw; s.init = true; return { x: off[0], z: off[1], yaw }; }
  const df = Math.min(1, f.decel >= 0 && len < s.dist ? f.decel : f.dist);
  s.dist += (len - s.dist) * df;
  s.dir += M.wrapAngle(heading - s.dir) * Math.min(1, f.dir);
  s.ori += M.wrapAngle(yaw - s.ori) * Math.min(1, f.ori);
  let outYaw = yaw;
  if (f.ori < 1) outYaw = s.ori; else s.ori = yaw;
  if (df === 1 && f.dir >= 1) return { x: off[0], z: off[1], yaw: outYaw };
  return { x: s.dist * Math.cos(s.dir), z: s.dist * Math.sin(s.dir), yaw: outYaw };
}

export class RootInertia {
  constructor() { this.st = null; }
  get active() { return !!this.st; }
  stop() { this.st = null; }
  // from: { dist, decel (-1 = dist), dir, ori } at the hand-off, blended to 1 over `blend` s (smoothstep)
  start(agent, from, blend, dt) {
    const m = agent.mover, ym = M.yawMatrix(agent.curYaw), rate = M.wrapAngle(m.yaw - m.previous_yaw) / dt;
    const samples = [];
    for (let i = 1; i <= 8; i++) {  // seed: the robot's motion coasting for the 8 future samples
      const l = M.tr([m.velocity.x * dt * i, 0, m.velocity.z * dt * i], ym);
      const len = Math.hypot(l[0], l[2]);
      samples.push({ dist: len, dir: len > 1e-8 ? Math.atan2(l[2], l[0]) : 0, ori: M.wrapAngle(rate * dt * i), init: true });
    }
    this.st = { from: { ...from }, blend: Math.max(0, blend), t: 0, samples };
  }
  // the factors now (the game's resolved factors: deceleration -1 inherits distance)
  factors() {
    const s = this.st, w = s.blend > 0 ? smooth01(s.t / s.blend) : 1, k = (a) => a + (1 - a) * w;
    const dec = s.from.decel < 0 ? s.from.dist : s.from.decel;
    return { dist: k(s.from.dist), decel: k(dec), dir: k(s.from.dir), ori: k(s.from.ori), w };
  }
  // Agent.rootCtl.future: the filtered window, as world roots
  future(agent, dt) {
    const fut = predictFutureRoots(agent.mover, agent.intent, dt, 8, agent.balance || null), f = this.factors();
    const ym = M.yawMatrix(agent.curYaw), inv = M.transpose(ym), r0 = agent.curRoot;
    return fut.map((p, i) => {
      const l = M.tr([p.x - r0[0], 0, p.z - r0[2]], ym);
      const o = filterSample(this.st.samples[i], [l[0], l[2]], M.wrapAngle(p.yaw - agent.curYaw), f);
      const w = M.tr([o.x, 0, o.z], inv);
      return { x: r0[0] + w[0], z: r0[2] + w[2], yaw: agent.curYaw + o.yaw };
    });
  }
  // Agent.rootCtl.advance: the mover moves to the encoded (filtered, clamped) root1 the NN read, as the game does
  advance(agent, dt) {
    const F = agent.input, mss = agent.rig.mss, m = agent.mover;
    const d = M.tr([F[120] * mss, 0, F[121] * mss], M.transpose(M.yawMatrix(agent.curYaw)));
    const pred = cloneMover(m); stepLocomotion(pred, agent.intent, dt, agent.balance || null);
    m.position.x += d[0]; m.position.z += d[2];
    m.velocity = { x: d[0] / dt, z: d[2] / dt };
    m.previous_yaw = m.yaw; m.yaw += Math.atan2(F[123], F[122]);
    m.distance += Math.hypot(d[0], d[2]); m.response = pred.response;
    this.st.t += dt;
    if (this.factors().w >= 1) this.stop();  // all factors at 1: the game's bypass (no state, the plain mover)
  }
}
registerClasses(RootInertia);
