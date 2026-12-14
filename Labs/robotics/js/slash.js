// lab/robotics Attack tab: the game's attack model step, FSlashNative::Run (ProphecySlashNative.inl, Slash2 v3,
// transition schema slash2_no_frozen_clamped_v1) on the native path the game uses (SlashFastGeometry::Use): the
// learned lower 51 -> 43, the native cone (SlashFastGeometry::Cone), the learned pins, the calf band, the upper
// neural 217 -> 90 + 2 gates with the native hand clamp (ClampNeuralUpper), and Finish (phase latches, FK, the 25
// bones). Checkpoint PredictivePin184064 (data/attack, tools/export_attack.py). Not ported: the opt-in pelvis
// inertia correction (Settings.PelvisInertia), the half-attack held target (Settings.HalfReach, js/attack.js resolves
// the half target itself), the Blueprint left-hand constraint (Set Attack NN Feedback leaves it off).
//
// Frames, as in the game: the 272-float state holds the locomotion encoding (component frame, Z up, metres; hands
// root-relative), the "native" frame is component x root_rotation + root_position (Y up), the model runs in a
// target-centred heading frame. Output (437): next lower 41, next upper 90, 25 bone positions (native, 131..205)
// and rows (206..430), Armed / Hit latches (431, 432), raw gates (433, 434), foot pins (435, 436).
import * as M from './math.js';
import { MLP } from './mlp.js';

const TOE_ALPHA = Math.PI * 0.5, D2R = Math.PI / 180;
const V = (s, o = 0) => [s[o], s[o + 1], s[o + 2]];
const W = (s, o, p) => { s[o] = p[0]; s[o + 1] = p[1]; s[o + 2] = p[2]; };
const R6 = (s, o) => M.matrixFromRot6(s, o);
const W6 = (m, s, o) => M.writeRot6(m, s, o);
const rows = (m) => [M.row(m, 0), M.row(m, 1), M.row(m, 2)];
const sigmoid = (x) => 1 / (1 + Math.exp(-x));

export function phaseLatches(priorArmed, priorHit, armReq, hitReq, th) {  // ProphecyAttackControls::PhaseLatches (current)
  const hit = priorHit >= 0.5 || (priorArmed >= 0.5 && hitReq >= th) ? 1 : 0;
  const armed = priorArmed >= 0.5 || armReq >= th ? 1 : 0;
  return [armed, hit];
}
// ProphecyAttackWrist::Constrain: the hand's X axis within maxBend of the forearm (rows rotated in place); js/math.js
export const wristConstrain = M.wristConstrain;
const wrap = (a) => { a += Math.PI; return a - Math.floor(a / (2 * Math.PI)) * (2 * Math.PI) - Math.PI; };
const heading = (x, z) => (x * x + z * z > 1e-16 ? Math.atan2(x, z) : 0);
const unit = (v) => M.scale(v, 1 / Math.max(M.len(v), 1e-12));

export class SlashModel {
  constructor(c, lowerBuf, upperBuf) {
    this.c = c;
    this.lower = new MLP(lowerBuf, c.lower_model); this.upper = new MLP(upperBuf, c.upper_model);
    this.rootP = c.root_position_m; this.rootR = [].concat(...c.root_rotation); this.rootRT = M.transpose(this.rootR);
    this.footHalf = c.foot_half_dims; this.toeHalf = c.toe_half_dims; this.sole = c.sole_offset; this.ground = c.ground;
    this.gate = c.gate_threshold; this.pinFull = c.pin_full_strength_at;
    this.parents = c.parents; this.names = c.bone_names;
    const Lg = c.lower_geometry, Fg = c.full_geometry;
    this.lowerOff = Lg.local_offsets; this.fullOff = Fg.local_offsets; this.restOff = Lg.slash_rest_offsets_from_pelvis;
    this.coreSlot = this.names.map((n) => c.core_bones.indexOf(n));
    const limb = (spec, g, i, so) => ({ start: spec.start, mid: spec.mid, end: spec.end, toe: spec.toe ?? -1, so,
      pole: g.ik_local_pole_axis[i], toeOffset: g.ik_toe_offsets[i], toeAxis: g.ik_toe_axis[i] });
    this.legs = [0, 1].map((i) => limb(c.lower_limbs[i], Lg, i, 9 + 16 * i));
    this.arms = [0, 1].map((i) => limb(c.full_limbs[i], Fg, i, 60 + 15 * i));
    this.labels = c.attack_labels; this.tails = c.post_hit_tail_steps;
  }
  // ---- codec
  clean(v, upper) {
    if (upper) { for (let i = 0; i < 60; i += 6) W6(R6(v, i), v, i); for (const i of [63, 69, 78, 84]) W6(R6(v, i), v, i); }
    else { for (const i of [3, 12, 18, 28, 34]) W6(R6(v, i), v, i); v[24] = M.clamp(v[24], -1, 1); v[40] = M.clamp(v[40], -1, 1); }
  }
  rebase(inp, io, out, oo, upper, fromP, fromR, toP, toR) {
    const n = upper ? 90 : 41, tmp = new Float64Array(n);
    for (let i = 0; i < n; i++) tmp[i] = inp[io + i];
    this.clean(tmp, upper);
    const inv = M.transpose(toR);
    const pos = (o) => W(tmp, o, M.tr(M.sub(M.add(M.tr(V(tmp, o), fromR), fromP), toP), inv));
    const rot = (o) => W6(M.mul(M.mul(R6(tmp, o), fromR), inv), tmp, o);
    if (upper) for (const o of [60, 75]) { pos(o); rot(o + 3); rot(o + 9); }
    else {
      for (const o of [0, 9, 25]) pos(o);
      for (const o of [3, 12, 18, 28, 34]) rot(o);
      for (const o of [12, 18, 28, 34]) W6(R6(tmp, o), tmp, o);
    }
    for (let i = 0; i < n; i++) out[oo + i] = tmp[i];
  }
  // ---- feet
  axes(leg, P, R, toe) {
    const L = this.legs[leg], v = M.tr(L.toeOffset, R), tp = M.add(P, v);
    let U = M.row(R, 0), F = M.row(R, 1); const S = M.row(R, 2);
    if (M.dot(F, v) < 0) F = M.scale(F, -1); if (U[2] < 0) U = M.scale(U, -1);
    const TR = M.mul(M.axisAngleMatrix(L.toeAxis, M.clamp(toe, -1, 1) * TOE_ALPHA), R);
    let TF = M.row(TR, 0), TU = M.row(TR, 1); const TS = M.row(TR, 2);
    if (M.dot(TF, v) < 0) TF = M.scale(TF, -1); if (TU[2] < 0) TU = M.scale(TU, -1);
    return { fc: M.add(M.sub(tp, M.scale(F, this.footHalf[0])), M.scale(U, this.sole)), ff: F, fs: S, fu: U,
      tc: M.add(M.add(tp, M.scale(TF, this.toeHalf[0])), M.scale(TU, this.sole)), tf: TF, ts: TS, tu: TU };
  }
  static boxContact(c, f, s, u, half, blend) {  // BoxContact (locomotion manager), with its support point
    const sign = (a) => (a > 1e-5 ? -1 : a < -1e-5 ? 1 : 0);
    const fs = sign(f[2]), ss = sign(s[2]);
    const tilt = Math.asin(M.clamp(Math.abs(s[2]), 0, 1)), sc = M.clamp(tilt / Math.max(blend, 1e-6), 0, 1);
    const sup = [fs * half[0] * (fs !== 0 ? 1 : 0), ss * half[1] * sc, -half[2]];
    return { p: M.add(M.add(M.add(c, M.scale(f, sup[0])), M.scale(s, sup[1])), M.scale(u, sup[2])), sup };
  }
  static boxPoint(c, f, s, u, sup) { return M.add(M.add(M.add(c, M.scale(f, sup[0])), M.scale(s, sup[1])), M.scale(u, sup[2])); }
  lowest(leg, P, R, toe) {
    const a = this.axes(leg, P, R, toe), b = 8 * D2R;
    return Math.min(SlashModel.boxContact(a.fc, a.ff, a.fs, a.fu, this.footHalf, b).p[2], SlashModel.boxContact(a.tc, a.tf, a.ts, a.tu, this.toeHalf, b).p[2]);
  }
  pin(cand, cur, pins, steps) {
    this.clean(cand, false);
    for (let leg = 0; leg < 2; leg++) {
      const o = 9 + 16 * leg; let P = V(cand, o); const R = R6(cand, o + 3), toe = cand[o + 15];
      if (pins[leg] > 0) {
        const CR = R6(cur, o + 3), CT = M.clamp(cur[o + 15], -1, 1);
        const RV = M.rotationVectorBetween(CR, R), ang = M.len(RV), axis = M.safeNormal(RV);
        let PrevR = CR, PrevToe = CT, delta = [0, 0, 0];
        for (let st = 1; st <= steps; st++) {
          const t = st / steps, SR = M.mul(M.axisAngleMatrix(axis, ang * t), CR), ST = CT + (toe - CT) * t;
          const N = this.axes(leg, [0, 0, 0], SR, ST), B = this.axes(leg, [0, 0, 0], PrevR, PrevToe), bl = 8 * D2R;
          const FP = SlashModel.boxContact(N.fc, N.ff, N.fs, N.fu, this.footHalf, bl), TP = SlashModel.boxContact(N.tc, N.tf, N.ts, N.tu, this.toeHalf, bl);
          delta = M.add(delta, TP.p[2] < FP.p[2] ? M.sub(SlashModel.boxPoint(B.tc, B.tf, B.ts, B.tu, TP.sup), TP.p)
            : M.sub(SlashModel.boxPoint(B.fc, B.ff, B.fs, B.fu, FP.sup), FP.p));
          PrevR = SR; PrevToe = ST;
        }
        const CP = V(cur, o);
        P = M.add(P, M.scale(M.sub([CP[0] + delta[0], CP[1] + delta[1], P[2]], P), pins[leg]));
      }
      P[2] += Math.max(0, this.ground - this.lowest(leg, P, R, toe)); W(cand, o, P);
    }
  }
  // ---- skeleton
  frozenUpper(lower, pose, upper) {
    const PR = M.mul(R6(lower, 3), this.rootR), PP = M.add(M.tr(V(lower, 0), this.rootR), this.rootP);
    for (let i = 0; i < 25; i++) { pose.P[i] = M.add(M.tr(this.restOff[i], PR), PP); pose.R[i] = PR; }
    for (let i = 0; i < 25; i++) if (this.coreSlot[i] >= 0) W6(M.mul(pose.R[i], M.transpose(pose.R[this.parents[i]])), upper, this.coreSlot[i] * 6);
    for (const A of this.arms) {
      W(upper, A.so, M.tr(M.sub(pose.P[A.end], this.rootP), this.rootRT));
      W6(M.mul(pose.R[A.end], this.rootRT), upper, A.so + 3); W6(M.mul(pose.R[A.start], this.rootRT), upper, A.so + 9);
    }
    this.clean(upper, true);
  }
  solveLimb(pose, L, off, state, so = 0) {
    const o = L.so + so, SR = M.mul(R6(state, o + 9), this.rootR), ER = R6(state, o + 3), endRoot = V(state, o);
    pose.R[L.start] = SR; pose.P[L.mid] = M.add(pose.P[L.start], M.tr(off[L.mid], SR));
    pose.P[L.end] = M.add(M.tr(endRoot, this.rootR), this.rootP);
    let axis = M.sub(pose.P[L.end], pose.P[L.mid]);
    if (M.dot(axis, axis) <= 1e-16) axis = M.tr(off[L.end], SR);
    const norm = (v) => M.scale(v, 1 / Math.max(M.len(v), 1e-8));
    const plane = (v, n) => { const u = norm(n); return norm(M.sub(v, M.scale(u, M.dot(v, u)))); };
    const basis = (main, pole) => {
      const side = plane(pole, main); let up = M.cross(main, side);
      if (M.dot(up, up) <= 1e-16) up = M.cross(main, M.stablePerpendicular(main));
      up = norm(up); return M.fromRows(main, norm(M.cross(up, main)), up);
    };
    pose.R[L.mid] = M.mul(M.transpose(basis(norm(off[L.end]), L.pole[1])), basis(norm(axis), M.tr(L.pole[0], SR)));
    if (L.toe >= 0 && M.dot(M.row(pose.R[L.mid], 2), M.row(SR, 2)) < 0) {
      const u = norm(axis), calf = plane(M.row(pose.R[L.mid], 2), u), thigh = plane(M.row(SR, 2), u);
      const twist = Math.atan2(M.dot(M.cross(calf, thigh), u), M.dot(calf, thigh));
      pose.R[L.mid] = M.fromRows(...rows(pose.R[L.mid]).map((r) => M.rotateAroundAxis(r, u, twist)));
    }
    pose.R[L.end] = M.mul(ER, this.rootR);
    if (L.toe >= 0) {
      pose.P[L.toe] = M.add(M.tr(M.add(endRoot, M.tr(L.toeOffset, ER)), this.rootR), this.rootP);
      pose.R[L.toe] = M.mul(M.mul(M.axisAngleMatrix(L.toeAxis, M.clamp(state[o + 15], -1, 1) * TOE_ALPHA), ER), this.rootR);
    }
  }
  rawUpper(lower, lo, upper, uo, pose) {
    pose.P[0] = M.add(M.tr(V(lower, lo), this.rootR), this.rootP); pose.R[0] = M.mul(R6(lower, lo + 3), this.rootR);
    for (let i = 1; i < 17; i++) {
      if (this.coreSlot[i] < 0) continue;
      const p = this.parents[i]; pose.P[i] = M.add(pose.P[p], M.tr(this.fullOff[i], pose.R[p]));
      pose.R[i] = M.mul(R6(upper, uo + this.coreSlot[i] * 6), pose.R[p]);
    }
    for (const A of this.arms) {
      const p = this.parents[A.start]; pose.P[A.start] = M.add(pose.P[p], M.tr(this.fullOff[A.start], pose.R[p]));
      this.solveLimb(pose, A, this.fullOff, upper, uo);
    }
  }
  clampNeuralUpper(input, out) {  // the fast path's hand program, on the upper network's 90 deltas
    const up = new Float64Array(90);
    for (let i = 0; i < 90; i++) up[i] = input[90 + i] + out[i];
    this.clean(up, true);
    const pose = { P: [], R: [] }; pose.P[0] = V(input, 204); pose.R[0] = R6(input, 207);
    for (let b = 1; b < 17; b++) if (this.coreSlot[b] >= 0) {
      const p = this.parents[b]; pose.P[b] = M.add(pose.P[p], M.tr(this.fullOff[b], pose.R[p]));
      pose.R[b] = M.mul(R6(up, 6 * this.coreSlot[b]), pose.R[p]);
    }
    this.arms.forEach((A, side) => {
      const o = A.so, p = this.parents[A.start], rot = R6(up, o + 9);
      const shoulder = M.add(pose.P[p], M.tr(this.fullOff[A.start], pose.R[p])), elbow = M.add(shoulder, M.tr(this.fullOff[A.mid], rot));
      let hand = V(up, o); const d = M.sub(hand, elbow), dist = M.len(d), L = M.len(this.fullOff[A.end]);
      const lo = Math.max(0, L - 0.05), hi = L + 0.05;
      if (dist < lo || dist > hi) {
        const dir = dist > 1e-8 ? M.scale(d, 1 / dist) : M.safeNormal(M.tr(this.fullOff[A.end], rot));
        hand = M.add(elbow, M.scale(dir, M.clamp(dist, lo, hi))); W(up, o, hand);
      }
      if (side === 0) {
        const before = R6(up, o + 3), after = rows(before);
        // Set Left Hand Constraint's angle leeway (Attack mode; the agent's setting, the native default 55)
        if (wristConstrain(after, elbow, hand, this.leftWristDeg ?? 55)) {
          const a = [].concat(...after);
          for (let i = 0; i < 6; i++) up[o + 3 + i] += a[i] - before[i];
        }
      }
    });
    for (let i = 0; i < 90; i++) out[i] = up[i] - input[90 + i];
  }
  cone(old, cand, out) {  // SlashFastGeometry::Cone: the pelvis turn the feet allow (toe heading within 134.98°)
    for (let i = 0; i < 41; i++) if (!Number.isFinite(old[i]) || !Number.isFinite(cand[i])) return false;
    const OldPelvis = R6(old, 3), NewPelvis = R6(cand, 3), OP = M.row(OldPelvis, 1), NP = M.row(NewPelvis, 1);
    const OldYaw = heading(-OP[0], -OP[2]), NewYaw = heading(-NP[0], -NP[2]);
    const Bound = 134.98 * D2R, SeedBound = 135.0001 * D2R;
    let Lo = -3.141591, Hi = 3.141591, HoldLo = -3.141591, HoldHi = 3.141591;
    let SeedValid = OP[0] * OP[0] + OP[2] * OP[2] > 1e-16, Valid = NP[0] * NP[0] + NP[2] * NP[2] > 1e-16;
    for (let side = 0; side < 2; side++) {
      const toeOff = this.legs[side].toeOffset, o = 12 + 16 * side;
      const A = R6(old, o), B = R6(cand, o), T0 = M.tr(toeOff, A), DT = M.sub(M.tr(toeOff, B), T0);
      const DX = M.sub(M.row(B, 0), M.row(A, 0)), DY = M.sub(M.row(B, 1), M.row(A, 1));
      let Last = 0, Change = 0, Initial = 0;
      for (let k = 0; k < 257; k++) {
        const t = k * (1 / 256), YRaw = M.add(M.row(A, 1), M.scale(DY, t)), Y = unit(YRaw);
        const X = M.add(M.row(A, 0), M.scale(DX, t)), XRaw = M.sub(X, M.scale(Y, M.dot(X, Y)));
        const Up = M.scale(unit(XRaw), side === 0 ? 1 : -1), Toe = M.add(T0, M.scale(DT, t));
        const K = [-Up[2], 0, Up[0]], Den = 1 + Up[1], Cross = M.cross(K, Toe);
        const Level = M.add(M.add(Toe, Cross), M.scale(M.cross(K, Cross), 1 / Math.max(Den, 1e-8)));
        const geom = Den > 1e-8 && M.dot(YRaw, YRaw) > 1e-16 && M.dot(XRaw, XRaw) > 1e-16 && Level[0] * Level[0] + Level[2] * Level[2] > 1e-16;
        const H = heading(Level[0], Level[2]);
        if (k === 0) {
          Initial = wrap(OldYaw - H); SeedValid = SeedValid && geom && Math.abs(Initial) <= SeedBound;
          HoldLo = Math.max(HoldLo, -Bound - Initial); HoldHi = Math.min(HoldHi, Bound - Initial);
        } else {
          Change += wrap(H - Last);
          const off = Initial - Change;
          Lo = Math.max(Lo, (-Bound - off) / t); Hi = Math.min(Hi, (Bound - off) / t);
        }
        Valid = Valid && geom; Last = H;
      }
    }
    if (!SeedValid) return false;
    const Requested = wrap(NewYaw - OldYaw), Accept = Valid && Lo <= Hi;
    const Chosen = Accept ? Math.min(Math.max(Requested, Lo), Hi) : HoldLo <= HoldHi ? Math.min(Math.max(Requested, HoldLo), HoldHi) : 0;
    const src = Accept ? cand : old;
    for (let i = 0; i < 41; i++) out[i] = src[i];
    if (Accept ? Requested === Chosen : Chosen === 0) return true;
    const Turn = Accept ? wrap(OldYaw + Chosen - NewYaw) : Chosen;
    W6(M.mul(Accept ? NewPelvis : OldPelvis, M.yawMatrix(-Turn)), out, 3);
    return true;
  }
  // ---- one step: s = the 272-float state (target at 262 already in the native frame); returns the 437 outputs
  // (null on a geometric failure the game also rejects). opts.lowerOnly: the lower branch only (legs).
  run(s, opts = {}) {
    const out = new Float64Array(437), rootP = this.rootP, rootR = this.rootR;
    const target = V(s, 262), pelvis = M.add(M.tr(V(s, 41), rootR), rootP), D = M.sub(target, pelvis);
    if (D[0] * D[0] + D[2] * D[2] <= 1e-10) return null;
    const Hd = M.yawMatrix(-Math.atan2(D[0], D[2])), Og = [target[0], 0, target[2]];
    const prevLower = new Float64Array(41), curLower = new Float64Array(41), prevUpper = new Float64Array(90), curUpper = new Float64Array(90);
    this.rebase(s, 0, prevLower, 0, false, rootP, rootR, Og, Hd);
    this.rebase(s, 41, curLower, 0, false, rootP, rootR, Og, Hd);
    if (!opts.lowerOnly) { this.rebase(s, 82, prevUpper, 0, true, rootP, rootR, Og, Hd); this.rebase(s, 172, curUpper, 0, true, rootP, rootR, Og, Hd); }
    // learned lower
    const n1 = new Float64Array(51);
    n1.set(curLower, 0); for (let i = 0; i < 5; i++) n1[41 + i] = s[265 + i]; n1[48] = target[1];
    const r1 = this.lower.run(n1);
    const cand = new Float64Array(41), root = new Float64Array(41);
    for (let i = 0; i < 41; i++) cand[i] = curLower[i] + r1[i];
    this.rebase(cand, 0, root, 0, false, Og, Hd, rootP, rootR);
    const pins = [0, 1].map((i) => M.clamp(M.clamp(2 / (1 + Math.exp(-r1[41 + i])) - 1, 0, 1) / this.pinFull, 0, 1));
    this.pin(root, s.subarray ? s.subarray(41, 82) : Array.from(s).slice(41, 82), pins, 4);
    // native cone (in the heading frame), back to the native frame
    const coneIn = new Float64Array(41), coneOut = new Float64Array(41);
    this.rebase(root, 0, coneIn, 0, false, rootP, rootR, Og, Hd);
    if (!this.cone(curLower, coneIn, coneOut)) return null;
    const R = new Float64Array(41);
    this.rebase(coneOut, 0, R, 0, false, Og, Hd, rootP, rootR);
    // calf band: the foot within 5 cm of the calf length, not below the floor
    for (let i = 0; i < 2; i++) {
      const L = this.legs[i], o = 9 + 16 * i, thigh = R6(R, o + 9);
      const knee = M.add(M.add(V(R, 0), M.tr(this.lowerOff[L.start], R6(R, 3))), M.tr(this.lowerOff[L.mid], thigh));
      const foot = V(R, o), d = M.sub(foot, knee), dist = M.len(d), len = M.len(this.lowerOff[L.end]);
      const lo = Math.max(0, len - 0.05), hi = len + 0.05;
      const floor = foot[2] + this.ground - this.lowest(i, foot, R6(R, o + 3), R[o + 15]);
      if (dist >= lo && dist <= hi && foot[2] >= floor) continue;
      const gap = floor - knee[2];
      if (gap > hi + 1e-6) return null;
      const dir = dist > 1e-8 ? M.scale(d, 1 / dist) : M.safeNormal(M.tr(this.lowerOff[L.end], thigh));
      let fixed = M.add(knee, M.scale(dir, M.clamp(dist, lo, hi)));
      if (fixed[2] < floor) {
        const xy = Math.sqrt(d[0] * d[0] + d[1] * d[1]), ax = xy > 1e-8 ? [d[0] / xy, d[1] / xy, 0] : [1, 0, 0];
        fixed = M.add(knee, M.scale(ax, M.clamp(xy, Math.sqrt(Math.max(1e-12, lo * lo - gap * gap)), Math.sqrt(Math.max(1e-12, hi * hi - gap * gap)))));
        fixed[2] = floor;
      }
      W(R, o, fixed);
    }
    const nextLower = new Float64Array(41);
    this.rebase(R, 0, nextLower, 0, false, rootP, rootR, Og, Hd);
    if (opts.lowerOnly) {
      this.rebase(nextLower, 0, out, 0, false, Og, Hd, rootP, rootR);
      const legs = { P: [], R: [] };
      legs.P[0] = M.add(M.tr(V(R, 0), rootR), rootP); legs.R[0] = M.mul(R6(R, 3), rootR);
      for (const L of this.legs) legs.P[L.start] = M.add(M.tr(this.restOff[L.start], legs.R[0]), legs.P[0]);
      for (const L of this.legs) this.solveLimb(legs, L, this.lowerOff, out);
      for (let b = 17; b < 25; b++) { W(out, 131 + b * 3, legs.P[b]); for (let r = 0; r < 3; r++) W(out, 206 + b * 9 + r * 3, M.row(legs.R[b], r)); }
      out[435] = pins[0]; out[436] = pins[1];
      return out;
    }
    // upper: the frozen (rest) upper of the current and next lower, the network's history carried across
    const cur41 = Array.from(s).slice(41, 82);
    const curBase = new Float64Array(90), baseUpper = new Float64Array(90), curHeld = new Float64Array(90), nextHeld = new Float64Array(90);
    const curPose = { P: [], R: [] }, frozenPose = { P: [], R: [] };
    this.frozenUpper(cur41, curPose, curBase); this.frozenUpper(R, frozenPose, baseUpper);
    this.rebase(curBase, 0, curHeld, 0, true, rootP, rootR, Og, Hd);
    this.rebase(baseUpper, 0, nextHeld, 0, true, rootP, rootR, Og, Hd);
    const nextUpper = new Float64Array(90);
    for (let i = 0; i < 90; i++) nextUpper[i] = nextHeld[i] + (curUpper[i] - curHeld[i]);
    this.clean(nextUpper, true);
    const n2 = new Float64Array(217);
    n2.set(prevUpper, 0); n2.set(nextUpper, 90); n2[180] = target[1];
    for (let i = 0; i < 5; i++) n2[181 + i] = s[265 + i];
    for (let i = 0; i < 9; i++) { n2[186 + i] = prevLower[i]; n2[195 + i] = curLower[i]; n2[204 + i] = nextLower[i]; }
    n2[213] = s[270]; n2[214] = s[271];
    const raw = this.upper.run(n2), nu = new Float64Array(92);
    for (let i = 0; i < 90; i++) nu[i] = raw[i];
    nu[90] = sigmoid(raw[90]); nu[91] = sigmoid(raw[91]);
    this.clampNeuralUpper(n2, nu);
    // Finish
    for (let i = 0; i < 90; i++) nextUpper[i] += nu[i];
    this.clean(nextUpper, true);
    this.rebase(nextLower, 0, out, 0, false, Og, Hd, rootP, rootR);
    this.rebase(nextUpper, 0, out, 41, true, Og, Hd, rootP, rootR);
    for (const L of this.legs) this.solveLimb(frozenPose, L, this.lowerOff, out);
    const [armed, hit] = phaseLatches(s[270], s[271], nu[90], nu[91], this.gate);
    out[431] = armed; out[432] = hit;
    const base = { P: [], R: [] }, candP = { P: [], R: [] };
    this.rawUpper(out, 0, baseUpper, 0, base); this.rawUpper(out, 0, out, 41, candP);
    for (let i = 0; i < 25; i++) {
      const P = i < 17 ? M.add(frozenPose.P[i], M.sub(candP.P[i], base.P[i])) : frozenPose.P[i];
      const Rr = i < 17 ? M.mul(M.mul(candP.R[i], M.transpose(base.R[i])), frozenPose.R[i]) : frozenPose.R[i];
      W(out, 131 + i * 3, P); for (let r = 0; r < 3; r++) W(out, 206 + i * 9 + r * 3, M.row(Rr, r));
    }
    out[433] = nu[90]; out[434] = nu[91]; out[435] = pins[0]; out[436] = pins[1];
    return out;
  }
}
