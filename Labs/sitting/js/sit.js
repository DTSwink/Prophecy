// Sitting (lab/sitting): a chair, walking to it, and a procedural blend from the NN pose to a seated pose.
// Pure functions + a small state machine, runnable in node (tests/sit.mjs) and in the page (app.js).
//
// The seated pose is built from the NN pose of the same frame, so it is always continuous with it:
//   pelvis on the seat (turned to face the chair's front, reclined a little), spine/neck/head as the NN has them,
//   thighs along the seat, ankles on the floor in front of it (two-bone IK on the NN's own leg lengths),
//   hands resting on the thighs (two-bone IK on the NN's own arm lengths).
// The blend: per-bone local rotations slerped NN -> seated, the pelvis along a straight line with a forward lean
// that peaks halfway (the hip hinge of a real sit-down), then the legs re-solved so the feet go straight from where
// the NN has them to their seated spot (they barely move when the approach ended in the right place).
import * as M from './math.js';
import { newMoverState } from './mover.js';

// Chair: seat 45 cm high (top of the seat), 46 x 44 cm, backrest 45 cm above the seat. (x, z) = the floor point
// under the seat's centre; yaw = the way someone sitting on it faces (same convention as the character: 0 = +Z).
export const CHAIR = { seatH: 0.45, seatW: 0.46, seatD: 0.44, seatT: 0.04, backH: 0.45, backT: 0.04, leg: 0.035 };
export const SIT = {
  pelvisBack: 0.09,    // pelvis joint behind the seat centre (m)
  pelvisUp: 0.14,     // and above the seat top (the thighs rest on it)
  recline: 6,          // seated torso recline (deg)
  backGap: 0.005,      // the torso stops this far in front of the backrest (m)
  lean: 24,            // extra forward lean at the middle of the sit-down (deg)
  feetFront: 0.36,     // the approach aims the root this far in front of the seat centre (m)
  // seated legs, measured on Mixamo's "Stand To Sit" last frame: thighs about level and splayed out ~10° (knees
  // wider than the hips), shins vertical seen from the side and tilted ~6° inwards (ankles just inside the knees),
  // each knee bending on its own hinge (no twist)
  kneeSplay: 10,       // thigh direction: chair forward turned outwards by this much (deg)
  shinIn: 6,           // shin: vertical, tilted this much towards the middle (deg)
  toeOut: 15,          // feet point forward, turned out this much (Mixamo: 12° and 34°; the NN idle stance: -8° and 36°)
  handAlong: 0.55,     // hands this far from hip to knee along the thigh
  handUp: 0.085,       // above the thigh line (thigh thickness)
  sitTime: 1.1,        // sit-down blend (s)
  standTime: 0.6,      // stand-up: the seated pose fades out over the seeded NNs in this long (s)
  step1: [0.0, 0.5],   // the foot with farther to go steps during this part of the sit-down
  step2: [0.3, 0.8],   // the other one
  liftMin: 0.03, liftMax: 0.06, liftScale: 0.4,  // step lift: 40% of the distance, 3 to 6 cm
  arriveDist: 0.07,    // the approach hands over to the sit-down within this distance of its target (m)
  arriveYaw: 10,       // and this facing error (deg)
  arriveSpeed: 0.3,    // and below this root speed (m/s)
};

const UP = [0, 1, 0];

// ---- pose edits (Edit pose mode): offsets of the seated target, in the chair's frame (f forward, r right, up), so they
// carry to any chair. They are part of the seated pose itself, so the sit-down blend ends exactly on the edited pose
// and the stand-up starts from it. The drawn values follow the targets with a critically damped spring (no snap,
// no velocity step when a drag starts or stops).
export const EDIT = {
  keys: ['pelvisF', 'pelvisR', 'chestLean', 'chestSide', 'handLF', 'handLR', 'handLU', 'handRF', 'handRR', 'handRU',
    'footLF', 'footLR', 'footRF', 'footRR', 'kneeL', 'kneeR'],
  // limits (m, or rad for chestLean / chestSide / knee swivels)
  min: [-0.08, -0.08, -0.35, -0.35, -0.5, -0.5, -0.3, -0.5, -0.5, -0.3, -0.25, -0.3, -0.25, -0.3, -0.7, -0.7],
  max: [0.12, 0.08, 0.6, 0.35, 0.6, 0.5, 0.6, 0.6, 0.5, 0.6, 0.4, 0.3, 0.4, 0.3, 0.7, 0.7],
  halfLife: 0.07,      // spring: about half the remaining distance every 70 ms (settles in ~0.3 s)
};
export class PoseEdit {
  constructor() { const n = EDIT.keys.length; this.target = new Float64Array(n); this.x = new Float64Array(n); this.v = new Float64Array(n); }
  set(i, value) { this.target[i] = M.clamp(value, EDIT.min[i], EDIT.max[i]); }
  reset() { this.target.fill(0); }                                  // glides back to the default pose
  load(a) { if (!a || a.length !== this.x.length) return; a.forEach((v, i) => this.set(i, +v || 0)); this.x.set(this.target); this.v.fill(0); }
  get edited() { return this.target.some((v) => v !== 0); }
  get settled() { return this.x.every((v, i) => Math.abs(v - this.target[i]) < 1e-4 && Math.abs(this.v[i]) < 1e-3); }
  tick(dt) {  // exact critically damped step, any dt
    if (!(dt > 0)) return;
    const w = 2 * Math.log(2) / EDIT.halfLife * 1.2, e = Math.exp(-w * dt);   // (half-life of the 2-pole response ~ EDIT.halfLife)
    for (let i = 0; i < this.x.length; i++) {
      const x0 = this.x[i] - this.target[i], v0 = this.v[i], j = v0 + w * x0;
      this.x[i] = this.target[i] + (x0 + j * dt) * e; this.v[i] = (v0 - w * j * dt) * e;
    }
  }
}
const NO_EDIT = new Float64Array(EDIT.keys.length);
// FK with an extra world rotation applied at some joints (X: bone index -> row matrix about that joint)
function fkX(L, off, parents, P0, R0, X) {
  const P = [], R = [];
  for (let i = 0; i < L.length; i++) {
    const p = parents[i];
    if (p < 0) { P.push(P0); R.push(R0); continue; }
    R.push(X && X[i] ? M.mul(M.mul(L[i], R[p]), X[i]) : M.mul(L[i], R[p])); P.push(M.add(P[p], M.tr(off[i], R[p])));
  }
  return { P, R };
}
// knee position for hip H, ankle A and the side the knee should point to (two bones, NN lengths)
function kneeFor(H, A, lt, ls, pole) {
  const v = M.sub(A, H), d = M.clamp(M.len(v), Math.abs(lt - ls) + 1e-4, lt + ls - 1e-4), dir = M.safeNormal(v);
  let p = M.sub(pole, M.scale(dir, M.dot(pole, dir))); p = M.safeNormal(p, M.stablePerpendicular(dir));
  const ca = M.clamp((lt * lt + d * d - ls * ls) / (2 * lt * d), -1, 1);
  return M.add(H, M.add(M.scale(dir, lt * ca), M.scale(p, lt * Math.sqrt(1 - ca * ca))));
}
const fwdOf = (yaw) => [Math.sin(yaw), 0, Math.cos(yaw)];
export const smoother = (x) => { x = M.clamp(x, 0, 1); return x * x * x * (x * (x * 6 - 15) + 10); };

export function chairFrame(ch) {
  const f = fwdOf(ch.yaw), r = M.cross(f, UP);  // r: the sitter's right
  return { f, r, floor: [ch.x, 0, ch.z], seat: [ch.x, CHAIR.seatH, ch.z] };
}
// Where the approach leads the root (the NN root is on the floor between the feet), and how to get there.
export function approachTarget(ch) {
  const { f, floor } = chairFrame(ch);
  return M.add(floor, M.scale(f, SIT.feetFront - 0.02));
}

// ---- pose helpers (world rows: P[i] positions, R[i] row matrices, world = local . parent)
export function localize(pose, parents) {
  const L = [], off = [];
  for (let i = 0; i < pose.R.length; i++) {
    const p = parents[i];
    if (p < 0) { L.push(pose.R[i]); off.push([0, 0, 0]); continue; }
    const Rt = M.transpose(pose.R[p]);
    L.push(M.mul(pose.R[i], Rt)); off.push(M.tr(M.sub(pose.P[i], pose.P[p]), Rt));
  }
  return { L, off };
}
export function fk(L, off, parents, P0, R0) {
  const P = [], R = [];
  for (let i = 0; i < L.length; i++) {
    const p = parents[i];
    if (p < 0) { P.push(P0); R.push(R0); continue; }
    R.push(M.mul(L[i], R[p])); P.push(M.add(P[p], M.tr(off[i], R[p])));
  }
  return { P, R };
}
const qOf = (m) => M.matrixToQuat(m), mOf = (q) => M.quatToMatrix(q);
function slerpM(a, b, t) { return t <= 0 ? a : t >= 1 ? b : mOf(M.quatSlerp(qOf(a), qOf(b), t)); }
function swing(a, b) {  // row matrix taking unit a to unit b by the shortest rotation
  const c = M.cross(a, b), d = M.clamp(M.dot(a, b), -1, 1);
  if (d > 0.999999) return M.I3();
  if (d < -0.999999) return M.axisAngleMatrix(M.stablePerpendicular(a), Math.PI);
  return M.axisAngleMatrix(c, Math.atan2(M.len(c), d));
}
// Two-bone chain s -> m -> e onto target T: lengths from the current pose, the middle joint on the side of `pole`;
// each bone keeps its own twist (its rotation swung from its old direction to the new one). Children of e follow.
function twoBone(P, R, L, off, parents, s, m, e, T, pole, kids = []) {
  const a = M.len(M.sub(P[m], P[s])), b = M.len(M.sub(P[e], P[m]));
  const v = M.sub(T, P[s]), dist = M.len(v), dir = M.safeNormal(v, [0, -1, 0]);
  const d = M.clamp(dist, Math.abs(a - b) + 1e-4, a + b - 1e-4);
  let p = M.sub(pole, M.scale(dir, M.dot(pole, dir)));
  p = M.safeNormal(p, M.stablePerpendicular(dir));
  const ca = M.clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1), sa = Math.sqrt(1 - ca * ca);
  const K = M.add(P[s], M.add(M.scale(dir, a * ca), M.scale(p, a * sa))), E = M.add(P[s], M.scale(dir, d));
  R[s] = M.mul(R[s], swing(M.safeNormal(M.sub(P[m], P[s])), M.safeNormal(M.sub(K, P[s]))));
  const Rm = M.mul(L[m], R[s]), oldE = M.add(K, M.tr(off[e], Rm));
  R[m] = M.mul(Rm, swing(M.safeNormal(M.sub(oldE, K)), M.safeNormal(M.sub(E, K))));
  P[m] = K; P[e] = E;
  return { reach: dist - d };
}
// A leg posed by its knee and ankle the way the rig decodes legs: the thigh's local axis to the knee and its local
// pole axis to the side the knee points to (so the knee bends on its hinge, no twist), the calf from the hinge.
function legOnHinge(rig, P, R, L, off, l, K, A) {
  const s = l.start, m = l.mid, e = l.end, main = M.safeNormal(M.sub(K, P[s]));
  let pole = M.sub(K, M.lerp3(P[s], A, 0.5)); pole = M.safeNormal(M.sub(pole, M.scale(main, M.dot(pole, main))), M.stablePerpendicular(main));
  const lm = M.safeNormal(off[m]); let lp = l.poles[0]; lp = M.safeNormal(M.sub(lp, M.scale(lm, M.dot(lp, lm))));
  const basis = (a, b) => M.fromRows(a, b, M.safeNormal(M.cross(a, b)));
  R[s] = M.mul(M.transpose(basis(lm, lp)), basis(main, pole));
  P[m] = M.add(P[s], M.tr(off[m], R[s]));
  R[m] = M.calfRotationFromHinge(off[m], off[e], l.poles[0], l.poles[1], R[s], M.sub(A, P[m]));
  P[e] = M.add(P[m], M.tr(off[e], R[m]));
  L[s] = M.mul(R[s], M.transpose(R[rig.parents[s]])); L[m] = M.mul(R[m], M.transpose(R[s]));
}
// the foot rotation Rf turned about the vertical so its toe points along d (horizontal)
function footFacing(toeOff, Rf, d) {
  const h = M.tr(toeOff, Rf);
  return M.mul(Rf, M.axisAngleMatrix(UP, M.wrapAngle(Math.atan2(d[0], d[2]) - Math.atan2(h[0], h[2]))));
}
function placeFoot(P, R, L, off, e, toe, Rf) {
  R[e] = Rf; P[toe] = M.add(P[e], M.tr(off[toe], Rf)); R[toe] = M.mul(L[toe], Rf);
}

// The seated pose for this frame's NN pose. ref: the NN's pelvis rotation, facing yaw and feet when the sit-down
// began (so the seat, legs and feet hold still while the NN keeps idling: only the spine, arms and head follow it).
export function seatedPose(rig, nn, ref, ch, loc = localize(nn, rig.parents), E = NO_EDIT) {
  const { f, r, floor, seat } = chairFrame(ch), par = rig.parents, { off } = loc, L = [...loc.L];  // (L: a copy, the legs rewrite it)
  // pelvis squared to the chair: turn so its hip axis (left -> right hip) lies along the chair's right (the NN idle
  // stance has the pelvis ~16° off its facing)
  const hipAxis = M.sub(M.tr(off[rig.limbs[1].start], ref.R0), M.tr(off[rig.limbs[0].start], ref.R0));
  const turn = M.axisAngleMatrix(UP, M.wrapAngle(Math.atan2(r[0], r[2]) - Math.atan2(hipAxis[0], hipAxis[2]))), recl = M.axisAngleMatrix(r, SIT.recline * Math.PI / 180);
  const R0 = M.mul(M.mul(ref.R0, turn), recl);
  let P0 = M.add(M.add(seat, M.scale(f, E[0] - SIT.pelvisBack)), M.add(M.scale(UP, SIT.pelvisUp), M.scale(r, E[1])));
  // chest edit: lean forward / sideways, spread over the spine joints
  if (!rig.spineIdx) rig.spineIdx = ['spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05'].map((n) => rig.names.indexOf(n)).filter((i) => i >= 0);
  let X = null;
  if (E[2] || E[3]) { const n = rig.spineIdx.length, q = M.mul(M.axisAngleMatrix(r, -E[2] / n), M.axisAngleMatrix(f, E[3] / n)); X = {}; for (const i of rig.spineIdx) X[i] = q; }
  let s = fkX(L, off, par, P0, R0, X);
  // backrest: slide the pelvis forward until the torso's capsules (pelvis, spine) clear the backrest's front face
  const back = backrestPen(rig, s.P, ch);
  if (back > -SIT.backGap) { P0 = M.add(P0, M.scale(f, back + SIT.backGap)); s = fkX(L, off, par, P0, R0, X); }
  const P = s.P, R = s.R, info = { reach: [], backShift: Math.max(0, back + SIT.backGap) };
  const ankleH = M.clamp(Math.min(ref.feet[0].P[1], ref.feet[1].P[1]), 0.06, 0.14);
  rig.limbs.forEach((l, li) => {  // legs: the Mixamo layout, built on the NN's own bone lengths (+ foot / knee edits)
    const H = P[l.start], sgn = M.dot(M.sub(H, seat), r) > 0 ? 1 : -1;
    const to = SIT.toeOut * Math.PI / 180, lt = M.len(off[l.mid]), ls = M.len(off[l.end]), sp = SIT.kneeSplay * Math.PI / 180, si = SIT.shinIn * Math.PI / 180;
    const shin = M.add(M.scale(UP, -Math.cos(si)), M.scale(r, -sgn * Math.sin(si)));       // knee -> ankle
    const kneeY = ankleH - shin[1] * ls, drop = M.clamp((H[1] - kneeY) / lt, -0.9, 0.9);   // ankle on the floor
    const flat = M.add(M.scale(f, Math.cos(sp)), M.scale(r, sgn * Math.sin(sp)));
    const thigh = M.add(M.scale(flat, Math.sqrt(1 - drop * drop)), M.scale(UP, -drop));
    let K = M.add(H, M.scale(thigh, lt)), A = M.add(K, M.scale(shin, ls));
    const ef = E[10 + 2 * li], er = E[11 + 2 * li], sw = E[14 + li];
    if (ef || er || sw) {  // moved foot (on the floor) / knee turned about the hip-ankle line
      const A1 = M.add(A, M.add(M.scale(f, ef), M.scale(r, er)));
      const pole = M.tr(M.sub(K, H), M.axisAngleMatrix(M.safeNormal(M.sub(A1, H)), sw));
      K = kneeFor(H, A1, lt, ls, pole); A = A1;
    }
    info.reach.push(0);
    legOnHinge(rig, P, R, L, off, l, K, A);
    placeFoot(P, R, L, off, l.end, l.toe, footFacing(off[l.toe], M.mul(ref.feet[li].R, turn), M.add(M.scale(f, Math.cos(to)), M.scale(r, sgn * Math.sin(to)))));
  });
  rig.arms.forEach((a, k) => {  // hands on the thighs
    const leg = rig.limbs[k], Hh = P[leg.start], Kn = P[leg.mid];
    const o = 4 + 3 * k, T = M.add(M.add(M.lerp3(Hh, Kn, SIT.handAlong), M.scale(UP, SIT.handUp + E[o + 2])), M.add(M.scale(f, E[o]), M.scale(r, E[o + 1])));
    const sideSign = M.dot(M.sub(P[a.start], P[0]), r) > 0 ? 1 : -1;
    twoBone(P, R, L, off, par, a.start, a.mid, a.end, T, M.add(M.scale(r, sideSign), M.add(M.scale(f, -0.6), [0, -0.2, 0])));
    R[a.end] = M.mul(L[a.end], R[a.mid]);
  });
  return { P, R, info };
}

// NN pose -> drawn pose at sit-down weight w (0 NN, 1 seated).
// how far the torso's capsules reach past the backrest's front face (m, negative = clear)
const TORSO = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05'];
export function backrestPen(rig, P, ch) {
  if (!rig.torsoR) rig.torsoR = TORSO.map((n) => [rig.names.indexOf(n), Math.max(0, ...(rig.c.body_shapes[n] || []).map((x) => (x.radius_cm || 0) / 100))]);
  const { f, floor } = chairFrame(ch), face = -(CHAIR.seatD / 2 - CHAIR.leg / 2) + CHAIR.backT / 2;
  let pen = -9;
  for (const [i, rad] of rig.torsoR) {
    const q = P[i];
    if (q[1] > CHAIR.seatH && q[1] < CHAIR.seatH + CHAIR.backH + 0.1) pen = Math.max(pen, face - (M.dot(M.sub(q, floor), f) - rad));
  }
  return pen;
}
export function sitRef(rig, nn, yaw) { return { R0: nn.R[0], yaw, feet: rig.limbs.map((l) => ({ P: [...nn.P[l.end]], R: nn.R[l.end] })) }; }
// unit direction from the hip-ankle line to the knee
function kneeSide(P, l) {
  const ax = M.safeNormal(M.sub(P[l.end], P[l.start])), v = M.sub(P[l.mid], P[l.start]);
  return M.safeNormal(M.sub(v, M.scale(ax, M.dot(v, ax))), [0, 0, 1]);
}
export function sitBlend(rig, nn, ref, ch, w, E = NO_EDIT) {
  if (w <= 0) return nn;
  if (rig.hipHalf === undefined) rig.hipHalf = Math.abs(rig.offsets[rig.limbs[0].start][2]);
  const par = rig.parents, ln = localize(nn, par), seated = seatedPose(rig, nn, ref, ch, ln, E), ls = localize(seated, par);
  const ws = smoother(w), { f, r } = chairFrame(ch);
  const lean = M.axisAngleMatrix(r, -SIT.lean * Math.PI / 180 * Math.sin(Math.PI * ws) ** 2);
  const R0 = M.mul(slerpM(nn.R[0], seated.R[0], ws), lean), P0 = M.lerp3(nn.P[0], seated.P[0], ws);
  const L = ln.L.map((x, i) => (i === 0 ? x : slerpM(x, ls.L[i], ws)));
  const { P, R } = fk(L, ln.off, par, P0, R0);
  // feet: each takes a small step from where the NN left it to its seated spot (no sliding on the floor): the foot
  // with farther to go steps first, the other overlaps it; lifted by up to 6 cm in the middle of its step
  // (from where the feet were when the sit-down began; the NN may still be finishing a step, which must not leak in)
  const F = ref.feet;
  const dist = rig.limbs.map((l, li) => Math.hypot(seated.P[l.end][0] - F[li].P[0], seated.P[l.end][2] - F[li].P[2]));
  const first = dist[0] >= dist[1] ? 0 : 1;
  const reach = [];
  rig.limbs.forEach((l, li) => {
    // (the foot lifts over the whole window and travels only in its middle 70%, so it is off the floor whenever it moves)
    const [t0, t1] = li === first ? SIT.step1 : SIT.step2, x = M.clamp((ws - t0) / (t1 - t0), 0, 1), u = smoother((x - 0.15) / 0.7);
    const T = M.lerp3(F[li].P, seated.P[l.end], u);
    if (dist[li] > 0.005) T[1] += M.clamp(SIT.liftScale * dist[li], SIT.liftMin, SIT.liftMax) * Math.sin(Math.PI * x) ** 2;
    // the side the knee points to: turned smoothly from the NN's knee to the seated knee (taking it from the
    // in-between pose let a turned knee cross the hip-ankle line and flip)
    const pole = M.lerp3(kneeSide(nn.P, l), kneeSide(seated.P, l), ws);
    reach.push(twoBone(P, R, L, ln.off, par, l.start, l.mid, l.end, T, M.add(pole, M.scale(f, 0.02))).reach);
    placeFoot(P, R, L, ln.off, l.end, l.toe, slerpM(F[li].R, seated.R[l.end], u));
  });
  return { P, R, info: { ...(nn.info || {}), sit: ws, seated: seated.info, reach } };
}

// Stand-up: both NNs start from the seated pose (seedAgent) but pull it back towards their own poses fast (hands
// ~3 m/s on the first frame), so the frozen seated pose fades out on top of them (w: 1 -> 0): local rotations
// slerped, pelvis lerped, feet kept between the seated and NN feet by IK (no sliding).
export function standBlend(rig, nn, from, w) {
  if (w <= 0) return nn;
  const par = rig.parents, ln = localize(nn, par), lf = localize(from, par);
  const L = ln.L.map((x, i) => (i === 0 ? x : slerpM(x, lf.L[i], w)));
  const off = ln.off.map((o, i) => M.lerp3(o, lf.off[i], w));  // (the NN's calf / hand offsets vary a little)
  const { P, R } = fk(L, off, par, M.lerp3(nn.P[0], from.P[0], w), slerpM(nn.R[0], from.R[0], w));
  rig.limbs.forEach((l) => {
    const T = M.lerp3(nn.P[l.end], from.P[l.end], w), pole = M.sub(P[l.mid], M.lerp3(P[l.start], T, 0.5));
    twoBone(P, R, L, off, par, l.start, l.mid, l.end, T, pole);
    placeFoot(P, R, L, off, l.end, l.toe, slerpM(nn.R[l.end], from.R[l.end], w));
  });
  return { P, R, info: { ...(nn.info || {}), stand: w } };
}

// ---- the state machine: free -> approach -> sit (blend) -> seated -> stand (blend) -> free; Enter toggles.
export class Sitter {
  constructor() { this.chair = { x: 0, z: 2.5, yaw: Math.PI }; this.edit = new PoseEdit(); this.reset(); }
  get editable() { return this.mode === 'sit' || this.mode === 'seated'; }
  reset() { this.mode = 'free'; this.t = 0; this.prevT = 0; this.near = 0; this.ref = null; this.last = null; this.from = null; }
  get active() { return this.mode !== 'free'; }                 // the drawn pose goes through pose()
  get steering() { return this.active && this.mode !== 'stand'; }  // the lab drives the NN input (else: the player)
  // Enter: sit, or stand up. Standing from the sit-down / seated pose hands that pose to both NNs (seedAgent), so
  // locomotion carries on from it, and fades it out over them (stand); from the approach it just stops walking.
  toggle(agent = null) {
    if (this.mode === 'free' || this.mode === 'stand') { this.reset(); this.mode = 'approach'; return this.mode; }
    const from = this.last, seated = this.mode === 'sit' || this.mode === 'seated';
    this.reset();
    if (agent && from && seated) { seedAgent(agent, from); this.mode = 'stand'; this.from = from; }
    return this.mode;
  }
  // the drawn pose for this frame's NN pose (yaw: the NN's facing this frame, alpha: the step fraction)
  pose(rig, nn, yaw, alpha) {
    const w = this.weight(alpha);
    if (this.mode === 'stand') return standBlend(rig, nn, this.from, w);
    if (w <= 0) return nn;
    if (!this.ref) this.ref = sitRef(rig, nn, yaw);
    return (this.last = sitBlend(rig, nn, this.ref, this.chair, w, this.edit.x));
  }
  // the stick (world x, z, run) and facing for this NN step
  steer(agent) {
    const ch = this.chair, root = agent.curRoot, yaw = agent.mover.yaw;
    if (this.mode !== 'approach') return { x: 0, z: 0, run: false, facing: ch.yaw };
    const { f, r, floor } = chairFrame(ch), goal = approachTarget(ch);
    let target = goal;
    // coming from behind or beside the chair: first go round it (no capsule in the lab, so do not walk through it)
    const rel = M.sub(root, floor), along = M.dot(rel, f), side = M.dot(rel, r);
    if (along < 0.25 && Math.abs(side) < 0.75) target = M.add(M.add(floor, M.scale(r, (side >= 0 ? 1 : -1) * 0.8)), M.scale(f, 0.45));
    const d = M.sub(target, root); d[1] = 0;
    const dist = Math.hypot(d[0], d[2]), toGoal = Math.hypot(goal[0] - root[0], goal[2] - root[2]);
    const amp = target === goal ? (dist < 0.03 ? 0 : M.clamp(dist / 0.9, 0.22, 1)) : 1;
    const facing = toGoal < 1.0 && target === goal ? ch.yaw : Math.atan2(d[0], d[2]);
    return { x: dist > 1e-6 ? d[0] / dist * amp : 0, z: dist > 1e-6 ? d[2] / dist * amp : 0, run: false, facing };
  }
  // after the NN step
  step(agent, dt) {
    this.prevT = this.t;
    if (this.mode === 'approach') {
      this.t += dt;
      const goal = approachTarget(this.chair), root = agent.curRoot, v = agent.mover.velocity;
      const dist = Math.hypot(goal[0] - root[0], goal[2] - root[2]), yawErr = Math.abs(M.wrapAngle(agent.mover.yaw - this.chair.yaw)) * 180 / Math.PI;
      if (dist < 0.4) this.near += dt;
      const ok = dist < SIT.arriveDist && yawErr < SIT.arriveYaw && Math.hypot(v.x, v.z) < SIT.arriveSpeed;
      if (ok || this.near > 3) { this.mode = 'sit'; this.t = 0; this.prevT = 0; this.arrival = { dist, yawErr, time: this.near }; }
    } else if (this.mode === 'sit') {
      this.t += dt;
      if (this.t >= SIT.sitTime) this.mode = 'seated';
    } else if (this.mode === 'seated') this.t += dt;
    else if (this.mode === 'stand') { this.t += dt; if (this.t >= SIT.standTime) this.reset(); }
  }
  // sit-down weight at the step fraction alpha
  weight(alpha) {
    if (this.mode === 'seated') return 1;
    if (this.mode === 'stand') return 1 - smoother((this.prevT + (this.t - this.prevT) * alpha) / SIT.standTime);
    if (this.mode !== 'sit') return 0;
    return M.clamp((this.prevT + (this.t - this.prevT) * alpha) / SIT.sitTime, 0, 1);
  }
  state() { return { mode: this.mode, t: this.t, prevT: this.prevT, chair: { ...this.chair }, ...(this.edit.edited ? { edit: Array.from(this.edit.target, (v) => +v.toFixed(3)) } : {}) }; }
}
// Space: the chair somewhere on a 3 m circle around the character, any orientation.
export function randomChair(root, rand = Math.random) {
  const a = rand() * 2 * Math.PI;
  return { x: root[0] + 3 * Math.sin(a), z: root[2] + 3 * Math.cos(a), yaw: rand() * 2 * Math.PI - Math.PI };
}

// The chair's meshes (three.js), placed with setChair(group, chair).
export function buildChair(THREE, scene) {
  const C = CHAIR, g = new THREE.Group(), wood = new THREE.MeshLambertMaterial({ color: 0x8a5a3b }), dark = new THREE.MeshLambertMaterial({ color: 0x6e452c });
  const box = (w, h, d, x, y, z, m = wood) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.castShadow = true; b.receiveShadow = true; g.add(b); };
  // local frame: +Z = the sitter's facing (the seat's front), the backrest at -Z
  box(C.seatW, C.seatT, C.seatD, 0, C.seatH - C.seatT / 2, 0);
  const lx = C.seatW / 2 - C.leg / 2, lz = C.seatD / 2 - C.leg / 2, lh = C.seatH - C.seatT;
  for (const [x, z] of [[lx, lz], [-lx, lz]]) box(C.leg, lh, C.leg, x, lh / 2, z, dark);
  for (const x of [lx, -lx]) box(C.leg, lh + C.backH, C.leg, x, (lh + C.backH) / 2, -lz, dark);  // back legs run up into the backrest
  box(C.seatW, C.backH * 0.55, C.backT, 0, C.seatH + C.backH * 0.6, -lz);
  scene.add(g);
  return g;
}
export function setChair(g, ch) { g.position.set(ch.x, 0, ch.z); g.rotation.set(0, ch.yaw, 0); }

// ---- standing up: both NNs start from the pose on screen
// Encodes a world pose into the NN states (the inverse of Rig.decode + toWorld) at the agent's current root/yaw and
// makes it the agent's current, previous and published state (zero velocity, both feet planted), so the next NN step
// (lower and upper) starts exactly from what is drawn.
const POS = [9, 25], ROT = [12, 28], THIGH = [18, 34], TOE = [24, 40];
export function encodePose(rig, pose, root, yaw) {
  const m = M.mul(rig.seedRot, M.transpose(M.yawMatrix(yaw))), mt = M.transpose(m), seed = rig.seedRot;
  const pl = (w) => M.tr(M.sub(w, root), mt), rl = (r) => M.mul(r, mt);
  const lower = new Float64Array(41), upper = new Float64Array(90);
  M.writeV3(lower, 0, pl(pose.P[0])); M.writeRot6(rl(pose.R[0]), lower, 3);
  rig.limbs.forEach((l, li) => {
    M.writeV3(lower, POS[li], pl(pose.P[l.end])); M.writeRot6(rl(pose.R[l.end]), lower, ROT[li]); M.writeRot6(rl(pose.R[l.start]), lower, THIGH[li]);
    // toe: the ball's rotation about the toe axis relative to the foot
    const rel = M.mul(pose.R[l.toe], M.transpose(pose.R[l.end])), a = M.safeNormal(l.toeAxis), v = M.stablePerpendicular(a), w = M.tr(v, rel);
    lower[TOE[li]] = M.clamp(Math.atan2(M.dot(a, M.cross(v, w)), M.dot(v, w)) / rig.toeAlpha, -1, 1);
  });
  rig.coreIndex.forEach((b, slot) => M.writeRot6(M.mul(pose.R[b], M.transpose(pose.R[rig.parents[b]])), upper, slot * 6));
  rig.arms.forEach((a, ai) => {
    const o = 60 + ai * 15;
    M.writeV3(upper, o, M.tr(pl(pose.P[a.end]), seed));
    M.writeRot6(M.mul(rl(pose.R[a.end]), seed), upper, o + 3);
    M.writeRot6(M.mul(rl(pose.R[a.start]), seed), upper, o + 9);
  });
  rig.cleanState(lower); rig.cleanUpper(upper);
  return { lower, upper };
}
export function seedAgent(agent, pose) {
  const r = agent.rig, root = [...agent.curRoot], yaw = agent.curYaw, { lower, upper } = encodePose(r, pose, root, yaw);
  const F = (a) => Float64Array.from(a);
  agent.prev = F(lower); agent.cur = F(lower); agent.pub = F(lower); agent.prevPub = F(lower);
  agent.uPrev = F(upper); agent.uCur = F(upper); agent.uPub = F(upper); agent.uPrevPub = F(upper);
  agent.uBase = new Float64Array(90); r.upperBaseFromLower(agent.cur, agent.uBase);
  agent.headPrev = new Float64Array(9); agent.headCur = new Float64Array(9);
  r.lowerToHeading(agent.cur, 0, 3, agent.headPrev); r.lowerToHeading(agent.cur, 0, 3, agent.headCur);
  agent.curRoot = root; agent.prevRoot = [...root]; agent.pubRoot = [...root]; agent.prevPubRoot = [...root];
  agent.curYaw = agent.prevYaw = agent.pubYaw = agent.prevPubYaw = yaw;
  agent.mover = newMoverState(root[0], root[2], yaw); agent.intent.orientation_yaw = yaw;
  agent.pin = [1, 1]; agent.prevPin = [1, 1]; agent.vy = 0;
}
