// lab/robotics Attack tab: the game's attack-start inertias, the entry presentation layers that carry the outgoing
// locomotion motion into a new attack (all in lab world space, Unreal FQuat algebra on the lab's row matrices):
//   pelvis  ProphecyAttackStartInertia (Set Attack Start Pelvis Inertia, Blueprint: translation 15 frames x 1,
//           rotation 10 frames x 1): the displayed world pelvis keeps the last published per-tick translation /
//           rotation delta, fading linearly to the attack's own by the window's last 60 Hz tick; the body moves
//           rigidly with it and each leg is re-solved by MoveHip (hip moved, reachable ankle kept, segment lengths
//           kept, the entry knee bend carried). Full attacks only; it never feeds the attack model.
//   core    ProphecyAttackStartFKCore (Set Attack Start FK Core Inertia, Blueprint: hold 0, blend .1, response .25,
//           momentum 1, alpha 1): spine_01..05, neck_01/02, head and the clavicles spring parent-locally from the
//           outgoing local rotation and angular velocity toward the attack's, influence fading (smoothstep) after
//           the hold; descendants follow parent-first.
//   hands   ProphecyAttackStartHands (Set Attack Start Hand Inertia, Blueprint: hold 0, blend .1, reference 1 =
//           spine_05, response 1, momentum 1, alpha 1, both hands, last-attack threshold 0): each wrist springs in
//           spine_05's frame from its outgoing motion; the arm is re-solved to it (ProphecyHandChain::Resolve).
// Foot inertia is not set by the Blueprint (off). Full attacks feed the accepted core and arms back into the attack
// model's state (Set Attack NN Feedback: StartCoreInertia, StartHandInertia); js/attack.js does that.
import * as M from './math.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

const qn = M.quatNormalize, qm = M.quatMul, qrot = M.quatRotate, qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
function qslerp(a, b, t) {
  const raw = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], c = Math.abs(raw);
  let s0, s1;
  if (c < 0.9999) { const o = Math.acos(c), inv = 1 / Math.sin(o); s0 = Math.sin((1 - t) * o) * inv; s1 = Math.sin(t * o) * inv; } else { s0 = 1 - t; s1 = t; }
  if (raw < 0) s1 = -s1;
  return qn([0, 1, 2, 3].map((i) => s0 * a[i] + s1 * b[i]));
}
export function rotVec(d) {  // ProphecyPelvisInertia::RotationVector
  d = qn(d); if (d[3] < 0) d = d.map((x) => -x);
  const s = Math.hypot(d[0], d[1], d[2]), k = s > 1e-12 ? 2 * Math.atan2(s, d[3]) / s : 2;
  return [d[0] * k, d[1] * k, d[2] * k];
}
export function rotInc(v) { const a = M.len(v); if (a <= 1e-12) return [0, 0, 0, 1]; const s = Math.sin(a / 2) / a; return [v[0] * s, v[1] * s, v[2] * s, Math.cos(a / 2)]; }
function between(a, b) {  // FQuat::FindBetweenNormals
  const w = 1 + M.dot(a, b);
  if (w < 1e-6) { const ax = Math.abs(a[0]) > Math.abs(a[2]) ? [-a[1], a[0], 0] : [0, -a[2], a[1]]; return qn([...ax, 0]); }
  const c = M.cross(a, b); return qn([c[0], c[1], c[2], w]);
}
const T = (pose, b) => ({ q: M.matrixToQuat(pose.R[b]), p: pose.P[b] });
const rel = (A, B) => { const qi = qinv(B.q); return { q: qn(qm(qi, A.q)), p: qrot(qi, M.sub(A.p, B.p)) }; };
const comp = (L, P) => ({ q: qn(qm(P.q, L.q)), p: M.add(P.p, qrot(P.q, L.p)) });
const put = (pose, b, t) => { pose.P[b] = t.p; pose.R[b] = M.quatToMatrix(t.q); };
const fade = (c, e) => { const t = e < c.hold ? 0 : c.blend > 0 ? M.clamp((e - c.hold) / c.blend, 0, 1) : 1; return c.alpha * (1 - t * t * (3 - 2 * t)); };
const safeN = (v, fb) => { const n = M.len(v); return n > 1e-12 ? M.scale(v, 1 / n) : fb; };

// ---- MoveHip (ProphecyAttackStartInertiaMath.h): legs given as world {q, p} transforms, modified in place
function moveHip(th, ca, fo, toe, hip, reliablePole = [0, 0, 0]) {
  const oldHip = th.p, oldKnee = ca.p, oldFoot = fo.p;
  if (M.len(M.sub(hip, oldHip)) <= 1e-10) return;
  const upper = M.sub(oldKnee, oldHip), lower = M.sub(oldFoot, oldKnee), L1 = M.len(upper), L2 = M.len(lower);
  if (L1 < 1e-5 || L2 < 1e-5) return;
  const oldAxis = safeN(M.sub(oldFoot, oldHip), M.scale(upper, 1 / L1));
  const radial = M.sub(upper, M.scale(oldAxis, M.dot(upper, oldAxis)));
  let pole = safeN(radial, [0, 0, 0]);
  if (M.len(pole) === 0) {
    const R = M.quatToMatrix(th.q); let ref = M.row(R, 1);
    if (Math.abs(M.dot(ref, oldAxis)) > 0.95) ref = M.row(R, 2);
    pole = safeN(M.sub(ref, M.scale(oldAxis, M.dot(ref, oldAxis))), [0, 0, 0]);
  }
  const delta = M.sub(oldFoot, hip), axis = safeN(delta, oldAxis);
  const D = M.clamp(M.len(delta), Math.abs(L1 - L2) + 1e-5, L1 + L2 - 1e-5);
  const along = (L1 * L1 - L2 * L2 + D * D) / (2 * D), radius = Math.sqrt(Math.max(0, L1 * L1 - along * along));
  const reference = safeN(M.sub(reliablePole, M.scale(oldAxis, M.dot(reliablePole, oldAxis))), [0, 0, 0]);
  if (M.len(reference) > 0 && radius > M.len(radial)) {
    const x = M.clamp(M.len(radial) / radius, 0, 1), follow = x * x * (3 - 2 * x);
    const ang = Math.atan2(M.dot(oldAxis, M.cross(reference, pole)), M.clamp(M.dot(reference, pole), -1, 1));
    pole = M.rotateAroundAxis(reference, oldAxis, ang * follow);
  }
  const cos = M.dot(oldAxis, axis);
  const transport = cos < -1 + 1e-6 ? M.scale(pole, -1) : M.sub(pole, M.scale(M.add(oldAxis, axis), M.dot(pole, axis) / Math.max(1e-6, 1 + cos)));
  const newPole = safeN(M.sub(transport, M.scale(axis, M.dot(transport, axis))), [0, 0, 0]);
  const newUpper = M.add(M.scale(axis, along), M.scale(newPole, radius)), end = M.add(hip, M.scale(axis, D)), knee = M.add(hip, newUpper);
  th.p = hip; th.q = qn(qm(between(M.scale(upper, 1 / L1), safeN(newUpper, [1, 0, 0])), th.q));
  ca.p = knee; ca.q = qn(qm(between(M.scale(lower, 1 / L2), safeN(M.sub(end, knee), [1, 0, 0])), ca.q));
  const shift = M.sub(end, oldFoot); fo.p = end; if (toe) toe.p = M.add(toe.p, shift);
}

export class PelvisEntry {
  constructor(names) { this.legs = [['thigh_l', 'calf_l', 'foot_l', 'ball_l'], ['thigh_r', 'calf_r', 'foot_r', 'ball_r']].map((l) => l.map((n) => names.indexOf(n))); this.e = null; }
  cancel() { this.e = null; }
  get active() { return !!this.e; }
  // prev / cur: the two published locomotion poses (lab world), dt the policy interval
  begin(prev, cur, cfg = { linFrames: 15, lin: 1, angFrames: 10, ang: 1 }, dt = 1 / 30) {
    this.e = null;
    if (!(cfg.linFrames > 1 && cfg.lin) && !(cfg.angFrames > 1 && cfg.ang)) return;
    const P = T(prev, 0), C = T(cur, 0), f = (1 / 60) / dt;
    this.e = { cfg, frame: 0, out: C, delta: M.scale(M.sub(C.p, P.p), f), ang: M.scale(rotVec(qm(C.q, qinv(P.q))), f), bends: [] };
    this.legs.forEach((I, s) => {  // the entry knee bend, thigh-local
      const hip = cur.P[I[0]], knee = cur.P[I[1]], foot = cur.P[I[2]], ax = safeN(M.sub(foot, hip), [0, 0, 1]), up = M.sub(knee, hip);
      this.e.bends[s] = qrot(qinv(M.matrixToQuat(cur.R[I[0]])), safeN(M.sub(up, M.scale(ax, M.dot(up, ax))), [0, 0, 0]));
    });
  }
  weight(frame, win, s) { return win > 1 && frame < win ? s * (1 - (Math.max(1, frame) - 1) / (win - 1)) : 0; }
  // one 60 Hz tick on the authored (attack) pelvis: the corrected pelvis, or null when the entry has retired
  tick(authored) {
    const e = this.e; if (!e) return null;
    e.frame++;
    const L = this.weight(e.frame, e.cfg.linFrames, e.cfg.lin), R = this.weight(e.frame, e.cfg.angFrames, e.cfg.ang);
    if (L === 0 && R === 0) { this.e = null; return null; }
    const out = { p: authored.p, q: authored.q };
    if (L !== 0) out.p = M.add(e.out.p, M.lerp3(M.sub(authored.p, e.out.p), e.delta, L));
    if (R !== 0) out.q = qn(qm(rotInc(M.lerp3(rotVec(qm(authored.q, qinv(e.out.q))), e.ang, R)), e.out.q));
    e.out = out; return out;
  }
  // ApplyPelvis: the pose (lab world) moved from the authored pelvis to the corrected one, legs by MoveHip
  apply(pose, before, after) {
    const rot = qn(qm(after.q, qinv(before.q))), move = (p) => M.add(after.p, qrot(rot, M.sub(p, before.p)));
    const legSet = new Set(this.legs.flat());
    this.legs.forEach((I, s) => {
      const th = T(pose, I[0]), ca = T(pose, I[1]), fo = T(pose, I[2]), to = T(pose, I[3]);
      moveHip(th, ca, fo, to, move(th.p), this.e ? qrot(th.q, this.e.bends[s]) : [0, 0, 0]);
      put(pose, I[0], th); put(pose, I[1], ca); put(pose, I[2], fo); put(pose, I[3], to);
    });
    for (let b = 0; b < pose.P.length; b++) {
      if (legSet.has(b)) continue;
      pose.P[b] = move(pose.P[b]); pose.R[b] = M.quatToMatrix(qn(qm(rot, M.matrixToQuat(pose.R[b]))));
    }
  }
}

const CORE = ['spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head', 'clavicle_l', 'clavicle_r'];
export class CoreEntry {
  constructor(names, parents) { this.names = names; this.parents = parents; this.s = null; }
  cancel() { this.s = null; }
  get active() { return !!this.s; }
  begin(prev, cur, cfg = { hold: 0, blend: 0.1, response: 0.25, momentum: 1, alpha: 1 }, dt = 1 / 30) {
    this.s = null;
    if (!cfg.alpha || !cfg.response || (!cfg.hold && !cfg.blend)) return;
    const joints = [], inSet = new Set();
    for (let b = 0; b < this.names.length; b++) {
      const p = this.parents[b]; if (p < 0) continue;
      const core = CORE.includes(this.names[b]);
      if (!core && !inSet.has(p)) continue;
      const J = { bone: b, parent: p, core };
      if (core) {
        const before = qn(qm(qinv(M.matrixToQuat(prev.R[p])), M.matrixToQuat(prev.R[b]))), after = qn(qm(qinv(M.matrixToQuat(cur.R[p])), M.matrixToQuat(cur.R[b])));
        J.rot = J.accepted = after; J.vel = M.scale(rotVec(qm(after, qinv(before))), cfg.momentum / dt);
      }
      joints.push(J); inSet.add(b);
    }
    this.s = { cfg, joints, elapsed: 0 };
  }
  // a new attack publication (lab world pose, modified in place); elapsed advances by the policy interval
  apply(pose, dt = 1 / 30) {
    const s = this.s; if (!s) return false;
    s.elapsed += dt;
    if (s.elapsed + 1e-6 >= s.cfg.hold + s.cfg.blend) { this.s = null; return false; }
    const W = fade(s.cfg, s.elapsed), Wn = 2 / s.cfg.response, E = Math.exp(-Wn * dt);
    const locals = s.joints.map((J) => rel(T(pose, J.bone), T(pose, J.parent)));
    s.joints.forEach((J, i) => {
      const L = locals[i];
      if (J.core) {
        const goal = L.q, X = rotVec(qm(J.rot, qinv(goal))), V = M.add(J.vel, M.scale(X, Wn));
        J.rot = qn(qm(rotInc(M.scale(M.add(X, M.scale(V, dt)), E)), goal));
        J.vel = M.scale(M.sub(J.vel, M.scale(V, Wn * dt)), E);
        J.accepted = qslerp(goal, J.rot, W); L.q = J.accepted;
      }
      put(pose, J.bone, comp(L, T(pose, J.parent)));
    });
    return true;
  }
}

// ProphecyHandChain::Resolve, world {q, p} transforms (shoulder = upperarm, elbow = lowerarm, wrist = hand)
const plane = (v, axis, fb) => {
  const a = M.sub(v, M.scale(axis, M.dot(v, axis)));
  if (M.len(a) > 1e-12) return M.scale(a, 1 / M.len(a));
  const b = M.sub(fb, M.scale(axis, M.dot(fb, axis)));
  if (M.len(b) > 1e-12) return M.scale(b, 1 / M.len(b));
  return safeN(M.cross(axis, Math.abs(axis[2]) < 0.8 ? [0, 0, 1] : [1, 0, 0]), [0, 1, 0]);
};
const transportPole = (from, to, pole) => { const c = M.dot(from, to); return plane(c < -0.999999 ? pole : M.sub(pole, M.scale(M.add(from, to), M.dot(pole, to) / (1 + c))), to, pole); };
const confidence = (v) => { v = M.clamp(v, 0, 1); return v * v * (3 - 2 * v); };
function resolve(pS, pE, pW, S, E, Wr, target, localUpper, localPole, follow, L2) {
  const hip = S.p, L1 = M.len(localUpper);
  if (L1 < 1e-6 || L2 < 1e-6) { Wr.p = target.p; Wr.q = target.q; return; }
  const delta = M.sub(target.p, hip), axis = safeN(delta, safeN(M.sub(pW.p, pS.p), [1, 0, 0]));
  const dist = M.clamp(M.len(delta), Math.max(1e-6, Math.abs(L1 - L2)), L1 + L2);
  const hinge = (s, w) => {
    const up = qrot(s.q, localUpper), ax = safeN(M.sub(w.p, s.p), safeN(up, [1, 0, 0]));
    const radius = M.len(M.sub(up, M.scale(ax, M.dot(up, ax)))), pole = plane(up, ax, qrot(s.q, localPole));
    return { upper: up, axis: ax, pole, normal: safeN(M.cross(ax, pole), [0, 0, 1]), q: s.q, radius };
  };
  const P = hinge(pS, pW), N = hinge(S, Wr);
  const prior = transportPole(P.axis, axis, P.pole), next = transportPole(N.axis, axis, N.pole);
  const cos = M.clamp(M.dot(prior, next), -1, 1);
  const trust = confidence(N.radius / (L1 * 0.02)) * confidence((1 + M.dot(N.axis, axis)) / 0.05) * confidence((1 + cos) / 0.02);
  const w = follow >= 1 ? 1 : follow * trust, ang = Math.atan2(M.dot(axis, M.cross(prior, next)), cos);
  const pole = M.rotateAroundAxis(prior, axis, ang * w);
  const along = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist);
  const upper = M.add(M.scale(axis, along), M.scale(pole, Math.sqrt(Math.max(0, L1 * L1 - along * along))));
  const newNormal = safeN(M.cross(axis, pole), [0, 0, 1]);
  const frame = (H) => { const sw = between(safeN(H.upper, [1, 0, 0]), safeN(upper, [1, 0, 0])), tw = between(qrot(sw, H.normal), newNormal); return qn(qm(qm(tw, sw), H.q)); };
  S.q = qslerp(frame(P), frame(N), w);
  const oldLower = M.sub(Wr.p, E.p);
  E.p = M.add(hip, upper);
  E.q = qn(qm(between(safeN(oldLower, [1, 0, 0]), safeN(M.sub(M.add(hip, M.scale(axis, dist)), E.p), [1, 0, 0])), E.q));
  Wr.q = target.q; Wr.p = M.add(hip, M.scale(axis, dist));
}
export class HandEntry {
  constructor(names) {
    this.spine = names.indexOf('spine_05');
    this.arms = [['upperarm_l', 'lowerarm_l', 'hand_l'], ['upperarm_r', 'lowerarm_r', 'hand_r']].map((a) => a.map((n) => names.indexOf(n)));
    this.s = null;
  }
  cancel() { this.s = null; }
  get active() { return !!this.s; }
  begin(prev, cur, cfg = { hold: 0, blend: 0.1, response: 1, momentum: 1, alpha: 1, hands: [true, true] }, dt = 1 / 30) {
    this.s = null;
    if (!cfg.alpha || !cfg.response) return;
    const Pf = T(prev, this.spine), F = T(cur, this.spine), hands = [];
    this.arms.forEach((I, s) => {
      if (!cfg.hands[s]) return;
      const acc = I.map((b) => rel(T(cur, b), F)), before = rel(T(prev, I[2]), Pf), after = acc[2];
      const axis = safeN(M.sub(acc[2].p, acc[0].p), [1, 0, 0]);
      hands[s] = { acc, len: M.len(M.sub(acc[1].p, acc[2].p)), p: after.p, q: after.q,
        v: M.scale(M.sub(after.p, before.p), cfg.momentum / dt), w: M.scale(rotVec(qm(after.q, qinv(before.q))), cfg.momentum / dt),
        localUpper: qrot(qinv(acc[0].q), M.sub(acc[1].p, acc[0].p)),
        localPole: qrot(qinv(acc[0].q), plane(M.sub(acc[1].p, acc[0].p), axis, M.row(M.quatToMatrix(acc[0].q), 2))) };
    });
    this.s = { cfg, hands, elapsed: 0 };
  }
  apply(pose, dt = 1 / 30, variableLength = true) {
    const s = this.s; if (!s) return 0;
    s.elapsed += dt;
    if (s.elapsed + 1e-6 >= s.cfg.hold + s.cfg.blend) { this.s = null; return 0; }
    const W = fade(s.cfg, s.elapsed), follow = 1 - W, Wn = 2 / s.cfg.response, E = Math.exp(-Wn * dt), frame = T(pose, this.spine);
    let mask = 0;
    this.arms.forEach((I, side) => {
      const h = s.hands[side]; if (!h) return;
      const goal = I.map((b) => rel(T(pose, b), frame)), g2 = goal[2];
      const X = M.sub(h.p, g2.p), C = M.add(h.v, M.scale(X, Wn));
      h.p = M.add(g2.p, M.scale(M.add(X, M.scale(C, dt)), E)); h.v = M.scale(M.sub(h.v, M.scale(C, Wn * dt)), E);
      const R = rotVec(qm(h.q, qinv(g2.q))), V = M.add(h.w, M.scale(R, Wn));
      h.q = qn(qm(rotInc(M.scale(M.add(R, M.scale(V, dt)), E)), g2.q)); h.w = M.scale(M.sub(h.w, M.scale(V, Wn * dt)), E);
      const target = { q: qslerp(g2.q, h.q, W), p: M.lerp3(g2.p, h.p, W) };
      const len = variableLength ? M.len(M.sub(goal[1].p, goal[2].p)) + (h.len - M.len(M.sub(goal[1].p, goal[2].p))) * W : h.len;
      resolve(h.acc[0], h.acc[1], h.acc[2], goal[0], goal[1], goal[2], target, h.localUpper, h.localPole, follow, len);
      if (M.len(M.sub(goal[2].p, target.p)) > 1e-5) {  // unreachable: the wrist stays on the arm's reach, no outward speed
        const n = safeN(M.sub(target.p, goal[2].p), [0, 0, 0]); h.p = [...goal[2].p];
        const out = M.dot(h.v, n); if (out > 0) h.v = M.sub(h.v, M.scale(n, out));
      }
      h.acc = goal; I.forEach((b, j) => put(pose, b, comp(goal[j], frame)));
      mask |= 1 << side;
    });
    return mask;
  }
}
registerClasses(CoreEntry, HandEntry, PelvisEntry);
