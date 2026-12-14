// lab/robotics Attack tab: the game's lower-body tempering after an attack (ProphecyLowerTempering: TemperLowerPose +
// the leg reconstruction; the Blueprint's Event Lower Special Ended). Each NN step, the new published lower pose
// (pelvis, feet) follows the previous published one by a fraction per channel (root-local coordinates: 0 keeps the
// previous root-local value, 1 takes the NN's), the fractions returning to 1 with a smoothstep over the blend (feet
// and pelvis separately). The thighs are then re-solved so each knee joins the tempered hip and foot with both
// segment lengths kept, bending in the NN's own knee plane (a simpler stand-in for ResolveTemperedLeg's transported
// hinge). Profiles from the Blueprint: normal (standing: feet 0, pelvis .2; moving: feet 1, pelvis .8; .5 s), kicks
// (feet .65 / Z .75 / rot .65, non-kicking foot .01 / .63 / .01, pelvis .8 / Z .5 / rot .4; .4 s).
import * as M from './math.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

const POS = [9, 25], ROT = [12, 28], THIGH = [18, 34], TOE = [24, 40];
const smooth = (x) => { x = M.clamp(x, 0, 1); return x * x * (3 - 2 * x); };
export function temperingProfile(family, moving) {
  const k = family.toLowerCase();
  if (k === 'kickl' || k === 'kickr') {
    const kick = { xy: 0.65, z: 0.75, rot: 0.65 }, other = { xy: 0.01, z: 0.63, rot: 0.01 };
    return { feet: k === 'kickl' ? [kick, other] : [other, kick], pelvis: { xy: 0.8, z: 0.5, rot: 0.4 }, feetTime: 0.4, pelvisTime: 0.4 };
  }
  const f = moving ? 1 : 0, p = moving ? 0.8 : 0.2;
  return { feet: [{ xy: f, z: f, rot: f }, { xy: f, z: f, rot: f }], pelvis: { xy: p, z: p, rot: p }, feetTime: 0.5, pelvisTime: 0.5 };
}
function blendRot6(dst, src, o, w) {  // the predicted rotation moved fraction w toward the previous one (BlendStateRotation)
  const a = M.matrixToQuat(M.matrixFromRot6(dst, o)), b = M.matrixToQuat(M.matrixFromRot6(src, o));
  M.writeRot6(M.quatToMatrix(M.quatNormalize(M.quatSlerp(a, b, w))), dst, o);
}
export class LowerTempering {
  constructor(rig) { this.rig = rig; this.s = null; this.f = null; }
  cancel() { this.s = null; this.f = null; }
  get active() { return !!this.s; }
  start(profile) { this.s = { p: profile, t: 0 }; }
  // the current fractions (blending to 1)
  now() {
    const s = this.s, wf = smooth(s.p.feetTime > 0 ? s.t / s.p.feetTime : 1), wp = smooth(s.p.pelvisTime > 0 ? s.t / s.p.pelvisTime : 1);
    const up = (c, w) => ({ xy: c.xy + (1 - c.xy) * w, z: c.z + (1 - c.z) * w, rot: c.rot + (1 - c.rot) * w });
    return { feet: s.p.feet.map((c) => up(c, wf)), pelvis: up(s.p.pelvis, wp), done: wf >= 1 && wp >= 1 };
  }
  // TemperLowerPose, inside CorrectPolicy before the foot pinning. prev: the previous published lower state, pred:
  // the new one (modified in place)
  pose(prev, pred) {
    this.f = null;
    if (!this.s) return;
    const f = this.now();
    if (f.done) { this.s = null; return; }
    this.f = f; this.rawThigh = THIGH.map((o) => M.matrixFromRot6(pred, o));
    const pos = (o, xy, z) => { for (let a = 0; a < 3; a++) { const w = a === 2 ? z : xy; if (w !== 1) pred[o + a] = prev[o + a] + (pred[o + a] - prev[o + a]) * w; } };
    const rot = (o, w) => { if (w !== 1) blendRot6(pred, prev, o, 1 - w); };
    pos(0, f.pelvis.xy, f.pelvis.z); rot(3, f.pelvis.rot);
    for (let i = 0; i < 2; i++) {
      const F = f.feet[i];
      pos(POS[i], F.xy, F.z); rot(ROT[i], F.rot);
      if (F.rot !== 1) pred[TOE[i]] = prev[TOE[i]] + (pred[TOE[i]] - prev[TOE[i]]) * F.rot;
    }
  }
  // after the pinning: each thigh turned so its knee joins the tempered hip and the pinned foot (lengths kept, the
  // NN's knee plane); advances the clock
  legs(pred, dt) {
    if (!this.f) return;
    this.s.t += dt; this.f = null;
    const r = this.rig, P = M.readV3(pred, 0), R = M.matrixFromRot6(pred, 3), rawThigh = this.rawThigh;
    r.limbs.forEach((l, i) => {
      const hip = M.add(P, M.tr(r.offsets[l.start], R)), foot = M.readV3(pred, POS[i]), th = rawThigh[i];
      const L1 = M.len(r.offsets[l.mid]), L2 = M.len(r.offsets[l.end]), d = M.sub(foot, hip), n = M.len(d);
      if (n < 1e-6 || L1 < 1e-6 || L2 < 1e-6) return;
      const axis = M.scale(d, 1 / n), D = M.clamp(n, Math.abs(L1 - L2) + 1e-5, L1 + L2 - 1e-5);
      const upOld = M.tr(r.offsets[l.mid], th), radial = M.sub(upOld, M.scale(axis, M.dot(upOld, axis)));
      let pole = M.len(radial) > 1e-6 ? M.scale(radial, 1 / M.len(radial)) : M.safeNormal(M.cross(axis, M.row(th, 2)), [1, 0, 0]);
      const along = (L1 * L1 - L2 * L2 + D * D) / (2 * D), rad = Math.sqrt(Math.max(0, L1 * L1 - along * along));
      const upNew = M.add(M.scale(axis, along), M.scale(pole, rad));
      const a = M.scale(upOld, 1 / M.len(upOld)), b = M.scale(upNew, 1 / M.len(upNew)), c = M.cross(a, b), w = 1 + M.dot(a, b);
      const q = w < 1e-6 ? [pole[0], pole[1], pole[2], 0] : M.quatNormalize([c[0], c[1], c[2], w]);
      M.writeRot6(M.quatToMatrix(M.quatNormalize(M.quatMul(q, M.matrixToQuat(th)))), pred, THIGH[i]);
      if (n > L1 + L2 - 1e-5) M.writeV3(pred, POS[i], M.add(hip, M.scale(axis, D)));  // an unreachable foot onto the reach shell
    });
  }
}
registerClasses(LowerTempering);
