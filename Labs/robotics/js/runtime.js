// The game's NN locomotion step for one agent, run policy only (Run181751 lower + Upper82500), as in
// AProphecyNNLocomotionManager: BuildInputBatch -> lower NN -> ApplyOutputBatch (residual, foot pins, foot roll,
// ground clamp) -> AdvanceAgentMover (rebase + mover) -> BuildUpperInputBatch -> upper NN -> ApplyUpperOutputBatch,
// then DecodeLocomotionPose for the published pair. No Blueprint add-ons (root magic, speed limits, window
// smoothing, walk checkpoint, tempering, pelvis inertia...).
import * as M from './math.js';
import { stepLocomotion, predictFutureRoots, newMoverState, cloneMover, signedAngleDelta, Mode, isRootBalanceActive } from './mover.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)
// the PoseAgent Blueprint's SetRootSelfBalancing (tick debugging): 60 cm/s, input .05, 2 Hz, damping 1, 30 cm/s, 1 cm
// (its magic thresholds, 10000 cm/s and deg/s, never gate here)
// the PoseAgent Blueprint's Set Left Hand Constraint (tick debugging): enabled, Mode All, Angle Leeway 10 deg. Attacks: in
// the attack decoder, with the recurrent state (js/slash.js leftWristDeg); locomotion, parry and dodge: on the published
// pose endpoints only (Agent.published), not the recurrent buffers (Docs/LeftHandConstraint.md, LeftHandAngularLeeway.md)
export const LEFT_HAND_LEEWAY = 10;
// the PoseAgent Blueprint's tick debugging: Set Root Pelvis Bounds (on, 20 cm; Docs/RootPelvisBounds.md) and Set Root
// Velocity Limits (900 cm/s, 800 deg/s, on; Docs/RootVelocityLimits.md)
export const ROOT_PELVIS_BOUNDS = 0.2, ROOT_LIMITS = { lin: 9, ang: 800 * Math.PI / 180 };
export const ROOT_BALANCE = { speedThreshold: 0.6, inputThreshold: 0.05, frequencyHz: 2, dampingRatio: 1, maximumSpeed: 0.3, tolerance: 0.01 };

export const STEP = 1 / 30;  // NNUpdateHz
const SD = 41, UD = 90;
const POS = [9, 25], ROT = [12, 28], THIGH = [18, 34], TOE = [24, 40];

export class Rig {
  constructor(c) {
    this.c = c;
    this.names = c.body_names; this.parents = c.parents_body;
    this.offsets = c.local_offsets_m; this.upperOffsets = c.upper_local_offsets_m;
    this.mss = c.max_speed_scale_final; this.mtr = c.max_turn_rate_scale_final; this.pds = c.pose_delta_scale_final;
    this.seedRot = [].concat(...c.seed_root_rotation_rows);
    this.toeAlpha = c.ik_toe_alpha_rad;
    this.limbs = c.ik_limb_specs.map((s, i) => ({ start: s.start, mid: s.mid, end: s.end, toe: s.toe,
      poles: c.ik_local_pole_axes[i], toeOffset: c.ik_toe_offsets_m[i], toeAxis: c.ik_toe_axes[i] }));
    const fr = c.foot_roll;
    this.footHalf = fr.foot_half_dims_m; this.toeHalf = fr.toe_half_dims_m; this.sole = fr.sole_vertical_offset_m;
    this.sideBlend = fr.side_blend_deg * Math.PI / 180; this.pinScale = fr.pin_ste_scale; this.ground = fr.ground_y;
    this.rollSteps = Math.max(1, fr.integration_steps);
    this.arms = c.arm_specs.map((s, i) => ({ start: s.start, mid: s.mid, end: s.end, lengths: c.arm_limb_lengths_m[i] }));
    this.coreSlot = new Array(25).fill(-1);
    c.core_bones.forEach((n, i) => { this.coreSlot[this.names.indexOf(n)] = i; });
    this.coreIndex = c.core_bones.map((n) => this.names.indexOf(n));
    this.restFromPelvis = [];
    for (let i = 0; i < 25; i++) this.restFromPelvis.push(i === 0 ? [0, 0, 0] : M.add(this.restFromPelvis[this.parents[i]], this.upperOffsets[i]));
    this.forearmIdle = c.forearm_idle_ue.map((q) => [-q[0], q[1], -q[2], q[3]]);
    this.seeds = c.seed_phase_states;
    this.idle = c.upper_idle_seed;
  }

  // ---- lower helpers
  cleanState(s) {
    for (const o of [3, 12, 18, 28, 34]) M.writeRot6(M.matrixFromRot6(s, o), s, o);
    s[24] = M.clamp(s[24], -1, 1); s[40] = M.clamp(s[40], -1, 1);
  }
  rebaseStateRoot(s, delta, yawDelta) {
    const from = this.seedRot, toInv = M.transpose(M.mul(from, M.yawMatrix(-yawDelta)));
    for (const o of [0, 9, 25]) M.writeV3(s, o, M.tr(M.sub(M.tr(M.readV3(s, o), from), delta), toInv));
    for (const o of [3, 12, 18, 28, 34]) M.writeRot6(M.mul(M.mul(M.matrixFromRot6(s, o), from), toInv), s, o);
    this.cleanState(s);
  }
  // up: index of the vertical axis (2 in the lower frame, 1 in the lab world)
  footAxes(limb, footPos, footRot, toe, up = 2) {
    const toePos = M.add(footPos, M.tr(limb.toeOffset, footRot));
    let upv = M.row(footRot, 0), fwd = M.row(footRot, 1);
    const side = M.row(footRot, 2), toeVec = M.sub(toePos, footPos);
    if (M.dot(fwd, toeVec) < 0) fwd = M.scale(fwd, -1);
    if (upv[up] < 0) upv = M.scale(upv, -1);
    const footCenter = M.add(M.sub(toePos, M.scale(fwd, this.footHalf[0])), M.scale(upv, this.sole));
    const toeRot = M.mul(M.axisAngleMatrix(limb.toeAxis, M.clamp(toe, -1, 1) * this.toeAlpha), footRot);
    let tf = M.row(toeRot, 0), tu = M.row(toeRot, 1);
    const ts = M.row(toeRot, 2);
    if (M.dot(tf, toeVec) < 0) tf = M.scale(tf, -1);
    if (tu[up] < 0) tu = M.scale(tu, -1);
    const toeCenter = M.add(M.add(toePos, M.scale(tf, this.toeHalf[0])), M.scale(tu, this.sole));
    return { fc: footCenter, ff: fwd, fs: side, fu: upv, tc: toeCenter, tf, ts, tu };
  }
  boxContact(c, f, s, u, half) {
    const sgn = (a) => (a > 1e-5 ? -1 : a < -1e-5 ? 1 : 0);
    const fsg = sgn(f[2]), ssg = sgn(s[2]);
    const tilt = Math.asin(M.clamp(Math.abs(s[2]), 0, 1));
    const sscale = M.clamp(tilt / Math.max(this.sideBlend, 1e-6), 0, 1);
    const sup = [fsg * half[0] * (fsg !== 0 ? 1 : 0), ssg * half[1] * sscale, -half[2]];
    return { p: this.boxPoint(c, f, s, u, sup), sup };
  }
  boxPoint(c, f, s, u, sup) { return M.add(M.add(M.add(c, M.scale(f, sup[0])), M.scale(s, sup[1])), M.scale(u, sup[2])); }
  lowestFootZ(limb, pos, rot, toe) {
    const a = this.footAxes(limb, pos, rot, toe);
    return Math.min(this.boxContact(a.fc, a.ff, a.fs, a.fu, this.footHalf).p[2], this.boxContact(a.tc, a.tf, a.ts, a.tu, this.toeHalf).p[2]);
  }
  footRollDelta(limb, curRot, curToe, predRot, predToe) {
    const rv = M.rotationVectorBetween(curRot, predRot), angle = M.len(rv), axis = M.safeNormal(rv);
    let total = [0, 0, 0], prevRot = curRot, prevToe = curToe;
    for (let k = 1; k <= this.rollSteps; k++) {
      const t = k / this.rollSteps;
      const stepRot = M.mul(M.axisAngleMatrix(axis, angle * t), curRot), stepToe = curToe + (predToe - curToe) * t;
      const n = this.footAxes(limb, [0, 0, 0], stepRot, stepToe);
      const nf = this.boxContact(n.fc, n.ff, n.fs, n.fu, this.footHalf), nt = this.boxContact(n.tc, n.tf, n.ts, n.tu, this.toeHalf);
      const p = this.footAxes(limb, [0, 0, 0], prevRot, prevToe);
      const pf = this.boxPoint(p.fc, p.ff, p.fs, p.fu, nf.sup), pt = this.boxPoint(p.tc, p.tf, p.ts, p.tu, nt.sup);
      total = M.add(total, nt.p[2] < nf.p[2] ? M.sub(pt, nt.p) : M.sub(pf, nf.p));
      prevRot = stepRot; prevToe = stepToe;
    }
    return total;
  }
  // ---- upper helpers
  cleanUpper(s) {
    for (let o = 0; o < 60; o += 6) M.writeRot6(M.matrixFromRot6(s, o), s, o);
    for (const o of [63, 69, 78, 84]) M.writeRot6(M.matrixFromRot6(s, o), s, o);
  }
  lowerToHeading(s, po, ro, out, oo = 0) {
    M.writeV3(out, oo, M.tr(M.readV3(s, po), this.seedRot));
    M.writeRot6(M.mul(M.matrixFromRot6(s, ro), this.seedRot), out, oo + 3);
  }
  upperBaseFromLower(lower, out) {
    out.fill(0);
    for (let o = 0; o < 60; o += 6) { out[o] = 1; out[o + 4] = 1; }
    const pp = M.readV3(lower, 0), pr = M.matrixFromRot6(lower, 3), ph = M.mul(pr, this.seedRot);
    this.arms.forEach((arm, i) => {
      const o = 60 + i * 15;
      M.writeV3(out, o, M.tr(M.add(pp, M.tr(this.restFromPelvis[arm.end], pr)), this.seedRot));
      M.writeRot6(ph, out, o + 3); M.writeRot6(ph, out, o + 9);
    });
    this.cleanUpper(out);
  }
  seedUpperIdle(lower, out) {
    for (let i = 0; i < 60; i++) out[i] = this.idle[i];
    const pp = M.tr(M.readV3(lower, 0), this.seedRot), pr = M.mul(M.matrixFromRot6(lower, 3), this.seedRot);
    for (const o of [60, 75]) {
      M.writeV3(out, o, M.add(pp, M.tr(M.readV3(this.idle, o), pr)));
      M.writeRot6(M.mul(M.matrixFromRot6(this.idle, o + 3), pr), out, o + 3);
      M.writeRot6(M.mul(M.matrixFromRot6(this.idle, o + 9), pr), out, o + 9);
    }
    this.cleanUpper(out);
  }
  rebaseUpper(s, delta, yawDelta) {
    const inv = M.transpose(M.yawMatrix(-yawDelta));
    for (const o of [60, 75]) {
      M.writeV3(s, o, M.tr(M.sub(M.readV3(s, o), delta), inv));
      M.writeRot6(M.mul(M.matrixFromRot6(s, o + 3), inv), s, o + 3);
      M.writeRot6(M.mul(M.matrixFromRot6(s, o + 9), inv), s, o + 9);
    }
    this.cleanUpper(s);
  }
  // the UE boundary's forearm convention on a defense pose (ProphecyNNDefenseRuntime DefenseForearmRoll; Set Special
  // Forearm Roll Correction, on by default): each forearm carries the idle local roll with its upper arm, swung to the
  // wrist; with the fixed hand attachment (Set NN Wrist Freedom's Free Position off, the default) the hand then sits at
  // its rest offset from the forearm. A world pose, in place; the policy's own state is untouched.
  defenseForearms(pose, fixedArms = true) {
    if (globalThis.__noRollFix) return pose;
    this.arms.forEach((a, side) => {
      pose.R[a.mid] = this.forearmRotation(this.upperOffsets[a.end], M.sub(pose.P[a.end], pose.P[a.mid]), pose.R[a.start], side);
      if (fixedArms) pose.P[a.end] = M.add(pose.P[a.mid], M.tr(this.upperOffsets[a.end], pose.R[a.mid]));
    });
    return pose;
  }
  forearmRotation(localAxis, elbowToHand, upperArmRot, side) {
    const ref = M.quatMul(M.matrixToQuat(upperArmRot), this.forearmIdle[side]);
    const from = M.quatRotate(ref, M.safeNormal(localAxis));
    const to = M.safeNormal(elbowToHand, from);
    const d = M.clamp(M.dot(from, to), -1, 1);
    let swing;
    if (d >= -0.999999) { const c = M.cross(from, to); swing = M.quatNormalize([c[0], c[1], c[2], 1 + d]); }
    else {
      let ax = M.cross(from, [1, 0, 0]);
      if (M.dot(ax, ax) < 1e-10) ax = M.cross(from, [0, 1, 0]);
      ax = M.safeNormal(ax); swing = [ax[0], ax[1], ax[2], 0];
    }
    return M.quatToMatrix(M.quatMul(swing, ref));
  }

  // DecodeLocomotionPose: 25 bones in the lower (component) frame, metres, row matrices.
  decode(lower, upper, clamps = {}) {
    const P = new Array(25), R = new Array(25);
    P[0] = M.readV3(lower, 0); R[0] = M.matrixFromRot6(lower, 3);
    const seedT = M.transpose(this.seedRot);
    for (let b = 1; b < 25; b++) {
      if (P[b]) continue;
      const p = this.parents[b], slot = this.coreSlot[b];
      if (slot >= 0) {
        P[b] = M.add(P[p], M.tr(this.upperOffsets[b], R[p]));
        R[b] = M.mul(M.matrixFromRot6(upper, slot * 6), R[p]);
        continue;
      }
      const ai = this.arms.findIndex((a) => a.start === b);
      if (ai >= 0) {
        const a = this.arms[ai], o = 60 + ai * 15;
        P[a.start] = M.add(P[p], M.tr(this.upperOffsets[a.start], R[p]));
        R[a.start] = M.mul(M.matrixFromRot6(upper, o + 9), seedT);
        P[a.mid] = M.add(P[a.start], M.tr(this.upperOffsets[a.mid], R[a.start]));
        const end = M.tr(M.readV3(upper, o), seedT);
        let lowerAxis = M.sub(end, P[a.mid]);
        lowerAxis = M.scale(M.safeNormal(lowerAxis, M.safeNormal(M.tr(this.upperOffsets[a.end], R[a.start]))), a.lengths[1]);
        P[a.end] = M.add(P[a.mid], lowerAxis);
        R[a.end] = M.mul(M.matrixFromRot6(upper, o + 3), seedT);
        R[a.mid] = this.forearmRotation(this.upperOffsets[a.end], lowerAxis, R[a.start], ai);
        continue;
      }
      const li = this.limbs.findIndex((l) => l.start === b);
      if (li >= 0) {
        const l = this.limbs[li];
        P[l.start] = M.add(P[0], M.tr(this.offsets[l.start], R[0]));
        R[l.start] = M.matrixFromRot6(lower, THIGH[li]);
        P[l.mid] = M.add(P[l.start], M.tr(this.offsets[l.mid], R[l.start]));
        let end = M.readV3(lower, POS[li]);
        if (clamps.foot) {
          const max = M.len(this.offsets[l.mid]) + M.len(this.offsets[l.end]) + (clamps.footLeeway || 0), d = M.sub(end, P[l.start]);
          if (max > 0 && M.dot(d, d) > max * max) end = M.add(P[l.start], M.scale(d, max / M.len(d)));
        }
        if (clamps.calf) {
          const L = M.len(this.offsets[l.end]), d = M.sub(end, P[l.mid]);
          const lw = clamps.calfLeeway || 0;
          if (L > 0 && M.dot(d, d) > 1e-8) { const dist = M.len(d); end = M.add(P[l.mid], M.scale(d, M.clamp(dist, Math.max(0, L - lw), L + lw) / dist)); }
        }
        P[l.end] = end;
        R[l.mid] = M.calfRotationFromHinge(this.offsets[l.mid], this.offsets[l.end], l.poles[0], l.poles[1], R[l.start], M.sub(end, P[l.mid]));
        R[l.end] = M.matrixFromRot6(lower, ROT[li]);
        P[l.toe] = M.add(end, M.tr(l.toeOffset, R[l.end]));
        R[l.toe] = M.mul(M.axisAngleMatrix(l.toeAxis, M.clamp(lower[TOE[li]], -1, 1) * this.toeAlpha), R[l.end]);
      }
    }
    return { P, R };
  }
  // lab/robotics: the inverse of decode + toWorld. A 25-bone world pose -> the NN's lower (41) and upper (90) states
  // about root / yaw, so the NN can start from a pose it did not make (the physical robot's, js/app.js leaveRobot).
  // Exact for poses decode made (the elbow / calf come back from the hinges and IK anyway).
  encode(pose, root, yaw) {
    const m = M.mul(this.seedRot, M.transpose(M.yawMatrix(yaw))), mT = M.transpose(m);
    const P = pose.P.map((p) => M.tr(M.sub(p, root), mT)), R = pose.R.map((r) => M.mul(r, mT));
    const lower = new Float64Array(SD), upper = new Float64Array(UD);
    M.writeV3(lower, 0, P[0]); M.writeRot6(R[0], lower, 3);
    this.limbs.forEach((l, li) => {
      M.writeV3(lower, POS[li], P[l.end]); M.writeRot6(R[l.end], lower, ROT[li]); M.writeRot6(R[l.start], lower, THIGH[li]);
      const ax = M.safeNormal(l.toeAxis), rv = M.rotationVectorBetween(R[l.end], R[l.toe]);
      lower[TOE[li]] = M.clamp(M.dot(rv, ax) / this.toeAlpha, -1, 1);
    });
    this.cleanState(lower);
    this.coreIndex.forEach((b, slot) => M.writeRot6(M.mul(R[b], M.transpose(R[this.parents[b]])), upper, slot * 6));
    this.arms.forEach((a, ai) => {
      const o = 60 + ai * 15;
      M.writeV3(upper, o, M.tr(P[a.end], this.seedRot));
      M.writeRot6(M.mul(R[a.end], this.seedRot), upper, o + 3); M.writeRot6(M.mul(R[a.start], this.seedRot), upper, o + 9);
    });
    this.cleanUpper(upper);
    return { lower, upper };
  }
  // Lower-frame pose -> lab world (training frame: Y up, metres; three.js uses it as is).
  toWorld(pose, root, yaw) {
    const m = M.mul(this.seedRot, M.transpose(M.yawMatrix(yaw)));
    return { P: pose.P.map((p) => M.add(root, M.tr(p, m))), R: pose.R.map((r) => M.mul(r, m)) };
  }
}

export class Agent {
  constructor(rig, opts = {}) {
    this.rig = rig;
    this.opts = { horizon: 1, sword: false, clampFoot: false, clampCalf: false, calfLeeway: 0, ...opts };
    this.input = new Float64Array(152); this.uinput = new Float64Array(281);
    this.reset([0, 0, 0], 0);
  }
  reset(root, yaw, phase = 1) {
    const r = this.rig, S = (a) => Float64Array.from(a);
    this.prev = S(r.seeds[Math.max(0, phase - 1)]); this.cur = S(r.seeds[phase]);
    this.pub = S(this.cur); this.prevPub = S(this.cur);
    this.curRoot = [...root]; this.prevRoot = [...root]; this.pubRoot = [...root]; this.prevPubRoot = [...root];
    this.curYaw = this.prevYaw = this.pubYaw = this.prevPubYaw = yaw;
    this.mover = newMoverState(root[0], root[2], yaw);
    this.intent = { mode: Mode.Walk, speed_direction: 0, speed_amplitude: 0, orientation_yaw: yaw, speed_scale: 1, turn_scale: 1 };
    this.uPrev = new Float64Array(UD); this.uCur = new Float64Array(UD); this.uBase = new Float64Array(UD);
    r.upperBaseFromLower(this.cur, this.uBase);
    r.seedUpperIdle(this.prev, this.uPrev); r.seedUpperIdle(this.cur, this.uCur);
    this.uPub = S(this.uCur); this.uPrevPub = S(this.uCur);
    this.headPrev = new Float64Array(9); this.headCur = new Float64Array(9);
    r.lowerToHeading(this.prev, 0, 3, this.headPrev); r.lowerToHeading(this.cur, 0, 3, this.headCur);
    this.win = null; this.pubWin = null; this.prevPubWin = null;  // the NN's root window, see buildInput
    this.pin = [0, 0]; this.prevPin = [0, 0]; this.steps = 0; this.vy = 0; this.ctl = null;  // vy: the lab's root fall speed (not used by the NN)
    this.shown = null;  // lab/robotics: a published pair another model made this step (the parry, js/parry.js), else decoded
    this.physPrev = null; this.uPhysPrev = null;  // the last physical feedback samples (physicalFeedback)
    this.balance = null;  // lab/robotics: the prepared root balance spring this step (prepareBalance); balanceCfg / balanceTarget stay
    this.magic = null;  // lab/robotics: the root's magic velocity { v: world m/s, yaw: rad/s } (js/hitevent.js step)
  }
  // lab/robotics: reset with the NN's history set to given world poses (Rig.encode) instead of the seed phase: the
  // current pose about root / yaw and the previous one about prevRoot / prevYaw (the root a step earlier: its motion
  // and the pose change are the velocities the NN reads). The mover starts at root / yaw, at rest.
  resetToPose(pose, root, yaw, prevPose = pose, prevRoot = root, prevYaw = yaw) {
    this.reset(root, yaw);
    const r = this.rig, cur = r.encode(pose, root, yaw), prev = r.encode(prevPose, prevRoot, prevYaw);
    this.cur = cur.lower; this.prev = prev.lower; this.pub = Float64Array.from(cur.lower); this.prevPub = Float64Array.from(prev.lower);
    this.uCur = cur.upper; this.uPrev = prev.upper; this.uPub = Float64Array.from(cur.upper); this.uPrevPub = Float64Array.from(prev.upper);
    this.prevRoot = [...prevRoot]; this.prevPubRoot = [...prevRoot]; this.prevYaw = this.prevPubYaw = prevYaw;
    r.upperBaseFromLower(this.cur, this.uBase);
    r.lowerToHeading(this.prev, 0, 3, this.headPrev); r.lowerToHeading(this.cur, 0, 3, this.headCur);
  }
  // lab/robotics: Set Root Pelvis Bounds (ProphecyRootPelvisBounds): with the pelvis simulated, a root more than R from
  // it (horizontally) moves to the nearest point on that circle, a pose-preserving translation (translateRoot). Returns
  // the offset (world m) or null. The caller skips full attacks, defense, robotics and a non-simulated pelvis.
  boundToPelvis(pelvis, R = ROOT_PELVIS_BOUNDS) {
    const dx = this.curRoot[0] - pelvis[0], dz = this.curRoot[2] - pelvis[2], n = Math.hypot(dx, dz);
    if (!(n > R)) return null;
    const dw = [pelvis[0] + dx * R / n - this.curRoot[0], 0, pelvis[2] + dz * R / n - this.curRoot[2]];
    this.translateRoot(dw); return dw;
  }
  // every root (current, previous, published, the mover, the drawn windows) by one world offset, the recurrent states
  // (lower, upper, published, the physical feedback history) rebased so every world pose stays; height unchanged
  translateRoot(dw) {
    const r = this.rig, loc = (yaw) => M.tr(dw, M.yawMatrix(yaw));
    r.rebaseStateRoot(this.cur, loc(this.curYaw), 0); r.rebaseStateRoot(this.prev, loc(this.prevYaw), 0);
    r.rebaseStateRoot(this.pub, loc(this.pubYaw), 0); r.rebaseStateRoot(this.prevPub, loc(this.prevPubYaw), 0);
    r.rebaseUpper(this.uCur, loc(this.curYaw), 0); r.rebaseUpper(this.uPrev, loc(this.prevYaw), 0);
    r.rebaseUpper(this.uPub, loc(this.pubYaw), 0); r.rebaseUpper(this.uPrevPub, loc(this.prevPubYaw), 0);
    if (this.physPrev) r.rebaseStateRoot(this.physPrev, loc(this.curYaw), 0);
    if (this.uPhysPrev) r.rebaseUpper(this.uPhysPrev, loc(this.curYaw), 0);
    const sh = (p) => [p[0] + dw[0], p[1], p[2] + dw[2]];
    this.curRoot = sh(this.curRoot); this.prevRoot = sh(this.prevRoot); this.pubRoot = sh(this.pubRoot); this.prevPubRoot = sh(this.prevPubRoot);
    this.mover.position.x += dw[0]; this.mover.position.z += dw[2];
    for (const w of [this.win, this.pubWin, this.prevPubWin]) if (w) for (let k = 0; k < w.length; k += 4) { w[k] += dw[0]; w[k + 2] += dw[2]; }
    r.upperBaseFromLower(this.cur, this.uBase);
  }
  // World stick (x, z in the mover frame, length <= 1), facing yaw or null to keep, run flag.
  setInput(moveX, moveZ, run, facingYaw = null) {
    const amp = Math.min(Math.hypot(moveX, moveZ), 1);
    this.intent.mode = run ? Mode.Run : Mode.Walk;
    this.intent.speed_amplitude = amp;
    this.intent.speed_direction = amp < 1e-8 ? 0 : signedAngleDelta(this.mover.yaw, Math.atan2(moveX, moveZ));
    if (facingYaw !== null) this.intent.orientation_yaw = facingYaw;
  }
  // lab/robotics: root self balancing (the game's SetRootSelfBalancing, ProphecyRootBalance::Prepare), once per policy
  // step: balanceCfg = the spring's settings (m, m/s; null = off), balanceTarget(agent) -> {x, z} (the flat feet
  // midpoint, physical feet when simulated) or null when not allowed (Get Up, a full attack, suspended after a hit).
  // The input / speed gates are checked before the feet are sampled. The spring then drives the 8 future roots and the
  // actual move (js/mover.js).
  prepareBalance() {
    const c = this.balanceCfg; this.balance = null;
    if (!c || !this.balanceTarget || !isRootBalanceActive(this.mover, this.intent, c)) return;
    const t = this.balanceTarget(this); if (t) this.balance = { ...c, target: t };
  }
  buildInput() {
    const r = this.rig, x = this.input, c = this.cur, p = this.prev;
    let w = 0;
    for (let i = 0; i < SD; i++) x[w++] = c[i];
    for (let i = 0; i < SD; i++) x[w++] = p[i];
    for (let i = 0; i < 3; i++) x[w++] = (c[i] - p[i]) / r.pds;
    for (let i = 9; i < SD; i++) x[w++] = (c[i] - p[i]) / r.pds;
    const d = M.tr(M.sub(this.curRoot, this.prevRoot), M.yawMatrix(this.prevYaw));
    x[w++] = d[0] / r.mss; x[w++] = d[2] / r.mss; x[w++] = M.wrapAngle(this.curYaw - this.prevYaw) / r.mtr;
    // a root controller (wall run) can own the root: it supplies the future window and advances the mover
    const ctl = this.rootCtl && this.rootCtl.owns(this);
    const fut = ctl ? this.rootCtl.future(this, STEP) : predictFutureRoots(this.mover, this.intent, STEP, 8, this.balance), ym = M.yawMatrix(this.curYaw);
    const mg = this.magic;  // magic velocity: added after the mover's prediction, velocity x horizon (the game's window)
    // root velocity limits (ProphecyRootSpeedLimits): every segment of the window (the current root, then the 8 future
    // roots, magic included) within the caps; one linear and one angular scale about root0 keep its shape. When they
    // bind, the mover then takes exactly the encoded root1 (step)
    const lim = typeof this.opts.rootLimits === "function" ? this.opts.rootLimits() : this.opts.rootLimits; this.limited = null;  // (a function: live settings, the player)
    if (lim && !ctl) {
      let px = this.curRoot[0], pz = this.curRoot[2], py = 0, vl = 0, va = 0;
      const pts = fut.map((f, k) => { const h = (k + 1) * STEP; return [f.x + (mg ? mg.v[0] * h : 0), f.z + (mg ? mg.v[2] * h : 0), M.wrapAngle(f.yaw - this.curYaw) + (mg ? mg.yaw * h : 0)]; });
      for (const p of pts) { vl = Math.max(vl, Math.hypot(p[0] - px, p[1] - pz) / STEP); va = Math.max(va, Math.abs(p[2] - py) / STEP); px = p[0]; pz = p[1]; py = p[2]; }
      const sl = vl > lim.lin ? lim.lin / vl : 1, sa = va > lim.ang ? lim.ang / va : 1;
      if (sl < 1 || sa < 1) this.limited = { sl, sa, pts: pts.map((p) => [this.curRoot[0] + (p[0] - this.curRoot[0]) * sl, this.curRoot[2] + (p[1] - this.curRoot[2]) * sl, p[2] * sa]) };
    }
    for (let i = 1; i <= 8; i++) {
      const s = i * r.mss;
      if (this.limited) {
        const p = this.limited.pts[i - 1], l = M.tr([p[0] - this.curRoot[0], 0, p[1] - this.curRoot[2]], ym);
        x[w++] = M.clamp(l[0] / s, -2, 2); x[w++] = M.clamp(l[2] / s, -2, 2); x[w++] = Math.cos(p[2]); x[w++] = Math.sin(p[2]);
        continue;
      }
      const f = fut[i - 1], l = M.tr(M.sub([f.x, this.curRoot[1], f.z], this.curRoot), ym);
      let dy = M.wrapAngle(f.yaw - this.curYaw), ex = 0, ez = 0;
      if (mg) { const e = M.tr(M.scale(mg.v, i * STEP), ym); ex = e[0] / s; ez = e[2] / s; dy += mg.yaw * i * STEP; }
      x[w++] = M.clamp(l[0] / s, -2, 2) + ex; x[w++] = M.clamp(l[2] / s, -2, 2) + ez; x[w++] = Math.cos(dy); x[w++] = Math.sin(dy);
    }
    // the root window this input saw (for drawing): previous, current and the 8 future roots, x y z yaw each
    // (the future ones at the current root's height: the mover is flat)
    const y = this.curRoot[1];
    this.win = [...this.prevRoot, this.prevYaw, ...this.curRoot, this.curYaw];
    fut.forEach((f, k) => { const h = (k + 1) * STEP, e = mg ? mg.v : [0, 0, 0]; this.win.push(f.x + e[0] * h, y, f.z + e[2] * h, f.yaw + (mg ? mg.yaw * h : 0)); });
  }
  correctPolicy(raw, out) {
    const r = this.rig, c = this.cur;
    for (let i = 0; i < SD; i++) out[i] = c[i] + raw[i];
    r.cleanState(out);
    if (this.lowerHook) this.lowerHook.pose(this.prevPub, out);  // lab/robotics: lower-body tempering (js/tempering.js)
    const pin = [1 / (1 + Math.exp(raw[41] * r.pinScale)), 1 / (1 + Math.exp(raw[42] * r.pinScale))];
    for (let li = 0; li < 2; li++) {
      const l = r.limbs[li], pred = M.readV3(out, POS[li]), predRot = M.matrixFromRot6(out, ROT[li]), predToe = out[TOE[li]];
      const cp = M.readV3(c, POS[li]);
      const roll = r.footRollDelta(l, M.matrixFromRot6(c, ROT[li]), c[TOE[li]], predRot, predToe);
      const pinned = [cp[0] + roll[0], cp[1] + roll[1], pred[2]];
      const o = M.lerp3(pred, pinned, pin[li]);
      o[2] += Math.max(0, r.ground - r.lowestFootZ(l, o, predRot, predToe));
      M.writeV3(out, POS[li], o);
    }
    r.cleanState(out);
    this.prevPin = this.pin; this.pin = pin;
  }
  // lab/robotics: physical feedback (ProphecyNNPhysicalFeedbackBatch CommitPhysicalSampleSerial, with the lower /
  // upper target alignment): before a step, the simulated body's deviation from the pose it was driven to (phys vs
  // tgt, world poses of the last physics step, both expressed about the current recurrent root) is added to the
  // current recurrent state; per bone, a deviation within its tolerance is dropped and a larger one is shortened by
  // the tolerance (tol(name) -> { lin m, ang rad }). A changed state replaces the history: previous = the last
  // physical sample (or this one), current = this sample, so the NN reads the body where it really is.
  physicalFeedback(phys, tgt, tol) {
    const r = this.rig, E = r.encode(phys, this.curRoot, this.curYaw), T = r.encode(tgt, this.curRoot, this.curYaw);
    const L = Float64Array.from(this.cur), U = Float64Array.from(this.uCur);
    const lin = (S, K, e, t, o, tl) => {
      const k = M.readV3(K, o), err = M.sub(M.readV3(e, o), M.readV3(t, o)), n = M.len(err);
      M.writeV3(S, o, n <= tl.lin || n <= 1e-12 ? k : M.add(k, M.scale(err, (n - tl.lin) / n)));
    };
    const rot = (S, K, e, t, o, tl) => {
      const k = M.matrixFromRot6(K, o), d = M.mul(M.matrixFromRot6(e, o), M.transpose(M.matrixFromRot6(t, o)));  // authored -> actual
      const q = M.matrixToQuat(d), ang = 2 * Math.acos(Math.min(1, Math.abs(q[3])));
      if (ang <= tl.ang || ang <= 1e-9) { M.writeRot6(k, S, o); return; }
      const f = (ang - tl.ang) / ang, part = M.quatToMatrix(M.quatSlerp([0, 0, 0, 1], q, f));
      M.writeRot6(M.mul(part, k), S, o);
    };
    const toe = (S, K, e, t, o, tl) => {
      const err = e[o] - t[o], deg = Math.abs(err) * r.toeAlpha;
      S[o] = deg <= tl.ang || deg <= 1e-12 ? K[o] : K[o] + err * ((deg - tl.ang) / deg);
    };
    const nm = (b) => r.names[b];
    lin(L, this.cur, E.lower, T.lower, 0, tol(nm(0))); rot(L, this.cur, E.lower, T.lower, 3, tol(nm(0)));
    r.limbs.forEach((l, li) => {
      rot(L, this.cur, E.lower, T.lower, THIGH[li], tol(nm(l.start)));
      lin(L, this.cur, E.lower, T.lower, POS[li], tol(nm(l.end))); rot(L, this.cur, E.lower, T.lower, ROT[li], tol(nm(l.end)));
      toe(L, this.cur, E.lower, T.lower, TOE[li], tol(nm(l.toe)));
    });
    r.coreIndex.forEach((b, slot) => rot(U, this.uCur, E.upper, T.upper, slot * 6, tol(nm(b))));
    r.arms.forEach((a, ai) => {
      const o = 60 + ai * 15;
      lin(U, this.uCur, E.upper, T.upper, o, tol(nm(a.end))); rot(U, this.uCur, E.upper, T.upper, o + 3, tol(nm(a.end))); rot(U, this.uCur, E.upper, T.upper, o + 9, tol(nm(a.start)));
    });
    const same = (a, b) => a.every((x, i) => x === b[i]);
    const lowerSame = same(L, this.cur), upperSame = same(U, this.uCur);
    if (!lowerSame) {
      r.cleanState(L);
      this.prev = this.physPrev ? Float64Array.from(this.physPrev) : Float64Array.from(L); this.cur = L; this.physPrev = Float64Array.from(L);
      r.upperBaseFromLower(this.cur, this.uBase);
      r.lowerToHeading(this.prev, 0, 3, this.headPrev); r.lowerToHeading(this.cur, 0, 3, this.headCur);
    } else this.physPrev = Float64Array.from(this.cur);
    if (!upperSame) {
      r.cleanUpper(U);
      this.uPrev = this.uPhysPrev ? Float64Array.from(this.uPhysPrev) : Float64Array.from(U); this.uCur = U; this.uPhysPrev = Float64Array.from(U);
    } else this.uPhysPrev = Float64Array.from(this.uCur);
    return { lower: !lowerSame, upper: !upperSame };
  }
  step(lowerNet, upperNet, dt = STEP) {
    const r = this.rig;
    this.shown = null;
    this.prepareBalance();
    this.buildInput();
    const raw = lowerNet.run(this.input);
    this.prevPub.set(this.pub);
    this.correctPolicy(raw, this.pub);
    if (this.lowerHook) { this.lowerHook.legs(this.pub, dt); r.cleanState(this.pub); }
    this.prevPubRoot = this.pubRoot; this.prevPubYaw = this.pubYaw;
    this.pubRoot = [...this.curRoot]; this.pubYaw = this.curYaw;
    this.prevPubWin = this.pubWin || this.win; this.pubWin = this.win;  // the window of the published pose
    // AdvanceAgentMover
    const next = Float64Array.from(this.pub), F = this.input;
    r.rebaseStateRoot(next, [F[120] * r.mss, 0, F[121] * r.mss], Math.atan2(F[123], F[122]));
    this.prevRoot = [...this.curRoot]; this.prevYaw = this.curYaw;
    const limited = this.limited;
    if (this.rootCtl && this.rootCtl.owns(this)) this.rootCtl.advance(this, dt);
    else if (limited) {  // velocity limits bound: the mover takes exactly the encoded (scaled, magic included) root1
      const m = this.mover, pred = cloneMover(m); stepLocomotion(pred, this.intent, dt, this.balance);
      const d = M.tr([F[120] * r.mss, 0, F[121] * r.mss], M.transpose(M.yawMatrix(this.curYaw))), yd = Math.atan2(F[123], F[122]);
      m.position.x += d[0]; m.position.z += d[2]; m.velocity = { x: d[0] / dt, z: d[2] / dt };
      m.previous_yaw = m.yaw; m.yaw += yd; m.distance += Math.hypot(d[0], d[2]); m.response = pred.response;
      if (this.magic) this.intent.orientation_yaw += this.magic.yaw * dt * limited.sa;
    } else if (this.balance) {  // the game with a balance spring: the mover goes to the encoded root1 the NN read (less the magic, added below)
      const m = this.mover, mg = this.magic, pred = cloneMover(m); stepLocomotion(pred, this.intent, dt, this.balance);
      const d = M.tr([F[120] * r.mss, 0, F[121] * r.mss], M.transpose(M.yawMatrix(this.curYaw)));
      const dx = d[0] - (mg ? mg.v[0] * dt : 0), dz = d[2] - (mg ? mg.v[2] * dt : 0);
      m.position.x += dx; m.position.z += dz; m.velocity = { x: dx / dt, z: dz / dt };
      m.previous_yaw = m.yaw; m.yaw += M.wrapAngle(Math.atan2(F[123], F[122]) - (mg ? mg.yaw * dt : 0));
      m.distance += Math.hypot(dx, dz); m.response = pred.response;
    } else stepLocomotion(this.mover, this.intent, dt);
    if (this.magic && !limited) {  // the mover keeps its own momentum; the magic displacement is added once (the game's AdvanceAgentMover)
      const mg = this.magic; this.mover.position.x += mg.v[0] * dt; this.mover.position.z += mg.v[2] * dt;
      const yd = mg.yaw * dt; this.mover.yaw += yd; this.mover.previous_yaw += yd; this.intent.orientation_yaw += yd;
    }
    this.curRoot = [this.mover.position.x, this.curRoot[1], this.mover.position.z];
    this.curYaw = this.mover.yaw;
    this.prev = this.cur; this.cur = next;
    // Upper
    const u = this.uinput, nextBase = new Float64Array(UD);
    r.upperBaseFromLower(this.cur, nextBase);
    u.set(this.uPrev, 0);
    for (let i = 0; i < UD; i++) u[UD + i] = nextBase[i] + this.uCur[i] - this.uBase[i];
    const hist = u.subarray(UD, 2 * UD); r.cleanUpper(hist);
    let w = 2 * UD;
    u.set(this.headPrev, w); w += 9; u.set(this.headCur, w); w += 9;
    r.lowerToHeading(this.cur, 0, 3, u, w); w += 9;
    for (let i = 0; i < 35; i++) u[w + i] = this.input[117 + i];
    resampleHorizon(u.subarray(w, w + 35), this.opts.horizon); w += 35;
    u[w++] = this.opts.sword ? 1 : -1;
    for (const s of [this.prev, this.cur]) for (let li = 0; li < 2; li++) { r.lowerToHeading(s, POS[li], ROT[li], u, w); w += 9; }
    u[w++] = 0; u[w++] = 0;  // gaze
    const delta = upperNet.run(u);
    this.uPrevPub.set(this.uPub); this.uPrev.set(this.uCur);
    for (let i = 0; i < UD; i++) this.uCur[i] = u[UD + i] + delta[i];
    r.cleanUpper(this.uCur);
    this.uPub.set(this.uCur);
    r.rebaseUpper(this.uPub, M.tr(M.sub(this.pubRoot, this.curRoot), M.yawMatrix(this.curYaw)), M.wrapAngle(this.pubYaw - this.curYaw));
    this.uBase.set(nextBase);
    this.headPrev.set(this.headCur); r.lowerToHeading(this.cur, 0, 3, this.headCur);
    this.steps++;
  }
  // The published pair in world space (previous, current).
  published() {
    const lw = this.opts.leftWrist, post = this.post || ((p) => p);  // post: the attacker's forearm stretch return (js/limbrange.js)
    const wrist = (p) => post(lw == null || globalThis.__noLeftWrist ? p : M.clampLeftWrist(p, this.rig.names, lw));
    if (this.shown) return this.shown.map(wrist);  // parry / dodge endpoints
    const r = this.rig, cl = { foot: this.opts.clampFoot, calf: this.opts.clampCalf, calfLeeway: this.opts.calfLeeway };
    return [wrist(r.toWorld(r.decode(this.prevPub, this.uPrevPub, cl), this.prevPubRoot, this.prevPubYaw)),
      wrist(r.toWorld(r.decode(this.pub, this.uPub, cl), this.pubRoot, this.pubYaw))];
  }
  snapshot() {
    return { prev: Float64Array.from(this.prev), cur: Float64Array.from(this.cur), pub: Float64Array.from(this.pub), prevPub: Float64Array.from(this.prevPub),
      uPrev: Float64Array.from(this.uPrev), uCur: Float64Array.from(this.uCur), uBase: Float64Array.from(this.uBase),
      uPub: Float64Array.from(this.uPub), uPrevPub: Float64Array.from(this.uPrevPub),
      headPrev: Float64Array.from(this.headPrev), headCur: Float64Array.from(this.headCur),
      curRoot: [...this.curRoot], prevRoot: [...this.prevRoot], pubRoot: [...this.pubRoot], prevPubRoot: [...this.prevPubRoot],
      curYaw: this.curYaw, prevYaw: this.prevYaw, pubYaw: this.pubYaw, prevPubYaw: this.prevPubYaw,
      mover: cloneMover(this.mover), intent: { ...this.intent }, pin: [...this.pin], prevPin: [...this.prevPin], steps: this.steps, vy: this.vy || 0,
      ctl: this.ctl ? JSON.parse(JSON.stringify(this.ctl)) : null, shown: this.shown ? this.shown.map((q) => ({ P: q.P.map((v) => [...v]), R: q.R.map((v) => [...v]) })) : null,
      pubWin: this.pubWin ? Float32Array.from(this.pubWin) : null, prevPubWin: this.prevPubWin ? Float32Array.from(this.prevPubWin) : null };
  }
  restore(s) {
    for (const k of ['prev', 'cur', 'pub', 'prevPub', 'uPrev', 'uCur', 'uBase', 'uPub', 'uPrevPub', 'headPrev', 'headCur']) this[k] = Float64Array.from(s[k]);
    for (const k of ['curRoot', 'prevRoot', 'pubRoot', 'prevPubRoot']) this[k] = [...s[k]];
    for (const k of ['curYaw', 'prevYaw', 'pubYaw', 'prevPubYaw', 'steps']) this[k] = s[k];
    this.vy = s.vy || 0; this.ctl = s.ctl ? JSON.parse(JSON.stringify(s.ctl)) : null; this.shown = s.shown || null;
    this.pubWin = s.pubWin ? Array.from(s.pubWin) : null; this.prevPubWin = s.prevPubWin ? Array.from(s.prevPubWin) : null; this.win = this.pubWin;
    this.mover = cloneMover(s.mover); this.intent = { ...s.intent }; this.pin = [...s.pin]; this.prevPin = [...(s.prevPin || s.pin)];
  }
}

// ProphecyUpperRootHorizon::Resample on the 35 copied root features.
export function resampleHorizon(f, h) {
  if (h === 1) return;
  if (h === 0) { for (let i = 0; i < 8; i++) { f[5 + 4 * i] = 1; f[6 + 4 * i] = 0; } return; }
  const ang = [0]; let prevRaw = 0;
  for (let i = 0; i < 8; i++) {
    const raw = Math.atan2(f[6 + 4 * i], f[5 + 4 * i]);
    let d = raw - prevRaw; d = d - 2 * Math.PI * Math.floor((d + Math.PI) / (2 * Math.PI));  // FindDeltaAngleRadians
    ang.push(ang[i] + d); prevRaw = raw;
  }
  for (let i = 0; i < 8; i++) {
    const s = (i + 1) * h, lo = Math.floor(s), yaw = ang[lo] + (ang[Math.min(lo + 1, 8)] - ang[lo]) * (s - lo);
    f[5 + 4 * i] = Math.cos(yaw); f[6 + 4 * i] = Math.sin(yaw);
  }
}
registerClasses(Agent);
