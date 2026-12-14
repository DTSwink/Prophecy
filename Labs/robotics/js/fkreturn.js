// lab/robotics Attack tab: the game's attack FK return, the accepted upper-body hand-off from an attack back to the
// locomotion NN (ProphecyFKReturnMath.h FCurve, ProphecyFKReturnLibrary.cpp PrepareForAttack / Begin / Apply,
// ProphecyFKReturnData.h: canonical M_Neutral_Stand_Idle_Loop frame 0 and the accepted per-attack profiles; a port
// of the Attack Recovery Lab's recovery.js). The 16 descendants of spine_01 return parent-locally from the attack's
// last pose toward idle with the outgoing angular momentum (world inertia: corrections about fixed world axes), and
// the upper NN takes over progressively (per attack Hold / Trim from the Blueprint's Set Attack FK Return). The
// accepted mixture is the next upper NN input (js/attack.js re-encodes it).
//
// Frames: the lab's bones are row matrices in the training frame; quaternions here follow Unreal's FQuat algebra on
// them (M.matrixToQuat). The idle data (Unreal component convention, cm) crosses as the physics shapes do:
// S R S and (x, -y, z) / 100. Run in lab world space (the game runs in component space and corrects world inertia
// by the component's turn since the hand-off, FrameDelta: identity here, the same thing).
import * as M from './math.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

const IDLE = [  // name, parent, group, Q (x, y, z, w), P (cm): ProphecyFKReturnData.h Bones
  ['spine_01', 'pelvis', 0, [0.00007200956387, 0.002019692201, -0.0001966475611, 0.9999979385], [6.749368909, -0.6387741533, 1.393254151e-7]],
  ['spine_02', 'spine_01', 0, [0.01596959687, -0.0008705378072, 0.02796463280, 0.9994809620], [7.259905973, 0.4851273810, 0.01273798872]],
  ['spine_03', 'spine_02', 0, [0.01326522221, -0.00002148557077, -0.006292501587, 0.9998922131], [5.994385692, 0.06015554587, 0.009516948612]],
  ['spine_04', 'spine_03', 0, [0.01789837655, -0.00009758426533, 0.01778815806, 0.9996815593], [8.108217894, 0.04412289001, 0.008780788606]],
  ['spine_05', 'spine_04', 0, [0.02213346103, -0.004415347245, 0.002514658034, 0.9997421123], [10.02846982, 0.01856068593, 0.004565561064]],
  ['clavicle_l', 'spine_05', 1, [0.07370914478, -0.7491268086, 0.01067466792, -0.6582264338], [4.357459305, -0.1465726052, -2.322321033]],
  ['upperarm_l', 'clavicle_l', 2, [-0.01476667743, 0.5419363236, 0.05191732528, 0.8386844208], [15.51109115, 8.593830050e-7, -0.000006549107566]],
  ['lowerarm_l', 'upperarm_l', 3, [-0.03920615139, 0.009288448023, 0.2303455004, 0.9722744226], [26.65135587, -2.300422630e-7, 0.000001003503212]],
  ['hand_l', 'lowerarm_l', 7, [-0.6600725176, -0.003418297621, 0.00004290398551, -0.7511941060], [22.34914762, 8.747234631e-7, 2.252370970e-7]],
  ['clavicle_r', 'spine_05', 1, [0.7540397404, 0.07467474894, -0.6522214160, -0.02133017144], [4.357473513, -0.1465728666, 2.322320895]],
  ['upperarm_r', 'clavicle_r', 2, [-0.1358083084, 0.5099821928, 0.04837901846, 0.8480175334], [-15.51110000, -6.466506768e-7, 0.000003200675654]],
  ['lowerarm_r', 'upperarm_r', 3, [-0.03900267157, 0.01010883349, 0.2506906254, 0.9672284184], [-26.65136530, -0.000001817713305, 0.000005113692926]],
  ['hand_r', 'lowerarm_r', 7, [0.6162170520, 0.01327015692, -0.03926051566, 0.7864852571], [-22.34915143, 5.643585710e-7, -6.385213774e-7]],
  ['neck_01', 'spine_05', 4, [0.1187000435, -0.008859982333, -0.1251551872, -0.9849710552], [11.31382663, 0.1528609985, -4.210173200e-8]],
  ['neck_02', 'neck_01', 5, [-2.325143392e-8, -9.494837500e-9, 0.05043028964, -0.9987275834], [4.562676317, 6.072245873e-7, -5.583834436e-8]],
  ['head', 'neck_02', 6, [0.08548575724, -0.01022301515, 0.03874824015, -0.9955331482], [5.391381890, 4.038130746e-7, 4.149772227e-8]],
];
const W7 = [0.31, 1, 1, 0.36, 1, 1, 1];
// Attack, Duration, Easing, Inertia, InertiaHold, InertiaDecay, AngleTimeSeconds, WorldInertia, Weights, UpperArmTwistRemoval
export const FK_PROFILES = {
  headbutt: [0.23, 0.87, 0.25, 0.05, 0.8, 0.29, true, W7, 0], hookl: [0.25, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0],
  hookr: [0.28, 0, 0.1, 0.05, 0.8, 0.29, true, W7, 0], jabl: [0.24, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0],
  jabr: [0.23, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0], kickl: [0.23, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0],
  kickr: [0.22, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0], overl: [0.22, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0],
  overr: [0.22, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0], pike: [0.28, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0],
  slashl: [0.28, 0, 0, 0.05, 0.8, 0.29, true, W7, 0], slashld: [0.39, 0, 0.18, 0.08, 0.8, 0.29, true, W7, 0.98],
  slashlu: [0.32, 0.87, 0.58, 0.05, 0.8, 0.29, true, W7, 0], slashr: [0.28, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0],
  slashrd: [0.27, 0.87, 1, 0.15, 0.8, 0.29, true, W7, 0], slashru: [0.28, 0.87, 1, 0.05, 0.8, 0.29, true, W7, 0],
  // the Blueprint's Set Parry FK Return (tick 5): ReturnTime .28, Easing 0, Inertia .7, InertiaHold .05, InertiaDecay .8,
  // SpineAngleTime .29, WorldInertia, BoneInertia (spine 0, clavicle .19, upper arm 1, lower arm .63, neck / head 1)
  parry: [0.28, 0, 0.7, 0.05, 0.8, 0.29, true, [0, 0.19, 1, 0.63, 1, 1, 1], 0],
};
// the Blueprint's Set Attack FK Return (tick 5): per attack (Alpha Hold, Trim); coefficient 1
export const BP_FK_TIMING = {
  headbutt: [0.1, 0.34], hookl: [0.1, 0.34], hookr: [0.1, 0.1], jabl: [0.1, 0.34], jabr: [0.1, 0.34], kickl: [0.1, 0.34], kickr: [0.1, 0.34],
  overl: [0.1, 0.34], overr: [0.1, 0.34], pike: [0.1, 0.34], slashl: [0.11, 0.05], slashld: [0.17, 0], slashlu: [0.14, 0.16],
  slashr: [0.1, 0.34], slashrd: [0.1, 0.34], slashru: [0.1, 0.07], parry: [0.1, 0.34],
};
const GROUPS = 7, N = 16;
// ---- quaternion helpers (Unreal FQuat semantics)
const qn = M.quatNormalize, qm = M.quatMul, qrot = M.quatRotate;
const qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
function qslerp(a, b, t) {  // FQuat::Slerp (shortest, normalized)
  const raw = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], cosom = Math.abs(raw);
  let s0, s1;
  if (cosom < 0.9999) { const o = Math.acos(cosom), inv = 1 / Math.sin(o); s0 = Math.sin((1 - t) * o) * inv; s1 = Math.sin(t * o) * inv; }
  else { s0 = 1 - t; s1 = t; }
  if (raw < 0) s1 = -s1;
  return qn([0, 1, 2, 3].map((i) => s0 * a[i] + s1 * b[i]));
}
class Arc {
  constructor() { this.axis = [0, 0, 0]; this.half = 0; }
  set(q, rate = 1) {
    q = qn(q); if (q[3] < 0) q = q.map((x) => -x);
    const n = Math.hypot(q[0], q[1], q[2]);
    if (n < 1e-8) { this.axis = [0, 0, 0]; this.half = 0; return this; }
    this.axis = [q[0] / n, q[1] / n, q[2] / n]; this.half = Math.atan2(n, q[3]) * rate; return this;
  }
  setRate(v) { const n = M.len(v); this.axis = n > 1e-10 ? M.scale(v, 1 / n) : [0, 0, 0]; this.half = n * 0.5; return this; }
  at(t) {
    if (this.half === 0 || t === 0) return [0, 0, 0, 1];
    const s = Math.sin(this.half * t), c = Math.cos(this.half * t);
    return [this.axis[0] * s, this.axis[1] * s, this.axis[2] * s, c];
  }
}
function swing(a, b) {
  const la = M.len(a), lb = M.len(b);
  if (la < 1e-8 || lb < 1e-8) return [0, 0, 0, 1];
  a = M.scale(a, 1 / la); b = M.scale(b, 1 / lb);
  const d = M.dot(a, b);
  if (d < -0.999999) {
    let ax = M.cross(a, [1, 0, 0]); if (M.dot(ax, ax) < 1e-10) ax = M.cross(a, [0, 1, 0]);
    ax = M.safeNormal(ax); return [ax[0], ax[1], ax[2], 0];
  }
  const c = M.cross(a, b); return qn([c[0], c[1], c[2], 1 + d]);
}
function blendOffset(a, b, t) {
  if (t <= 0) return a; if (t >= 1) return b;
  const la = M.len(a), lb = M.len(b);
  if (la < 1e-7 || lb < 1e-7) return M.lerp3(a, b, t);
  return M.scale(qrot(qslerp([0, 0, 0, 1], swing(a, b), t), M.scale(a, 1 / la)), la + (lb - la) * t);
}
function removeAxialInertia(base, cand, axis, amount) {
  const d = qm(qinv(base), cand), along = M.dot([d[0], d[1], d[2]], axis), n2 = along * along + d[3] * d[3];
  if (n2 < 1e-16) return cand;
  const sc = (d[3] < 0 ? -1 : 1) / Math.sqrt(n2), twist = [axis[0] * along * sc, axis[1] * along * sc, axis[2] * along * sc, d[3] * sc];
  const removed = amount >= 1 ? twist : qslerp([0, 0, 0, 1], twist, amount);
  return qn(qm(cand, qinv(removed)));
}
// lab pose (world P, row R) -> world quats and parent-locals
function quats(pose) { return pose.R.map((r) => M.matrixToQuat(r)); }
function local(pose, Q, b, p) { const qi = qinv(Q[p]); return { q: qn(qm(qi, Q[b])), t: qrot(qi, M.sub(pose.P[b], pose.P[p])) }; }

export class FKReturn {
  constructor(names, parents) {
    this.names = names; this.parents = parents; this.active = null;
    this.idle = IDLE.map(([n, pn, g, q, p]) => {
      const idx = names.indexOf(n);
      if (idx < 0 || names[parents[idx]] !== pn) throw new Error('FK return: skeleton mismatch at ' + n);
      return { index: idx, parent: parents[idx], group: g, q: M.matrixToQuat(M.mirrorY(M.quatToMatrix(q))), p: [p[0] / 100, -p[1] / 100, p[2] / 100] };
    });
  }
  cancel() { this.active = null; }
  // Begin: the attack's last two published poses (lab world), one policy step apart
  begin(attack, prev, cur, timing = null, dt = 1 / 30, ageTicks = 2) {
    this.active = null;
    const key = attack.toLowerCase(), P = FK_PROFILES[key];
    if (!P) return false;
    const [Duration, Easing, Inertia, InertiaHold, InertiaDecay, AngleTime, WorldInertia, Weights, Twist] = P;
    const [hold, trim] = timing || BP_FK_TIMING[key] || [0.1, 0.34];
    if (trim >= 1) return false;
    const c = { easing: Easing, coefficient: 1, inertiaHold: InertiaHold, inertiaDecay: InertiaDecay, world: WorldInertia, twist: Twist,
      decay: new Array(GROUPS).fill(0), source: [...Array(GROUPS).keys()], bones: [] };
    for (let g = 0; g < GROUPS; g++) {
      const I = Inertia * Weights[g]; c.decay[g] = I > 0 ? 1 / (0.025 + 0.45 * I) : 0;
      for (let e = 0; e < g; e++) if (c.decay[e] === c.decay[g]) { c.source[g] = e; break; }
    }
    const Qp = quats(prev), Qc = quats(cur);
    this.idle.forEach((d, j) => {
      const A = local(prev, Qp, d.index, d.parent), Z = local(cur, Qc, d.index, d.parent);
      const parentSlot = this.idle.findIndex((x) => x.index === d.parent);
      const B = { index: d.index, parent: d.parent, parentSlot, group: d.group, start: Z.q, offset: Z.t };
      B.ret = new Arc().set(qm(qinv(B.start), d.q));
      B.offRet = new Arc().set(swing(B.offset, d.p));
      B.vel = new Arc().set(qm(qinv(A.q), B.start), 1 / dt);
      B.offVel = new Arc().set(swing(A.t, B.offset), 1 / dt);
      c.bones.push(B);
    });
    c.startPelvis = Qc[c.bones[0].parent];
    const angleDeg = 2 * c.bones[0].ret.half * 180 / Math.PI;
    c.invDuration = 1 / (Duration + AngleTime * angleDeg / 90);
    this.winding(c, key, cur, Qc);
    // world angular rates of the published poses (the game seeds them from the presented interval)
    const rate = (j) => { let d = qn(qm(Qc[j], qinv(Qp[j]))); if (d[3] < 0) d = d.map((x) => -x); const n = Math.hypot(d[0], d[1], d[2]), ang = 2 * Math.atan2(n, d[3]); return n > 1e-12 ? M.scale([d[0], d[1], d[2]], ang / (n * dt)) : [0, 0, 0]; };
    const baseRate = [], retRate = [];
    c.bones.forEach((B, j) => {
      const End = Qc[B.index], idleRate = M.scale(B.ret.axis, 2 * B.ret.half * (1 - Easing) * c.invDuration), v = rate(B.index);
      const pb = B.parentSlot < 0 ? [0, 0, 0] : baseRate[B.parentSlot], pr = B.parentSlot < 0 ? [0, 0, 0] : retRate[B.parentSlot];
      baseRate[j] = M.add(pb, qrot(End, idleRate));
      B.worldCorr = new Arc().setRate(M.sub(v, baseRate[j]));
      const enabled = B.group < GROUPS && c.decay[B.group] > 0;
      const localRate = enabled ? M.sub(qrot(qinv(End), M.sub(v, pr)), idleRate) : [0, 0, 0];
      B.vel = new Arc().setRate(localRate);
      retRate[j] = M.add(pr, qrot(End, M.add(idleRate, localRate)));
    });
    c.alphaHold = hold; c.invTakeover = hold < 1 ? 1 / (1 - hold) : 0; c.takeoverScale = 1 / (1 - trim);
    const endDuration = (1 / c.invDuration) * (1 - trim);
    this.active = { c, ticks: ageTicks, limit: Math.max(1, Math.ceil(Math.min(endDuration * 60, 9e15) - 1e-5)), complete: false, prevComplete: false, attack: key };
    return true;
  }
  // SelectSlashWinding: slashes whose right upper arm points inward and would return the wrong way horizontally take
  // the complementary arc (mirrored frame: the sweep's sign flips with the handedness, the spine-local Z test does not)
  winding(c, key, cur, Qc) {
    const dir = ['slashl', 'slashlu', 'slashld'].includes(key) ? 1 : ['slashr', 'slashru', 'slashrd'].includes(key) ? -1 : 0;
    if (!dir) return false;
    const spine = c.bones[4], arm = c.bones[10], elbow = c.bones[11];
    const shaft = M.sub(cur.P[elbow.index], cur.P[arm.index]);
    if (qrot(qinv(Qc[spine.index]), shaft)[2] >= -1e-4 * M.len(shaft)) return false;
    const up = [0, 1, 0], omega = qrot(Qc[arm.index], arm.ret.axis);
    const sweep = -M.dot(up, M.cross(shaft, M.cross(omega, shaft)));
    if (arm.ret.half <= 1e-5 || dir * sweep >= -1e-4 * M.dot(shaft, shaft)) return false;
    arm.ret.axis = M.scale(arm.ret.axis, -1); arm.ret.half = Math.PI - arm.ret.half;
    return true;
  }
  nnWeight(c, x) {
    x *= c.takeoverScale;
    const u = x >= 1 ? 1 : M.clamp((x - c.alphaHold) * c.invTakeover, 0, 1);
    return c.coefficient === 1 ? u : c.coefficient === 2 ? u * u : Math.pow(u, c.coefficient);
  }
  weights(c, elapsed) {
    const x = elapsed >= 1 / c.invDuration ? 1 : M.clamp(elapsed * c.invDuration, 0, 1);
    const fade = M.clamp((x - c.inertiaHold) / (1 - c.inertiaHold), 0, 1), phase = c.inertiaHold > 0 ? fade * fade : x, y = 1 - phase;
    const S = { blend: x + (x * x * x * (10 + x * (-15 + 6 * x)) - x) * c.easing, nn: this.nnWeight(c, x), m: new Array(GROUPS + 1).fill(0) };
    const base = Math.max(0, elapsed) * y * y * y;
    for (let g = 0; g < GROUPS; g++) if (c.decay[g] > 0 && base > 0) S.m[g] = c.source[g] < g ? S.m[c.source[g]] : base * Math.exp(-c.inertiaDecay * phase * c.decay[g]);
    return S;
  }
  sampleLocals(c, S, pelvisQ) {
    const Q = [], P = [], base = [], world = [], armBase = [];
    const removeTwist = c.twist > 0 && S.m[2] > 0;
    const basePelvis = qslerp(c.startPelvis, pelvisQ, S.blend);
    c.bones.forEach((B, j) => {
      let q = qm(B.start, B.ret.at(S.blend)), p = qrot(B.offRet.at(S.blend), B.offset);
      const m = S.m[B.group] || 0;
      if (m > 0) { q = qm(q, B.vel.at(m)); p = qrot(B.offVel.at(m), p); }
      Q[j] = qn(q); P[j] = p;
      if (!c.world) return;
      const localBase = qn(qm(B.start, B.ret.at(S.blend)));
      const parentBase = B.parentSlot < 0 ? basePelvis : base[B.parentSlot], parentWorld = B.parentSlot < 0 ? pelvisQ : world[B.parentSlot];
      base[j] = qn(qm(parentBase, localBase));
      world[j] = m > 0 ? qn(qm(B.worldCorr.at(m), base[j])) : qn(qm(parentWorld, localBase));
      Q[j] = qn(qm(qinv(parentWorld), world[j]));
      if (removeTwist && (j === 6 || j === 10)) armBase[j === 6 ? 0 : 1] = qn(qm(qinv(parentWorld), base[j]));
    });
    if (removeTwist) for (const j of [6, 10]) {
      const b = c.world ? armBase[j === 6 ? 0 : 1] : qn(qm(c.bones[j].start, c.bones[j].ret.at(S.blend)));
      Q[j] = removeAxialInertia(b, Q[j], M.safeNormal(P[j + 1], [1, 0, 0]), c.twist);
    }
    return { Q, P };
  }
  // A new NN publication (lab world pose, modified in place): the curve's sample mixed with the NN by its weight.
  // Returns true while the return owns the upper body (false: it has retired; leave the NN pose alone).
  apply(pose) {
    const a = this.active; if (!a) return false;
    a.prevComplete = a.complete;
    a.ticks += a.first === undefined ? 0 : 2; a.first = false;
    a.complete = a.ticks >= a.limit;
    if (a.prevComplete) { this.active = null; return false; }
    if (a.complete) return true;
    const c = a.c, elapsed = a.ticks / 60;
    if (elapsed >= (1 / c.invDuration) / c.takeoverScale) return true;
    const S = this.weights(c, elapsed), Qw = quats(pose);
    const target = S.nn > 0 ? c.bones.map((B) => local(pose, Qw, B.index, B.parent)) : null;
    const { Q, P } = this.sampleLocals(c, S, Qw[c.bones[0].parent]);
    c.bones.forEach((B, j) => {
      let q = Q[j], p = P[j];
      if (S.nn > 0) { q = qslerp(q, target[j].q, S.nn); p = blendOffset(p, target[j].t, S.nn); }
      Qw[B.index] = qn(qm(Qw[B.parent], q));
      pose.P[B.index] = M.add(pose.P[B.parent], qrot(Qw[B.parent], p));
      pose.R[B.index] = M.quatToMatrix(Qw[B.index]);
    });
    a.nn = S.nn; a.elapsed = elapsed;
    return true;
  }
}
registerClasses(Arc, FKReturn);
