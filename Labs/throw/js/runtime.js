// The game's NN locomotion step for one agent, run policy only (Run181751 lower + Upper82500), as in
// AProphecyNNLocomotionManager: BuildInputBatch -> lower NN -> ApplyOutputBatch (residual, foot pins, foot roll,
// ground clamp) -> AdvanceAgentMover (rebase + mover) -> BuildUpperInputBatch -> upper NN -> ApplyUpperOutputBatch,
// then DecodeLocomotionPose for the published pair. No Blueprint add-ons (root magic, speed limits, window
// smoothing, walk checkpoint, tempering, pelvis inertia...).
import * as M from './math.js';
import { stepLocomotion, predictFutureRoots, newMoverState, cloneMover, signedAngleDelta, Mode } from './mover.js';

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
  }
  // World stick (x, z in the mover frame, length <= 1), facing yaw or null to keep, run flag.
  setInput(moveX, moveZ, run, facingYaw = null) {
    const amp = Math.min(Math.hypot(moveX, moveZ), 1);
    this.intent.mode = run ? Mode.Run : Mode.Walk;
    this.intent.speed_amplitude = amp;
    this.intent.speed_direction = amp < 1e-8 ? 0 : signedAngleDelta(this.mover.yaw, Math.atan2(moveX, moveZ));
    if (facingYaw !== null) this.intent.orientation_yaw = facingYaw;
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
    const fut = ctl ? this.rootCtl.future(this, STEP) : predictFutureRoots(this.mover, this.intent, STEP), ym = M.yawMatrix(this.curYaw);
    for (let i = 1; i <= 8; i++) {
      const f = fut[i - 1], l = M.tr(M.sub([f.x, this.curRoot[1], f.z], this.curRoot), ym), s = i * r.mss;
      const dy = M.wrapAngle(f.yaw - this.curYaw);
      x[w++] = M.clamp(l[0] / s, -2, 2); x[w++] = M.clamp(l[2] / s, -2, 2); x[w++] = Math.cos(dy); x[w++] = Math.sin(dy);
    }
    // the root window this input saw (for drawing): previous, current and the 8 future roots, x y z yaw each
    // (the future ones at the current root's height: the mover is flat)
    const y = this.curRoot[1];
    this.win = [...this.prevRoot, this.prevYaw, ...this.curRoot, this.curYaw];
    for (const f of fut) this.win.push(f.x, y, f.z, f.yaw);
  }
  correctPolicy(raw, out) {
    const r = this.rig, c = this.cur;
    for (let i = 0; i < SD; i++) out[i] = c[i] + raw[i];
    r.cleanState(out);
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
  step(lowerNet, upperNet, dt = STEP) {
    const r = this.rig;
    this.buildInput();
    const raw = lowerNet.run(this.input);
    this.prevPub.set(this.pub);
    this.correctPolicy(raw, this.pub);
    this.prevPubRoot = this.pubRoot; this.prevPubYaw = this.pubYaw;
    this.pubRoot = [...this.curRoot]; this.pubYaw = this.curYaw;
    this.prevPubWin = this.pubWin || this.win; this.pubWin = this.win;  // the window of the published pose
    // AdvanceAgentMover
    const next = Float64Array.from(this.pub), F = this.input;
    r.rebaseStateRoot(next, [F[120] * r.mss, 0, F[121] * r.mss], Math.atan2(F[123], F[122]));
    this.prevRoot = [...this.curRoot]; this.prevYaw = this.curYaw;
    if (this.rootCtl && this.rootCtl.owns(this)) this.rootCtl.advance(this, dt); else stepLocomotion(this.mover, this.intent, dt);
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
    const r = this.rig, cl = { foot: this.opts.clampFoot, calf: this.opts.clampCalf, calfLeeway: this.opts.calfLeeway };
    return [r.toWorld(r.decode(this.prevPub, this.uPrevPub, cl), this.prevPubRoot, this.prevPubYaw),
      r.toWorld(r.decode(this.pub, this.uPub, cl), this.pubRoot, this.pubYaw)];
  }
  snapshot() {
    return { prev: Float64Array.from(this.prev), cur: Float64Array.from(this.cur), pub: Float64Array.from(this.pub), prevPub: Float64Array.from(this.prevPub),
      uPrev: Float64Array.from(this.uPrev), uCur: Float64Array.from(this.uCur), uBase: Float64Array.from(this.uBase),
      uPub: Float64Array.from(this.uPub), uPrevPub: Float64Array.from(this.uPrevPub),
      headPrev: Float64Array.from(this.headPrev), headCur: Float64Array.from(this.headCur),
      curRoot: [...this.curRoot], prevRoot: [...this.prevRoot], pubRoot: [...this.pubRoot], prevPubRoot: [...this.prevPubRoot],
      curYaw: this.curYaw, prevYaw: this.prevYaw, pubYaw: this.pubYaw, prevPubYaw: this.prevPubYaw,
      mover: cloneMover(this.mover), intent: { ...this.intent }, pin: [...this.pin], prevPin: [...this.prevPin], steps: this.steps, vy: this.vy || 0,
      ctl: this.ctl ? JSON.parse(JSON.stringify(this.ctl)) : null,
      pubWin: this.pubWin ? Float32Array.from(this.pubWin) : null, prevPubWin: this.prevPubWin ? Float32Array.from(this.prevPubWin) : null };
  }
  restore(s) {
    for (const k of ['prev', 'cur', 'pub', 'prevPub', 'uPrev', 'uCur', 'uBase', 'uPub', 'uPrevPub', 'headPrev', 'headCur']) this[k] = Float64Array.from(s[k]);
    for (const k of ['curRoot', 'prevRoot', 'pubRoot', 'prevPubRoot']) this[k] = [...s[k]];
    for (const k of ['curYaw', 'prevYaw', 'pubYaw', 'prevPubYaw', 'steps']) this[k] = s[k];
    this.vy = s.vy || 0; this.ctl = s.ctl ? JSON.parse(JSON.stringify(s.ctl)) : null;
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
