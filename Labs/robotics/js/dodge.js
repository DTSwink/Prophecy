// lab/robotics Attack tab: the game's NN dodge (full-body defense, upper checkpoint Dodge151341 = the Blueprint's
// SetDodgeCheckpoint(Inertia151341); its frozen walk / run lower networks are the locomotion lower the lab already
// runs, bit for bit). A port of ProphecyDodgeRuntime.cpp (Initialize / PrepareDodge / CompleteDodge), ProphecyDodge
// Banks.cpp (the six movement budgets), ProphecyDodgeLower.cpp (the lower input and its pin / floor cleanup),
// FGeometry::SolveDodgeLower and the live boundary of ProphecyNNDodgeRuntime.inl (episode origin, the planned root
// plus the learned root correction, the locomotion buffers handed the dodge's states).
import * as M from './math.js';
import { MLP } from './mlp.js';
import {
  rd, wr, dot, cross, add, sub, scl, len, clamp, normalize, rot6, write6, clean6, cleanLower, tf, inT, mul, tp, I3, plane, axisAngle,
  wrapA, yawOf, cleanUpper, carryUpper, rebaseLower, rebaseUpper, conditioning, upperInput, initialRootCommand, readRoot12, root12,
  Geometry, newPose, newContext, removeAttackerRootHorizontalVelocity, rowsOf, flat,
} from './parry.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

// ---- the six movement budgets (pelvis XY, left foot XYZ, right foot XYZ, pelvis rotation, root XY, root yaw;
// metres / radians of path, never refunded)
export function dodgeControls(raw, o, remaining, height) {
  const starts = [0, 3, 7, 11, 15, 20], widths = [2, 3, 3, 3, 2, 1], gates = [2, 6, 10, 14, 17, 21];
  const out = { remaining: new Array(6), requested: new Array(6), enabled: false }, moves = [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]];
  for (let i = 0; i < 6; i++) {
    const gate = clamp(raw[o + gates[i]], 0, 1), cap = Math.max(0, remaining[i]); let d2 = 0;
    for (let j = 0; j < widths[i]; j++) { moves[i][j] = raw[o + starts[i] + j] * gate; d2 += moves[i][j] ** 2; }
    const d = Math.sqrt(d2), sc = Math.min(1, cap / Math.max(d, 1e-8));
    for (let j = 0; j < widths[i]; j++) moves[i][j] *= sc;
    out.requested[i] = d; out.remaining[i] = Math.max(0, remaining[i] - Math.min(d, cap));
    if (i < 4 && raw[o + gates[i]] > 0 && remaining[i] > 0) out.enabled = true;
  }
  out.pelvisH = [moves[0][0], moves[0][1]]; out.foot = [moves[1], moves[2]]; out.pelvisRot = moves[3];
  out.rootH = [moves[4][0], moves[4][1]]; out.rootYaw = moves[5][0];
  const avail = Math.max(0, height - 0.3);
  out.dropRequested = Math.max(0, raw[o + 18]) * clamp(raw[o + 19], 0, 1); out.drop = Math.min(out.dropRequested, avail);
  out.enabled = out.enabled || (raw[o + 19] > 0 && avail > 0);
  return out;
}
export const dodgeHorizontal = (h, R) => tf([h[0], h[1], 0], R);
export function dodgeYaw(a) { const c = Math.cos(a), s = Math.sin(a); return [[c, 0, -s], [0, 1, 0], [s, 0, c]]; }
export const dodgeCommand = (delta, yawOffset) => tf(delta, dodgeYaw(yawOffset));
export function dodgeNextRoot(cur, delta, yaw0, h, yawShift, yawOffset) {
  const rot = dodgeYaw(yaw0 + yawShift);
  return { P: add(add(cur.P, dodgeCommand(delta, yawOffset + yawShift)), dodgeHorizontal(h, cur.R)), R: cur.R.map((r) => tf(r, rot)) };
}

// ---- FGeometry::SolveDodgeLower: the learned pelvis / foot changes on the frozen lower, legs re-solved (transported
// hinge, lengths kept, the feet kept above the floor)
export function solveDodgeLower(G, baseline, C, RP, RR, footFloor = true, reconstruct = true) {
  if (!C.enabled && !footFloor) return { lower: Float64Array.from(baseline), applied: false };
  const pose = G.lowerPose(baseline, RP, RR);
  const pelvis = sub(add(pose.P[0], dodgeHorizontal(C.pelvisH, RR)), [0, C.drop, 0]);
  const V = C.pelvisRot, ang = len(V), A = ang > 1e-8 ? Math.sin(ang) / ang : 1, hs = ang > 1e-8 ? Math.sin(ang * 0.5) / (ang * 0.5) : 1, B = 0.5 * hs * hs;
  const K = [[0, V[2], -V[1]], [-V[2], 0, V[0]], [V[1], -V[0], 0]], K2 = mul(K, K);
  const rot = I3().map((row, i) => add(add(row, scl(K[i], A)), scl(K2[i], B)));
  const pelvisR = mul(mul(rot6(baseline, 3), rot), RR), inv = tp(RR);
  const res = Float64Array.from(baseline);
  wr(res, 0, tf(sub(pelvis, RP), inv)); write6(res, 3, mul(pelvisR, inv));
  if (!reconstruct) {
    for (let leg = 0; leg < 2; leg++) wr(res, 9 + 16 * leg, add(rd(baseline, 9 + 16 * leg), C.foot[leg]));
    return { lower: C.enabled ? res : Float64Array.from(baseline), applied: C.enabled };
  }
  let floorApplied = false;
  for (let leg = 0; leg < 2; leg++) {
    const hip = 17 + leg * 4, knee = hip + 1, foot = hip + 2, o = 9 + 16 * leg;
    const newHip = add(pelvis, tf(G.lowerOff[hip], pelvisR));
    const oldAxis = normalize(sub(pose.P[foot], pose.P[hip]));
    let oldBend = sub(pose.P[knee], pose.P[hip]); oldBend = sub(oldBend, scl(oldAxis, dot(oldBend, oldAxis)));
    const oldPole = dot(oldBend, oldBend) > 1e-10 ? normalize(oldBend) : plane(tf(G.lowerLegs[leg].pole[0], pose.R[hip]), oldAxis);
    const L1 = len(G.lowerOff[knee]), L2 = G.lowerLegs[leg].length[1];
    let ankle = add(pose.P[foot], tf(C.foot[leg], RR)); const delta = sub(ankle, newHip), radius = len(delta);
    ankle = add(newHip, scl(radius > 1e-8 ? scl(delta, 1 / Math.max(radius, 1e-8)) : oldAxis, clamp(radius, Math.abs(L1 - L2) + 2e-5, L1 + L2 - 2e-5)));
    if (footFloor) {
      const FR = pose.R[foot], toeD = tf(G.projToeOff[leg], FR), toeP = add(pose.P[foot], toeD);
      let FU = FR[0], FF = FR[1]; const FS = FR[2];
      if (dot(FF, toeD) < 0) FF = scl(FF, -1); if (FU[1] < 0) FU = scl(FU, -1);
      const FC = sub(sub(toeP, scl(FF, 0.0875)), scl(FU, 0.006));
      const TR = mul(axisAngle(G.projToeAxis[leg], clamp(baseline[o + 15], -1, 1) * (Math.PI / 2)), FR);
      let TF = TR[0], TU = TR[1]; const TS = TR[2];
      if (dot(TF, toeD) < 0) TF = scl(TF, -1); if (TU[1] < 0) TU = scl(TU, -1);
      const TC = sub(add(toeP, scl(TF, 0.024)), scl(TU, 0.006));
      const lowest = Math.min(FC[1] - (Math.abs(FF[1]) * 0.0875 + Math.abs(FS[1]) * 0.06 + Math.abs(FU[1]) * 0.0255),
        TC[1] - (Math.abs(TF[1]) * 0.024 + Math.abs(TS[1]) * 0.06 + Math.abs(TU[1]) * 0.0245));
      const minimum = pose.P[foot][1] - lowest + 1e-5;
      if (ankle[1] < minimum) {
        const dy = minimum - newHip[1];
        let hz = [ankle[0] - newHip[0], ankle[2] - newHip[2]], bk = [oldAxis[0], oldAxis[2]];
        const hr = Math.hypot(hz[0], hz[1]), bl = Math.hypot(bk[0], bk[1]);
        bk = bl > 1e-8 ? [bk[0] / Math.max(bl, 1e-8), bk[1] / Math.max(bl, 1e-8)] : [1, 0];
        const dir = hr > 1e-8 ? [hz[0] / Math.max(hr, 1e-8), hz[1] / Math.max(hr, 1e-8)] : bk;
        const lo2 = (Math.abs(L1 - L2) + 2e-5) ** 2 - dy * dy, hi2 = (L1 + L2 - 2e-5) ** 2 - dy * dy;
        const lo = lo2 > 0 ? Math.sqrt(Math.max(lo2, 1e-12)) : 0, hi = Math.sqrt(Math.max(hi2, 1e-12)), r = Math.max(Math.min(hr, hi), lo);
        hz = [newHip[0] + dir[0] * r, newHip[2] + dir[1] * r];
        ankle = [hz[0], minimum, hz[1]]; floorApplied = true;
      }
    }
    const change = mul(tp(pose.R[foot]), pose.R[foot]);  // the oracle's R^T R (not exactly identity in float32)
    const source = normalize(tf(oldAxis, change)), target = normalize(sub(ankle, newHip));
    const P = plane(tf(oldPole, change), source), cosine = clamp(dot(source, target), -1, 1);
    const transported = cosine < -1 + 1e-6 ? scl(P, -1) : sub(P, scl(add(source, target), dot(P, target) / Math.max(1 + cosine, 1e-6)));
    const pole = plane(transported, target);
    const dist = clamp(Math.max(len(sub(ankle, newHip)), 1e-8), Math.abs(L1 - L2) + 1e-5, L1 + L2 - 1e-5);
    const along = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist), height = Math.sqrt(Math.max(0, L1 * L1 - along * along));
    const solved = add(add(newHip, scl(target, along)), scl(plane(pole, target), height));
    const oldUpper = normalize(sub(pose.P[knee], pose.P[hip])), newUpper = normalize(sub(solved, newHip));
    const oldN = normalize(cross(oldAxis, oldPole)), newN = normalize(cross(target, pole));
    const oldBasis = [oldUpper, normalize(cross(oldN, oldUpper)), oldN], newBasis = [newUpper, normalize(cross(newN, newUpper)), newN];
    const thigh = mul(mul(pose.R[hip], tp(oldBasis)), newBasis);
    wr(res, o, tf(sub(ankle, RP), inv)); write6(res, o + 9, mul(thigh, inv));
  }
  const applied = C.enabled || floorApplied;
  return { lower: applied ? res : Float64Array.from(baseline), applied };
}

// ---- the lower: input (152) from the dodge's own recurrence, and the cleanup (pins, floor) of its 43 outputs
export const LOWER_SETTINGS = { poseDelta: 2 / 30, speed: 5 / 30, turn: (4 * Math.PI) / 30, ground: 0, sideBlend: (8 * Math.PI) / 180,
  fullHeight: 0.015, fadeHeight: 0.02, minimumPin: 0, steps: 60, legacyPin: false, heightGate: false };
export function dodgeLowerInput(S, C, out) {
  for (let i = 0; i < 41; i++) { out[i] = S.curLower[i]; out[41 + i] = S.prevLower[i]; }
  for (let i = 0; i < 3; i++) out[82 + i] = (S.curLower[i] - S.prevLower[i]) / C.poseDelta;
  for (let i = 0; i < 32; i++) out[85 + i] = (S.curLower[9 + i] - S.prevLower[9 + i]) / C.poseDelta;
  const pYaw = yawOf(S.prevRoot.R), cYaw = yawOf(S.curRoot.R);
  const hist = tf(sub(S.curRoot.P, S.prevRoot.P), dodgeYaw(-pYaw));
  out[117] = hist[0] / C.speed; out[118] = hist[2] / C.speed; out[119] = wrapA(cYaw - pYaw) / C.turn;
  const cmd = dodgeCommand(S.initialWorldDelta, S.yawOffset), heading = dodgeYaw(-cYaw);
  for (let i = 1; i <= 8; i++) {
    const fut = add(S.curRoot.P, scl(cmd, i)), loc = tf(sub(fut, S.curRoot.P), heading), sc = i * C.speed;
    out[120 + (i - 1) * 4] = clamp(loc[0] / sc, -2, 2); out[121 + (i - 1) * 4] = clamp(loc[2] / sc, -2, 2);
    out[122 + (i - 1) * 4] = Math.cos(i * S.initialYawDelta); out[123 + (i - 1) * 4] = Math.sin(i * S.initialYawDelta);
  }
}
function footBoxes(leg, R, toe, G) {
  const T = tf(G.projToeOff[leg], R), F = { U: R[0], F: R[1], S: R[2] };
  if (dot(F.F, T) < 0) F.F = scl(F.F, -1); if (F.U[2] < 0) F.U = scl(F.U, -1);
  F.C = sub(sub(T, scl(F.F, 0.0875)), scl(F.U, 0.006));
  const TR = mul(axisAngle(normalize(G.projToeAxis[leg]), clamp(toe, -1, 1) * Math.PI / 2), R), B = { F: TR[0], U: TR[1], S: TR[2] };
  if (dot(B.F, T) < 0) B.F = scl(B.F, -1); if (B.U[2] < 0) B.U = scl(B.U, -1);
  B.C = sub(add(T, scl(B.F, 0.024)), scl(B.U, 0.006));
  return { foot: F, toe: B };
}
function contact(B, half, blend) {
  const sign = (v) => (v > 1e-5 ? -1 : v < -1e-5 ? 1 : 0), mag = clamp(Math.abs(B.S[2]), 0, 1);
  const side = mag >= Math.sin(blend) ? 1 : Math.asin(mag) / blend;
  const sup = [sign(B.F[2]) * half[0], sign(B.S[2]) * half[1] * side, -half[2]];
  return { p: add(add(add(B.C, scl(B.F, sup[0])), scl(B.S, sup[1])), scl(B.U, sup[2])), sup };
}
const fromSupport = (B, s) => add(add(add(B.C, scl(B.F, s[0])), scl(B.S, s[1])), scl(B.U, s[2]));
const FOOT_HALF = [0.0875, 0.06, 0.0255], TOE_HALF = [0.024, 0.06, 0.0245];
function rotationVector(v) {
  const a = len(v), c = Math.cos(a), s = Math.sin(a), n = normalize(v);
  return I3().map((row) => add(add(scl(row, c), scl(cross(n, row), s)), scl(n, dot(n, row) * (1 - c))));
}
export function cleanDodgeLower(raw, cur0, G, C) {
  const out = new Float64Array(41), pins = [0, 0];
  for (let i = 0; i < 41; i++) out[i] = cur0[i] + raw[i];
  cleanLower(out);
  const rots = [], heights = [], lowest = [];
  for (let leg = 0; leg < 2; leg++) {
    const o = 9 + 16 * leg; rots[leg] = rot6(out, o + 3); const b = footBoxes(leg, rots[leg], out[o + 15], G);
    lowest[leg] = Math.min(contact(b.foot, FOOT_HALF, C.sideBlend).p[2], contact(b.toe, TOE_HALF, C.sideBlend).p[2]) + out[o + 2];
    heights[leg] = Math.max(0, lowest[leg] - C.ground); pins[leg] = 1 / (1 + Math.exp(raw[41 + leg] * 8));
  }
  if (C.legacyPin) { const both = raw[41] < 0 && raw[42] < 0; pins[0] = both || raw[41] <= raw[42] ? 1 : 0; pins[1] = both || raw[42] < raw[41] ? 1 : 0; }
  else {
    const both = heights[0] < C.fadeHeight && heights[1] < C.fadeHeight;
    const sel = both ? (raw[41] <= raw[42] ? 0 : 1) : (heights[0] <= heights[1] ? 0 : 1);
    const alpha = clamp((C.fadeHeight - heights[sel]) / Math.max(1e-6, C.fadeHeight - C.fullHeight), 0, 1);
    pins[sel] = Math.max(pins[sel], C.minimumPin * alpha);
  }
  const cur = Float64Array.from(cur0); cleanLower(cur);
  for (let leg = 0; leg < 2; leg++) {
    const o = 9 + 16 * leg; let w = pins[leg];
    if (C.heightGate) w *= clamp((0.01 - heights[leg]) / 0.005, 0, 1);
    if (w > 0) {
      const CR = rot6(cur, o + 3), rel = mul(rots[leg], tp(CR));
      const vee = [rel[1][2] - rel[2][1], rel[2][0] - rel[0][2], rel[0][1] - rel[1][0]], n = len(vee);
      const cosine = clamp((rel[0][0] + rel[1][1] + rel[2][2] - 1) * 0.5, -1, 1);
      const RV = scl(vee, n > 1e-7 ? Math.atan2(n * 0.5, cosine) / Math.max(n, 1e-7) : 0.5);
      let prev = footBoxes(leg, CR, cur[o + 15], G), d = [0, 0, 0];
      for (let st = 1; st <= C.steps; st++) {
        const t = st / C.steps, SR = mul(rotationVector(scl(RV, t)), CR), next = footBoxes(leg, SR, cur[o + 15] + (out[o + 15] - cur[o + 15]) * t, G);
        const FP = contact(next.foot, FOOT_HALF, C.sideBlend), TP = contact(next.toe, TOE_HALF, C.sideBlend);
        d = add(d, TP.p[2] < FP.p[2] ? sub(fromSupport(prev.toe, TP.sup), TP.p) : sub(fromSupport(prev.foot, FP.sup), FP.p)); prev = next;
      }
      out[o] += w * (cur[o] + d[0] - out[o]); out[o + 1] += w * (cur[o + 1] + d[1] - out[o + 1]);
    }
    out[o + 2] += Math.max(0, C.ground - lowest[leg]);  // the horizontal projection cannot change the support height
  }
  return { lower: out, pins };
}

// ---- the recurrent dodge state (FDodgeState, PrepareDodge, CompleteDodge)
export class DodgeState {
  initialize(lower0, upper0, root0, lower1, upper1, root1, limits) {
    this.prevLower = Float64Array.from(lower0); this.prevUpper = Float64Array.from(upper0);
    this.curLower = Float64Array.from(lower1); this.curUpper = Float64Array.from(upper1);
    this.remaining = [...limits]; this.prevRoot = readRoot12(root0); this.curRoot = readRoot12(root1);
    const c = initialRootCommand(root0, root1); this.initialWorldDelta = c.delta; this.initialYawDelta = c.yaw;
    this.rootShift = [0, 0, 0]; this.yawOffset = 0; this.steps = 0; this.ready = true; this.workStep = -1;
  }
  prepare(frozen, ctx, input, planned = null) {
    this.workStep = -1;
    if (!this.ready) return false;
    ctx.rootP = this.curRoot.P; ctx.rootR = this.curRoot.R;
    ctx.initialWorldDelta = dodgeCommand(this.initialWorldDelta, this.yawOffset); ctx.initialYawDelta = this.initialYawDelta;
    if (planned) {
      ctx.initialWorldDelta = sub(planned.P, this.curRoot.P);
      ctx.initialYawDelta = wrapA(yawOf(planned.R) - yawOf(this.curRoot.R));
    }
    const feat = new Float64Array(50);
    if (!conditioning(ctx, feat)) return false;
    const pl = new Float64Array(41), pu = new Float64Array(90), A = this.prevRoot, B = this.curRoot;
    rebaseLower(this.prevLower, pl, A.P, A.R, B.P, B.R); rebaseUpper(this.prevUpper, pu, A.P, A.R, B.P, B.R);
    upperInput(pu, this.curUpper, pl, this.curLower, frozen, feat, input);
    for (let i = 0; i < 32; i++) { input[257 + i] = pl[9 + i]; input[289 + i] = this.curLower[9 + i]; input[321 + i] = frozen[9 + i]; }
    for (let i = 0; i < 6; i++) input[353 + i] = this.remaining[i];
    wr(input, 359, inT(this.rootShift, this.curRoot.R));
    this.workStep = this.steps;
    return true;
  }
  // -> { pose (world, training skeleton), modified lower (in the pose's root), upper (unrebased), controls }
  complete(frozen, out, G, planned = null, reconstruct = true, exactForearms = false) {
    if (!this.ready || this.workStep !== this.steps) return null;
    const R0 = this.curRoot, height = add(tf(rd(frozen, 0), R0.R), R0.P)[1];
    const C = dodgeControls(out, 90, this.remaining, height);
    const modified = solveDodgeLower(G, frozen, C, R0.P, R0.R, true, reconstruct).lower;
    const Z = [0, 0, 0], I = I3();
    const curBase = Geometry.encodeUpper(G.lowerPose(this.curLower, Z, I, newPose(), false), Z, I);
    const nextPose = G.lowerPose(modified, Z, I), nextBase = Geometry.encodeUpper(nextPose, Z, I);
    const upper = new Float64Array(90); carryUpper(this.curUpper, curBase, nextBase, upper);
    for (let i = 0; i < 90; i++) upper[i] += out[i];
    cleanUpper(upper);
    if (exactForearms) G.clampExactForearms(modified, upper);
    for (let i = 0; i < 25; i++) { nextPose.P[i] = add(tf(nextPose.P[i], R0.R), R0.P); nextPose.R[i] = nextPose.R[i].map((r) => tf(r, R0.R)); }
    const worldBase = Geometry.encodeUpper(nextPose, R0.P, R0.R);
    const pose = G.finish(modified, upper, R0.P, R0.R, nextPose, worldBase);
    let next = dodgeNextRoot(R0, this.initialWorldDelta, this.initialYawDelta, C.rootH, C.rootYaw, this.yawOffset);
    if (planned) {  // the mover's motion is already resolved in world space: the learned correction is added once
      const yaw = dodgeYaw(C.rootYaw);
      next = { P: add(planned.P, dodgeHorizontal(C.rootH, R0.R)), R: planned.R.map((r) => tf(r, yaw)) };
    }
    this.prevLower.set(this.curLower); this.prevUpper.set(this.curUpper);
    rebaseLower(modified, this.curLower, R0.P, R0.R, next.P, next.R);
    rebaseUpper(upper, this.curUpper, R0.P, R0.R, next.P, next.R);
    this.rootShift = add(this.rootShift, dodgeHorizontal(C.rootH, R0.R)); this.yawOffset += C.rootYaw;
    this.remaining = [...C.remaining]; this.prevRoot = R0; this.curRoot = next; this.steps++;
    return { pose, modified, upper, controls: C, poseRoot: R0 };
  }
}

export class DodgeModel {
  constructor(c, buf) {
    this.c = c; this.net = new MLP(buf, c.model); this.geom = new Geometry(c.geometry, true);
    this.exactForearms = !!c.source.exact_forearms; this.limits = c.limits;
    const L = c.lower_settings;  // dodge_lower_settings.json (walk = run)
    this.settings = { poseDelta: L.pose_delta_scale, speed: L.speed_scale, turn: L.turn_scale, ground: L.ground, sideBlend: L.side_blend,
      fullHeight: L.full_height, fadeHeight: L.fade_height, minimumPin: L.minimum_pin, steps: L.steps, legacyPin: L.legacy_pin, heightGate: L.height_gate };
  }
}
export { rowsOf, flat, root12, newContext, removeAttackerRootHorizontalVelocity, M };

// ---- the live dodge on the lab's player (StartAgentNNDodge / AdvanceNNDodges / StopAgentNNDefense). Same request
// lifecycle as the parry (js/parry.js LiveParry), with the Blueprint's dodge start delays (game ticks after Armed:
// slashL 6, the other slashes 4, the rest 0) and 2 frames after Hit. The dodge owns the whole pose and adds its
// learned root correction to the mover's; it hands its states back to the locomotion buffers every step. On the
// return: the dodge upper-body inertia (js/upperinertia.js) and the Blueprint's dodge lower tempering (feet free,
// pelvis .1 back to 1 over .5 s).
export const BP_DODGE_DELAYS = { slashl: 6, slashld: 4, slashlu: 4, slashr: 4, slashrd: 4, slashru: 4 };
export const DODGE_TEMPERING = { feet: [{ xy: 1, z: 1, rot: 1 }, { xy: 1, z: 1, rot: 1 }], pelvis: { xy: 0.1, z: 0.1, rot: 0.1 }, feetTime: 0, pelvisTime: 0.5 };
export class LiveDodge {
  constructor(model, boxes, rig, lowerNet, ret, temper) {
    this.model = model; this.boxes = boxes; this.rig = rig; this.lowerNet = lowerNet; this.ret = ret; this.temper = temper;
    this.map = model.c.joint_names.map((n) => rig.names.indexOf(n));
    if (this.map.some((i) => i < 0)) throw new Error('dodge skeleton: a bone is missing from the lab rig');
    this.seedT = M.transpose(rig.seedRot);
    this.reset();
  }
  reset() { this.p = null; this.want = null; this.events = []; this.last = null; this.ret.cancel(); this.retShown = null; }
  get active() { return !!this.p; }
  carrier(yaw) { return M.mul(this.rig.seedRot, M.transpose(M.yawMatrix(yaw))); }
  frame(root, yaw, origin = [0, 0, 0]) { return { P: sub(root, origin), R: rowsOf(this.carrier(yaw)) }; }
  encode(pose, root, yaw) {
    const e = this.rig.encode(pose, root, yaw);
    for (const o of [60, 75]) {
      M.writeV3(e.upper, o, M.tr(M.readV3(e.upper, o), this.seedT));
      M.writeRot6(M.mul(M.matrixFromRot6(e.upper, o + 3), this.seedT), e.upper, o + 3);
      M.writeRot6(M.mul(M.matrixFromRot6(e.upper, o + 9), this.seedT), e.upper, o + 9);
    }
    return e;
  }
  toLoco(upper) {
    const out = Float64Array.from(upper), S = this.rig.seedRot;
    for (const o of [60, 75]) {
      M.writeV3(out, o, M.tr(M.readV3(upper, o), S));
      for (const k of [3, 9]) M.writeRot6(M.mul(M.matrixFromRot6(upper, o + k), S), out, o + k);
    }
    return out;
  }
  request(s) { if (!this.p && (!this.want || this.want.s !== s) && !(this.last && this.last.s === s)) this.want = { s }; }
  managedPos(R) { return sub(add(R.P, this.p.origin), tf(this.p.carrierOffset, R.R)); }
  managedYaw(R) { return this.p.yaw0Managed + wrapA(yawOf(R.R) - this.p.yaw0Native); }
  start(agent, s, hist) {
    const labels = Array.from(s.state.slice(265, 270)), collider = this.boxes.attackCollider(s.family, labels);
    if (collider < 0) return false;
    const origin = [...hist.roots[1][0]], L = [], U = [], roots = [];
    let carrierOffset = [0, 0, 0], yaw0Native = 0;
    for (let i = 0; i < 2; i++) {
      const [root, yaw] = hist.roots[i], e = this.encode(hist.pair[i], root, yaw), f = this.frame(root, yaw, origin);
      L.push(e.lower); U.push(e.upper); roots.push(root12(f.P, f.R));
      if (i) { carrierOffset = inT(f.P, f.R); yaw0Native = yawOf(f.R); }
    }
    const state = new DodgeState(); state.initialize(L[0], U[0], roots[0], L[1], U[1], roots[1], this.model.limits);
    const ctx = newContext(); ctx.target = sub(s.target, origin); for (let i = 0; i < 5; i++) ctx.controls[i] = labels[i];
    this.p = { s, state, ctx, collider, origin, carrierOffset, yaw0Native, yaw0Managed: hist.roots[1][1], attackerFrame: s.frame - 1, steps: 0, maxSteps: 90,
      shown: [hist.pair[0], hist.pair[1]], roots: [hist.roots[0], hist.roots[1]] };
    this.want = null; this.ret.cancel(); this.retShown = null; if (this.temper) this.temper.cancel();
    this.events.push({ t: 'start', family: s.family, frame: s.frame, box: this.boxes.attackBoxes[collider].name });
    return true;
  }
  stop(agent, reason, returnOn = true) {
    const p = this.p; if (!p) return;
    this.p = null; agent.shown = null;
    this.last = { s: p.s, steps: p.steps, reason };
    this.events.push({ t: 'end', family: p.s.family, reason, steps: p.steps });
    if (returnOn) {
      const fr = (r) => ({ q: M.matrixToQuat(this.carrier(r[1])), p: [...r[0]] });
      this.ret.begin(p.shown[0], p.shown[1], fr(p.roots[0]), fr(p.roots[1]));
      this.retShown = p.shown[1];
      if (this.temper) this.temper.start(DODGE_TEMPERING);
    }
  }
  // one 30 Hz step, after the attacker's and the victim's locomotion steps (as LiveParry.step)
  step(agent, atk, pair, hist, opt = {}) {
    this.events = [];
    const s = atk.slash, afterHit = opt.dodgeAfterHit ?? 2;
    if (!this.p && this.want) {
      const delay = (opt.dodgeDelays || BP_DODGE_DELAYS)[s ? s.family.toLowerCase() : ''] || 0;
      if (!s || s !== this.want.s || (s.hitFrame >= 0 && s.frame - s.hitFrame >= afterHit)) this.want = null;
      else if (s.armedFrame >= 0 && 2 * (s.frame - s.armedFrame) >= delay) this.start(agent, s, hist);
    }
    const end = (why) => { this.stop(agent, why, opt.dodgeReturn !== false); this.returnStep(agent); return false; };
    if (!this.p) { this.returnStep(agent); return false; }
    const p = this.p;
    if (!s || s !== p.s) return end('attack ended');
    if (s.hitFrame >= 0 && s.frame - s.hitFrame >= afterHit) return end('hit');
    if (p.steps >= p.maxSteps) return end('max duration');
    if (s.frame === p.attackerFrame) return true;
    const G = this.model.geom, C = this.model.settings, S = p.state, ctx = p.ctx, O = p.origin, r = this.rig;
    // the attacker's pelvis and one training box, previous and current, about the episode origin
    const pb = r.names.indexOf('pelvis'), cb = r.names.indexOf(this.boxes.c.joint_names[this.boxes.attackBoxes[p.collider].bone]);
    for (let f = 0; f < 2; f++) {
      const ap = pair[f], PR = rowsOf(ap.R[pb]), box = this.boxes.attachedBox(ap.P[cb], rowsOf(ap.R[cb]), p.collider);
      ctx.pelvis[f].set([...sub(ap.P[pb], O), ...PR[0], ...PR[1]]);
      ctx.collider[f].set([...sub(box.center, O), ...box.axes[0], ...box.axes[1]]);
    }
    ctx.event = s.hitFrame >= 0 ? 1 : 0;
    if (s.half && opt.halfVelocity !== false) removeAttackerRootHorizontalVelocity(ctx, sub(atk.agent.pubRoot, atk.agent.prevPubRoot));
    ctx.target = sub(s.target, O);
    // the lower: the dodge's own recurrence, with the live mover's eight future roots (this step's locomotion input)
    const inp = new Float64Array(152); dodgeLowerInput(S, C, inp);
    const F = agent.input, fedYawT = M.transpose(M.yawMatrix(agent.prevYaw)), heading = dodgeYaw(-yawOf(S.curRoot.R));
    for (let i = 0; i < 8; i++) {
      const sc = (i + 1) * r.mss, yaw = Math.atan2(F[123 + 4 * i], F[122 + 4 * i]), rot = dodgeYaw(yaw), axes = S.curRoot.R.map((row) => tf(row, rot));
      const wd = add(sub(M.tr([F[120 + 4 * i] * sc, 0, F[121 + 4 * i] * sc], fedYawT), tf(p.carrierOffset, S.curRoot.R)), tf(p.carrierOffset, axes));
      const loc = tf(wd, heading), ns = (i + 1) * C.speed;
      inp[120 + 4 * i] = clamp(loc[0] / ns, -2, 2); inp[121 + 4 * i] = clamp(loc[2] / ns, -2, 2); inp[122 + 4 * i] = F[122 + 4 * i]; inp[123 + 4 * i] = F[123 + 4 * i];
    }
    const cl = cleanDodgeLower(this.lowerNet.run(inp), S.curLower, G, C);
    const planned = this.frame(agent.curRoot, agent.curYaw, O), input = new Float64Array(362);
    if (!S.prepare(cl.lower, ctx, input, planned)) { this.stop(agent, 'failed', false); return false; }
    p.attackerFrame = s.frame;
    const res = S.complete(cl.lower, this.model.net.run(input), G, planned, true, this.model.exactForearms);
    if (!res) { this.stop(agent, 'failed', false); return false; }
    // published: the dodge pose about the world
    const cur = { P: new Array(25), R: new Array(25) };
    for (let j = 0; j < 25; j++) { cur.P[this.map[j]] = add(res.pose.P[j], O); cur.R[this.map[j]] = flat(res.pose.R[j]); }
    this.rig.defenseForearms(cur);  // the forearm roll convention, the hands on their fixed attachment (DefenseForearmRoll)
    p.shown = [p.shown[1], cur]; agent.shown = [p.shown[0], cur];
    // the root: published at the pose's root, the mover / current root moved by the learned correction once
    const pubPos = this.managedPos(res.poseRoot), pubYaw = this.managedYaw(res.poseRoot);
    p.roots = [p.roots[1], [[pubPos[0], agent.pubRoot[1], pubPos[2]], pubYaw]];
    agent.pubRoot = [...p.roots[1][0]]; agent.pubYaw = pubYaw; agent.prevRoot = [...agent.pubRoot]; agent.prevYaw = pubYaw;
    const nextPos = this.managedPos(S.curRoot), corr = [nextPos[0] - agent.curRoot[0], 0, nextPos[2] - agent.curRoot[2]];
    const yawCorr = wrapA(this.managedYaw(S.curRoot) - agent.curYaw);
    agent.curRoot = add(agent.curRoot, corr); agent.curYaw += yawCorr;
    agent.mover.position.x += corr[0]; agent.mover.position.z += corr[2];
    agent.mover.yaw += yawCorr; agent.mover.previous_yaw += yawCorr; agent.intent.orientation_yaw += yawCorr;
    // the locomotion buffers take the dodge's states
    agent.pub = Float64Array.from(res.modified); agent.prev = Float64Array.from(S.prevLower); agent.cur = Float64Array.from(S.curLower);
    agent.uPub = this.toLoco(res.upper); agent.uPrev = this.toLoco(S.prevUpper); agent.uCur = this.toLoco(S.curUpper);
    r.upperBaseFromLower(S.curLower, agent.uBase);
    r.lowerToHeading(S.prevLower, 0, 3, agent.headPrev); r.lowerToHeading(S.curLower, 0, 3, agent.headCur);
    agent.pin = [...cl.pins];
    p.steps++;
    return true;
  }
  // the dodge return on the victim's locomotion pose (presentation: the published pair)
  returnStep(agent) {
    if (!this.ret.active) return;
    const pose = agent.published()[1], q = M.matrixToQuat(this.carrier(agent.pubYaw));
    if (this.ret.apply(pose, { q, p: [...agent.pubRoot] })) { agent.shown = [this.retShown || pose, pose]; this.retShown = pose; }
    else this.retShown = null;
  }
}
registerClasses(LiveDodge);
