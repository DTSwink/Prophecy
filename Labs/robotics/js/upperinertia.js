// lab/robotics Attack tab: the game's dodge return (ProphecyUpperBodyInertia: BeginDodge / ApplyDodge, with Begin,
// Spring, BlendRotation, Apply and ApplyArms), the Blueprint's Set Dodge Upper Body Inertia at tick 5: response
// .25 s, hold 0, blend .3 s, momentum 1, hands root-local, alpha 1. After a dodge, each core joint (spine to head,
// clavicles) keeps its outgoing world angular velocity in a critically damped spring that follows the NN's pose, the
// arms (upper arm, forearm, hand) the same in the root frame; the spring hands over to the NN with a smoothstep over
// the blend. Poses are lab world poses (P, R rows); rotations go through Unreal FQuat algebra (M.matrixToQuat).
import * as M from './math.js';
import { rotVec, rotInc } from './startinertia.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

const qn = M.quatNormalize, qm = M.quatMul, qr = M.quatRotate, qi = (q) => [-q[0], -q[1], -q[2], q[3]];
const smooth = (t) => t * t * (3 - 2 * t);
export const BP_DODGE_INERTIA = { response: 0.25, hold: 0, blend: 0.3, momentum: 1 };
function spring(m, target, response, dt) {  // a critically damped rotational spring (world or frame-local)
  if (dt <= 0) return;
  const W = 2 / response, E = Math.exp(-W * dt), X = rotVec(qm(m.q, qi(target))), C = M.add(m.w, M.scale(X, W));
  m.q = qn(qm(rotInc(M.scale(M.add(X, M.scale(C, dt)), E)), target));
  m.w = M.scale(M.sub(m.w, M.scale(C, W * dt)), E);
}
// the fading offset kept on one continuous branch across 180 degrees
function blendRotation(inertial, goal, alpha, st) {
  const short = rotVec(qm(inertial, qi(goal))), ang = M.len(short);
  const axis = ang > 1e-8 ? M.scale(short, 1 / ang) : (M.len(st.v) > 1e-12 ? M.scale(st.v, 1 / M.len(st.v)) : [0, 0, 0]);
  const turns = Math.round((M.dot(st.v, axis) - ang) / (2 * Math.PI));
  st.v = M.scale(axis, ang + turns * 2 * Math.PI);
  if (alpha <= 0) return inertial;
  if (alpha >= 1) return goal;
  return qn(qm(rotInc(M.scale(st.v, 1 - alpha)), goal));
}
const T = (pose, b) => ({ q: M.matrixToQuat(pose.R[b]), p: [...pose.P[b]] });
const rel = (A, B) => { const iq = qi(B.q); return { q: qn(qm(iq, A.q)), p: qr(iq, M.sub(A.p, B.p)) }; };
const comp = (L, P) => ({ q: qn(qm(P.q, L.q)), p: M.add(P.p, qr(P.q, L.p)) });
const ARMS = [['upperarm_l', 'lowerarm_l', 'hand_l'], ['upperarm_r', 'lowerarm_r', 'hand_r']];

export class DodgeReturn {
  constructor(rig, cfg = BP_DODGE_INERTIA) {
    this.rig = rig; this.cfg = { ...cfg }; this.s = null;
    this.core = rig.coreIndex.slice().sort((a, b) => a - b);  // parent order
    const spine = rig.names.indexOf('spine_01');
    this.under = rig.names.map((_, i) => { for (let p = i; p >= 0; p = rig.parents[p]) if (p === spine) return true; return false; });
    this.arms = ARMS.map((a) => a.map((n) => rig.names.indexOf(n)));
  }
  get active() { return !!this.s; }
  cancel() { this.s = null; }
  duration() { const c = this.cfg; return c.response > 0 ? c.hold + c.blend : 0; }
  // the dodge's last two published poses (world), their roots (frames: { q, p }), one policy step apart
  begin(prev, cur, prevRoot, root, dt = 1 / 30, ageTicks = 2) {
    this.s = null;
    const c = this.cfg; if (this.duration() <= 0 || dt <= 0) return false;
    const joints = this.core.map((b) => { const q = M.matrixToQuat(cur.R[b]), p = M.matrixToQuat(prev.R[b]); return { b, q, w: M.scale(rotVec(qm(q, qi(p))), c.momentum / dt), off: { v: [0, 0, 0] } }; });
    const arms = this.arms.map((bones) => {
      const m = bones.map((b) => {
        const lq = qn(qm(qi(root.q), M.matrixToQuat(cur.R[b]))), lp = qn(qm(qi(prevRoot.q), M.matrixToQuat(prev.R[b])));
        return { q: lq, w: M.scale(rotVec(qm(lq, qi(lp))), c.momentum / dt), off: { v: [0, 0, 0] } };
      });
      const up = T(cur, bones[0]), fa = T(cur, bones[1]);
      return { bones, m, localLower: qr(qi(fa.q), M.sub(cur.P[bones[2]], fa.p)), rest: M.len(M.sub(cur.P[bones[2]], fa.p)), upLen: M.len(M.sub(fa.p, up.p)) };
    });
    this.s = { joints, arms, elapsed: ageTicks / 60, dt };
    return true;
  }
  alpha() { const c = this.cfg, s = this.s, t = s.elapsed < c.hold ? 0 : c.blend > 0 ? M.clamp((s.elapsed - c.hold) / c.blend, 0, 1) : 1; return smooth(t); }
  // one publication: the NN's new world pose (modified in place); root: its root frame { q, p }; dt: the step
  apply(pose, root, dt = 1 / 30) {
    const s = this.s; if (!s) return false;
    if (s.done) { this.s = null; return false; }  // the final interval: both endpoints vanilla NN
    const c = this.cfg, before = { P: pose.P.map((p) => [...p]), R: pose.R.map((r) => [...r]) }, a = this.alpha(), par = this.rig.parents;
    const local = pose.P.map((_, b) => (par[b] >= 0 ? rel(T(before, b), T(before, par[b])) : null));
    // the core in parent order: the spring's world rotation, FK attachment offsets kept
    const out = pose.P.map((_, b) => T(before, b));
    for (const j of s.joints) {
      const b = j.b, p = par[b], goal = M.matrixToQuat(before.R[b]);
      spring(j, goal, c.response, dt);
      out[b] = { q: blendRotation(j.q, goal, a, j.off), p: M.add(out[p].p, qr(out[p].q, local[b].p)) };
    }
    // the other bones under spine_01 re-attached with the NN's local transforms
    for (let b = 0; b < pose.P.length; b++) if (this.under[b] && !this.core.includes(b) && par[b] >= 0) out[b] = comp(local[b], out[par[b]]);
    // the arms in the root frame (rest forearm length on the goal hand)
    for (const A of s.arms) {
      const g = A.bones.map((b) => ({ ...out[b] }));
      const lower = M.sub(g[2].p, g[1].p), ln = M.len(lower);
      g[2].p = M.add(g[1].p, M.scale(ln > 1e-12 ? M.scale(lower, 1 / ln) : M.safeNormal(qr(g[1].q, A.localLower)), A.rest));
      for (let k = 0; k < 3; k++) spring(A.m[k], qn(qm(qi(root.q), g[k].q)), c.response, dt);
      const goalElbow = rel(g[1], g[0]), goalWrist = rel(g[2], g[1]);
      const localElbow = qn(qm(qi(A.m[0].q), A.m[1].q)), localWrist = qn(qm(qi(A.m[1].q), A.m[2].q));
      const c0 = { q: blendRotation(qn(qm(root.q, A.m[0].q)), g[0].q, a, A.m[0].off), p: g[0].p };
      const c1 = comp({ q: blendRotation(localElbow, goalElbow.q, a, A.m[1].off), p: goalElbow.p }, c0);
      const c2 = comp({ q: blendRotation(localWrist, goalWrist.q, a, A.m[2].off), p: goalWrist.p }, c1);
      [c0, c1, c2].forEach((x, k) => { out[A.bones[k]] = x; });
      // the bones under the hand (none in the 25-bone pose) would follow here
    }
    for (let b = 0; b < pose.P.length; b++) if (this.under[b]) { pose.P[b] = out[b].p; pose.R[b] = M.quatToMatrix(out[b].q); }
    s.elapsed += dt;
    if (s.elapsed + 1e-6 >= this.duration()) s.done = true;
    return true;
  }
}
registerClasses(DodgeReturn);
