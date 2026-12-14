// lab/robotics Attack tab: the game's NN parry (upper-only defense, checkpoint Parry1216457, data/defense via
// tools/export_defense.py). A port of ProphecyDefenseFeatures.h (the causal input encoder: rebases, carry,
// conditioning), ProphecyDefenseGeometry.cpp (the saved training skeleton: LowerPose, EncodeUpper, RawPose, Finish,
// ClampExactForearms), ProphecyParryRuntime.cpp (Initialize / PrepareParry / CompleteParry) and the parry half of
// ProphecyNNDefenseRuntime.inl (StartAgentNNParry, AdvanceNNDefenses, StopAgentNNDefense) on the lab's player.
//
// Frames: training space = the lab world (metres, Y up, rotations as row bases). A root frame is the carrier
// (seedRot · yaw^T in the lab, DefenseRoot in the game): the lower state (41) and the upper's two hand effectors are
// in it; the core rotations (10 × rot6) are parent-local. The parry's upper differs from the locomotion upper only by
// the seed rotation on the hand effectors (DefenseUpperToLocomotion).
import * as M from './math.js';
import { MLP } from './mlp.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

// ---- vectors and row bases (FRows: three rows), as ProphecyDefenseFeatures does them
const rd = (p, o) => [p[o], p[o + 1], p[o + 2]];
const wr = (p, o, v) => { p[o] = v[0]; p[o + 1] = v[1]; p[o + 2] = v[2]; };
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const scl = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const ss = (a) => dot(a, a);
const len = (a) => Math.sqrt(ss(a));
const clamp = (x, a, b) => Math.min(Math.max(x, a), b);
function normalize(v) { const l = Math.max(Math.sqrt(ss(v)), 1e-8); return [v[0] / l, v[1] / l, v[2] / l]; }
const tf = (v, R) => add(add(scl(R[0], v[0]), scl(R[1], v[1])), scl(R[2], v[2]));  // Transform: v · R
const inT = (v, R) => [dot(v, R[0]), dot(v, R[1]), dot(v, R[2])];                    // InTransposedBasis: v · R^T
const mul = (A, B) => [tf(A[0], B), tf(A[1], B), tf(A[2], B)];
const tp = (A) => [[A[0][0], A[1][0], A[2][0]], [A[0][1], A[1][1], A[2][1]], [A[0][2], A[1][2], A[2][2]]];
const I3 = () => [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
export const rowsOf = (m) => [[m[0], m[1], m[2]], [m[3], m[4], m[5]], [m[6], m[7], m[8]]];   // M (9) -> rows
export const flat = (R) => [...R[0], ...R[1], ...R[2]];                                      // rows -> M (9)
function rot6(p, o) {
  const A = rd(p, o), B = rd(p, o + 3);
  const X = ss(A) > 1e-16 ? normalize(A) : [1, 0, 0];
  let Y = sub(B, scl(X, dot(X, B)));
  if (ss(Y) <= 1e-16) {
    let k = 0;
    if (Math.abs(X[1]) < Math.abs(X[0])) k = 1;
    if (Math.abs(X[2]) < Math.abs(X[k])) k = 2;
    const e = [0, 0, 0]; e[k] = 1; Y = sub(e, scl(X, dot(X, e)));
  }
  Y = normalize(Y);
  return [X, Y, cross(X, Y)];
}
const write6 = (p, o, R) => { wr(p, o, R[0]); wr(p, o + 3, R[1]); };
const clean6 = (p, o) => write6(p, o, rot6(p, o));
export function cleanUpper(p) { for (let i = 0; i < 60; i += 6) clean6(p, i); for (const i of [63, 69, 78, 84]) clean6(p, i); }
function cleanLower(p) { for (const i of [3, 12, 18, 28, 34]) clean6(p, i); p[24] = clamp(p[24], -1, 1); p[40] = clamp(p[40], -1, 1); }
export function carryUpper(cur, curBase, nextBase, out) { for (let i = 0; i < 90; i++) out[i] = nextBase[i] + (cur[i] - curBase[i]); cleanUpper(out); }
function rebase6(p, o, From, To) { const R = rot6(p, o); wr(p, o, inT(tf(R[0], From), To)); wr(p, o + 3, inT(tf(R[1], From), To)); }
function rebasePos(p, o, FP, From, TP, To) { wr(p, o, inT(sub(add(tf(rd(p, o), From), FP), TP), To)); }
export function rebaseUpper(inp, out, FP, From, TP, To) {
  if (inp !== out) out.set(inp);
  for (let i = 0; i < 60; i += 6) clean6(out, i);
  for (const i of [60, 75]) { rebasePos(out, i, FP, From, TP, To); rebase6(out, i + 3, From, To); rebase6(out, i + 9, From, To); }
}
export function rebaseLower(inp, out, FP, From, TP, To) {
  if (inp !== out) out.set(inp);
  for (const i of [3, 12, 18, 28, 34]) clean6(out, i);
  out[24] = clamp(out[24], -1, 1); out[40] = clamp(out[40], -1, 1);
  for (const i of [0, 9, 25]) rebasePos(out, i, FP, From, TP, To);
  for (const i of [3, 12, 18, 28, 34]) rebase6(out, i, From, To);
  for (const i of [12, 18, 28, 34]) clean6(out, i);  // the native lower payload is cleaned again after its root change
}
// FContext: attacker pelvis / collider samples (previous, current: position + two rows), the attack's Hit-window
// event, the root command, the defender root, the fixed target and the attack labels (+ spear flag)
export function newContext() {
  return { pelvis: [new Float64Array(9), new Float64Array(9)], collider: [new Float64Array(9), new Float64Array(9)], event: 0,
    initialYawDelta: 0, initialWorldDelta: [0, 0, 0], rootP: [0, 0, 0], rootR: I3(), target: [0, 0, 0], controls: new Float64Array(6) };
}
// half attacks (SetDefenseHalfAttackHorizontalVelocity(bRemove, bUseRootVelocity = true)): the attacker's root motion is
// taken out of its previous samples, so the running attacker reads as standing (training Y is vertical)
export function removeAttackerRootHorizontalVelocity(C, rootDelta) {
  if (C.controls[5] >= 0.5) return;
  for (const a of [0, 2]) { C.pelvis[0][a] += rootDelta[a]; C.collider[0][a] += rootDelta[a]; }
}
export function conditioning(C, out) {  // 50 floats
  const R = C.rootR, BC = cross(R[1], R[2]), CA = cross(R[2], R[0]), AB = cross(R[0], R[1]), det = dot(R[0], BC);
  if (!Number.isFinite(det) || Math.abs(det) < 1e-8) return false;
  for (let i = 0; i < 4; i++) {
    const o = 9 * i;
    if (i < 2 && C.controls[5] >= 0.5) { out.fill(0, o, o + 9); continue; }
    const s = i < 2 ? C.pelvis[i] : C.collider[i - 2];
    wr(out, o, inT(sub(rd(s, 0), C.rootP), R)); wr(out, o + 3, inT(rd(s, 3), R)); wr(out, o + 6, inT(rd(s, 6), R));
  }
  out[36] = C.event;
  wr(out, 37, inT(C.initialWorldDelta, R));
  out[40] = C.initialYawDelta;
  const d = sub(C.target, C.rootP);  // the fixed target uses the actual inverse
  wr(out, 41, [dot(d, BC) / det, dot(d, CA) / det, dot(d, AB) / det]);
  for (let i = 0; i < 6; i++) out[44 + i] = C.controls[i];
  return true;
}
export function upperInput(prevUpper, curUpper, prevLower, curLower, nextLower, ctx, out) {
  for (let i = 0; i < 90; i++) { out[i] = prevUpper[i]; out[90 + i] = curUpper[i]; }
  for (let i = 0; i < 9; i++) { out[180 + i] = prevLower[i]; out[189 + i] = curLower[i]; out[198 + i] = nextLower[i]; }
  for (let i = 0; i < 50; i++) out[207 + i] = ctx[i];
}
export function initialRootCommand(r0, r1) {
  const d = Math.atan2(-r1[6], -r1[8]) - Math.atan2(-r0[6], -r0[8]);
  return { delta: sub(rd(r1, 0), rd(r0, 0)), yaw: Math.atan2(Math.sin(d), Math.cos(d)) };
}
export const root12 = (P, R) => [...P, ...R[0], ...R[1], ...R[2]];
export const readRoot12 = (v) => ({ P: rd(v, 0), R: [rd(v, 3), rd(v, 6), rd(v, 9)] });

// ---- the saved training skeleton (FGeometry)
export const PARENTS = [-1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 5, 10, 11, 12, 5, 14, 15, 0, 17, 18, 19, 0, 21, 22, 23];
const CORE = [1, 2, 3, 4, 5, 14, 15, 16, 6, 10];
function plane(v, axis) { const n = normalize(axis); return normalize(sub(v, scl(n, dot(v, n)))); }
function rotate(v, axis, a) {
  const n = normalize(axis), c = Math.cos(a), s = Math.sin(a);
  return add(add(scl(v, c), scl(cross(n, v), s)), scl(n, dot(n, v) * (1 - c)));
}
const axisAngle = (axis, a) => [rotate([1, 0, 0], axis, a), rotate([0, 1, 0], axis, a), rotate([0, 0, 1], axis, a)];
function axisPole(axis, pole) {
  const main = normalize(axis); let up = cross(main, plane(pole, main));
  if (ss(up) <= 1e-16) { const perp = normalize(cross(main, Math.abs(main[2]) < 0.8 ? [0, 0, 1] : [1, 0, 0])); up = cross(main, perp); }
  up = normalize(up);
  return [main, normalize(cross(up, main)), up];
}
export const newPose = () => ({ P: Array.from({ length: 25 }, () => [0, 0, 0]), R: Array.from({ length: 25 }, I3) });
export class Geometry {
  constructor(geo, signed = false) {
    const v3 = (a, n) => Array.from({ length: n }, (_, i) => [a[3 * i], a[3 * i + 1], a[3 * i + 2]]);
    const limbs = (pre, n) => Array.from({ length: n }, (_, i) => ({
      length: [geo[pre + 'ik_limb_lengths'][2 * i], geo[pre + 'ik_limb_lengths'][2 * i + 1]],
      pole: [rd(geo[pre + 'ik_local_pole_axis'], 6 * i), rd(geo[pre + 'ik_local_pole_axis'], 6 * i + 3)],
      toeOffset: rd(geo[pre + 'ik_toe_offsets'], 3 * i), toeAxis: rd(geo[pre + 'ik_toe_axis'], 3 * i) }));
    this.lowerOff = v3(geo['lower/local_offsets'], 25); this.fullOff = v3(geo['full/local_offsets'], 25);
    this.lowerLegs = limbs('lower/', 2); this.fullLimbs = limbs('full/', 4);  // arms L / R, legs L / R
    this.projToeOff = v3(geo['projection/ik_toe_offsets'], 2); this.projToeAxis = v3(geo['projection/ik_toe_axis'], 2);
    this.signed = signed;
  }
  limb(pose, start, mid, end, toe, st, so, G, off, RP, RR, hemisphere) {
    const SR = mul(rot6(st, so + 9), RR), ER = rot6(st, so + 3), endRoot = rd(st, so);
    pose.R[start] = SR; pose.P[mid] = add(tf(off[mid], SR), pose.P[start]);
    pose.P[end] = add(tf(endRoot, RR), RP);
    let axis = sub(pose.P[end], pose.P[mid]);
    if (ss(axis) <= 1e-16) axis = tf(off[end], SR);
    let worldPole = tf(G.pole[0], SR), localPole = G.pole[1];
    if (this.signed && toe >= 0) {
      worldPole = normalize(cross(sub(pose.P[mid], pose.P[start]), worldPole));
      localPole = normalize(cross(off[end], localPole));
    }
    pose.R[mid] = mul(tp(axisPole(off[end], localPole)), axisPole(axis, worldPole));
    if (hemisphere && !this.signed && toe >= 0 && dot(pose.R[mid][2], SR[2]) < 0) {
      const n = normalize(axis), a = plane(pose.R[mid][2], n), b = plane(SR[2], n);
      const ang = Math.atan2(dot(cross(a, b), n), dot(a, b));
      pose.R[mid] = pose.R[mid].map((row) => rotate(row, n, ang));
    }
    pose.R[end] = mul(ER, RR);
    if (toe >= 0) {
      pose.P[toe] = add(tf(add(endRoot, tf(G.toeOffset, ER)), RR), RP);
      pose.R[toe] = mul(mul(axisAngle(G.toeAxis, clamp(st[so + 15], -1, 1) * (Math.PI / 2)), ER), RR);
    }
  }
  // the lower clip's fallback FK: the upper body rigid on the pelvis (local offsets accumulated), the legs solved
  lowerPose(input, RP, RR, out = newPose(), legs = true) {
    const L = Float64Array.from(input); if (legs) cleanLower(L); else clean6(L, 3);
    out.P[0] = add(tf(rd(L, 0), RR), RP); out.R[0] = mul(rot6(L, 3), RR);
    for (let i = 1; i < (legs ? 25 : 17); i++) { const p = PARENTS[i]; out.R[i] = out.R[p]; out.P[i] = add(tf(this.lowerOff[i], out.R[p]), out.P[p]); }
    if (legs) for (let leg = 0; leg < 2; leg++) { const s = 17 + 4 * leg; this.limb(out, s, s + 1, s + 2, s + 3, L, 9 + 16 * leg, this.lowerLegs[leg], this.lowerOff, RP, RR, true); }
    return out;
  }
  static encodeUpper(pose, RP, RR, upper = new Float64Array(90)) {
    for (let i = 0; i < 10; i++) write6(upper, 6 * i, mul(pose.R[CORE[i]], tp(pose.R[PARENTS[CORE[i]]])));
    for (let a = 0; a < 2; a++) {
      const s = 7 + 4 * a, e = s + 2, o = 60 + 15 * a;
      wr(upper, o, inT(sub(pose.P[e], RP), RR)); write6(upper, o + 3, mul(pose.R[e], tp(RR))); write6(upper, o + 9, mul(pose.R[s], tp(RR)));
    }
    cleanUpper(upper);
    return upper;
  }
  rawPose(inLower, inUpper, RP, RR, out = newPose(), legs = true) {
    const L = Float64Array.from(inLower), U = Float64Array.from(inUpper);
    for (let pass = 0; pass < 2; pass++) { if (legs) cleanLower(L); else clean6(L, 3); cleanUpper(U); }  // compose + output_to_pose
    out.P[0] = add(tf(rd(L, 0), RR), RP); out.R[0] = mul(rot6(L, 3), RR);
    for (let slot = 0; slot < 10; slot++) {
      const i = CORE[slot], p = PARENTS[i];
      out.P[i] = add(tf(this.fullOff[i], out.R[p]), out.P[p]); out.R[i] = mul(rot6(U, 6 * slot), out.R[p]);
    }
    for (let l = 0; l < (legs ? 4 : 2); l++) {
      const leg = l >= 2, s = leg ? 17 + 4 * (l - 2) : 7 + 4 * l;
      out.P[s] = add(tf(this.fullOff[s], out.R[PARENTS[s]]), out.P[PARENTS[s]]);
      this.limb(out, s, s + 1, s + 2, leg ? s + 3 : -1, leg ? L : U, leg ? 9 + 16 * (l - 2) : 60 + 15 * l, this.fullLimbs[l], this.fullOff, RP, RR, false);
    }
    return out;
  }
  // the candidate's change over the baseline decode, applied onto the frozen (accepted locomotion) pose; pelvis and
  // legs stay the frozen ones
  finish(lower, upper, RP, RR, frozen, baseline, out = newPose()) {
    const base = this.rawPose(lower, baseline, RP, RR, newPose(), false), cand = this.rawPose(lower, upper, RP, RR, newPose(), false);
    for (let i = 0; i < 25; i++) {
      if (i === 0 || i >= 17) { out.P[i] = [...frozen.P[i]]; out.R[i] = frozen.R[i].map((r) => [...r]); continue; }
      out.P[i] = add(frozen.P[i], sub(cand.P[i], base.P[i]));
      out.R[i] = mul(mul(cand.R[i], tp(base.R[i])), frozen.R[i]);
    }
    return out;
  }
  // the trainer's HandClamp with zero margin: each hand effector put back at the forearm length from its elbow
  clampExactForearms(lower, upper) {
    const slots = [0, 1, 2, 3, 4, 8, 9], bones = [1, 2, 3, 4, 5, 6, 10], parentSlots = [0, 1, 2, 3, 4, 5, 5];
    const P = [rd(lower, 0)], R = [rot6(lower, 3)];
    for (let i = 0; i < 7; i++) {
      const p = parentSlots[i];
      P[i + 1] = add(P[p], tf(this.fullOff[bones[i]], R[p])); R[i + 1] = mul(rot6(upper, 6 * slots[i]), R[p]);
    }
    for (let side = 0; side < 2; side++) {
      const sh = 7 + 4 * side, o = 60 + 15 * side, par = 6 + side, arm = rot6(upper, o + 9);
      const elbow = add(add(P[par], tf(this.fullOff[sh], R[par])), tf(this.fullOff[sh + 1], arm));
      const d = sub(rd(upper, o), elbow), dist = len(d), L = this.fullLimbs[side].length[1];
      if (dist === L) continue;
      let dir;
      if (dist > 1e-6) dir = scl(d, 1 / dist);  // 1e-8 in the game's float32; a hand built exactly on the elbow is ~1e-8 off here
      else { const f = tf(this.fullOff[sh + 2], arm), n = len(f); dir = n > 1e-8 ? scl(f, 1 / n) : [1, 0, 0]; }
      wr(upper, o, add(elbow, scl(dir, L)));
    }
  }
}

// ---- the recurrent parry state (FParryState, PrepareParry, CompleteParry)
export class ParryState {
  // primers: two consecutive completed samples, each in its own root (12 = position + rows)
  initialize(lower0, upper0, root0, lower1, upper1, root1, baseline1) {
    this.prevLower = Float64Array.from(lower0); this.prevUpper = Float64Array.from(upper0);
    this.curLower = Float64Array.from(lower1); this.curUpper = Float64Array.from(upper1); this.curBaseline = Float64Array.from(baseline1);
    this.prevRoot = readRoot12(root0); this.curRoot = readRoot12(root1);
    const c = initialRootCommand(root0, root1); this.initialWorldDelta = c.delta; this.initialYawDelta = c.yaw;
    this.steps = 0; this.ready = true;
    this.work = { heldLower: new Float64Array(41), heldBaseline: new Float64Array(90), step: -1 };
  }
  prepare(nextLower, nextBaseline, nextRoot, ctx, drawn, input) {
    const W = this.work; W.step = -1;
    if (!this.ready) return false;
    ctx.rootP = this.curRoot.P; ctx.rootR = this.curRoot.R; ctx.initialWorldDelta = this.initialWorldDelta; ctx.initialYawDelta = this.initialYawDelta;
    const cond = new Float64Array(50);
    if (!conditioning(ctx, cond)) return false;
    const pl = new Float64Array(41), pu = new Float64Array(90), A = this.prevRoot, B = this.curRoot;
    rebaseLower(this.prevLower, pl, A.P, A.R, B.P, B.R); rebaseUpper(this.prevUpper, pu, A.P, A.R, B.P, B.R);
    rebaseLower(nextLower, W.heldLower, nextRoot.P, nextRoot.R, B.P, B.R); rebaseUpper(nextBaseline, W.heldBaseline, nextRoot.P, nextRoot.R, B.P, B.R);
    upperInput(pu, this.curUpper, pl, this.curLower, W.heldLower, cond, input);
    input[257] = drawn; W.step = this.steps;
    return true;
  }
  complete(delta, nextLower, nextBaseline, nextRoot, frozen, geom, exactForearms) {
    const W = this.work;
    if (!this.ready || W.step !== this.steps) return null;
    const upper = new Float64Array(90); carryUpper(this.curUpper, this.curBaseline, W.heldBaseline, upper);
    for (let i = 0; i < 90; i++) upper[i] += delta[i];
    cleanUpper(upper);
    if (exactForearms) geom.clampExactForearms(W.heldLower, upper);
    const pose = geom.finish(W.heldLower, upper, this.curRoot.P, this.curRoot.R, frozen, W.heldBaseline);
    this.prevLower.set(this.curLower); this.prevUpper.set(this.curUpper);
    // the recurrent state is the learned representation, never re-encoded from the presentation pose
    rebaseUpper(upper, this.curUpper, this.curRoot.P, this.curRoot.R, nextRoot.P, nextRoot.R);
    this.curLower.set(nextLower); this.curBaseline.set(nextBaseline);
    this.prevRoot = this.curRoot; this.curRoot = nextRoot; this.steps++;
    return pose;
  }
}

// ---- the model + contract (data/defense/parry.json, parry.bin)
export class ParryModel {
  constructor(c, buf) {
    this.c = c; this.net = new MLP(buf, c.model); this.geom = new Geometry(c.geometry, false);
    this.exactForearms = !!c.source.exact_forearms;
    this.attackBoxes = c.attacker_colliders.map((b) => ({ name: b.name, bone: b.bone, offset: b.offset, axes: [b.axes.slice(0, 3), b.axes.slice(3, 6), b.axes.slice(6, 9)], half: b.half }));
  }
  // FContactGeometry::BuildAttachedBox: a training attack box on its bone (raw attachment)
  attachedBox(P, R, i) {
    const b = this.attackBoxes[i];
    return { center: add(P, tf(b.offset, R)), axes: b.axes.map((a) => { const v = tf(a, R); return scl(v, 1 / Math.max(len(v), 1e-12)); }) };
  }
  // DefenseAttackCollider: the attack's training box from its labels (headbutt, kick calves, punch forearms, the blade)
  attackCollider(family, labels) {
    let name = 'blade';
    if (labels[4] > 0.5) name = 'head';
    else if (labels[3] > 0.5) name = family.toLowerCase() === 'kickl' ? 'calf_l' : 'calf_r';
    else if (labels[2] > 0.5) name = /l$/i.test(family) ? 'lowerarm_l' : 'lowerarm_r';
    return this.attackBoxes.findIndex((b) => b.name === name);
  }
}
export { rd, wr, dot, cross, add, sub, scl, ss, len, clamp, normalize, rot6, write6, clean6, cleanLower, tf, inT, mul, tp, I3, plane, rotate, axisAngle, wrapA, yawOf };

// ---- the live parry on the lab's player (StartAgentNNParry / AdvanceNNDefenses / StopAgentNNDefense)
// The Blueprint (NewFunction): while the attacker attacks and the victim is in locomotion, Start NN Parry (3 s);
// the request waits for the attack's Armed latch (+ the parry start delay: 0 for every attack at tick 5), then the
// parry takes the upper body from the victim's two last completed poses; it ends 2 attack frames after Hit
// (SetDefenseFramesAfterHit 2), when the attack ends, or after 3 s; the upper body then returns with the parry FK
// return (Set Parry FK Return). The legs and pelvis stay the victim's locomotion throughout.
const wrapA = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const yawOf = (R) => Math.atan2(-R[1][0], -R[1][2]);
export class LiveParry {
  constructor(model, rig, fk) {
    this.model = model; this.rig = rig; this.fk = fk;
    this.map = model.c.joint_names.map((n) => rig.names.indexOf(n));  // parry joint -> lab bone
    if (this.map.some((i) => i < 0)) throw new Error('parry skeleton: a bone is missing from the lab rig');
    this.seedT = M.transpose(rig.seedRot);
    this.reset();
  }
  reset() { this.p = null; this.want = null; this.events = []; this.last = null; this.fk.cancel(); }
  get active() { return !!this.p; }
  frame(root, yaw) { return { P: [...root], R: rowsOf(M.mul(this.rig.seedRot, M.transpose(M.yawMatrix(yaw)))) }; }
  // EncodeSlashPose: the locomotion encoding about root / yaw with root-relative (component frame) hands
  encode(pose, root, yaw) {
    const e = this.rig.encode(pose, root, yaw);
    for (const o of [60, 75]) {
      M.writeV3(e.upper, o, M.tr(M.readV3(e.upper, o), this.seedT));
      M.writeRot6(M.mul(M.matrixFromRot6(e.upper, o + 3), this.seedT), e.upper, o + 3);
      M.writeRot6(M.mul(M.matrixFromRot6(e.upper, o + 9), this.seedT), e.upper, o + 9);
    }
    return e;
  }
  toLoco(upper) {  // DefenseUpperToLocomotion: the hand effectors into the locomotion upper's frame
    const out = Float64Array.from(upper), S = this.rig.seedRot;
    for (const o of [60, 75]) {
      M.writeV3(out, o, M.tr(M.readV3(upper, o), S));
      for (const k of [3, 9]) M.writeRot6(M.mul(M.matrixFromRot6(upper, o + k), S), out, o + k);
    }
    return out;
  }
  // a new attack: the victim asks to parry it (queued until Armed)
  request(s) { if (!this.p && (!this.want || this.want.s !== s) && !(this.last && this.last.s === s)) this.want = { s }; }
  // hist: the victim's two completed poses before this step ({ pair, roots: [[root, yaw], [root, yaw]] })
  start(agent, s, hist) {
    const g = this.model.geom, labels = Array.from(s.state.slice(265, 270));
    const collider = this.model.attackCollider(s.family, labels);
    if (collider < 0) return false;
    const L = [], U = [], roots = [];
    for (let i = 0; i < 2; i++) {
      const [root, yaw] = hist.roots[i], e = this.encode(hist.pair[i], root, yaw), f = this.frame(root, yaw);
      L.push(e.lower); U.push(e.upper); roots.push(root12(f.P, f.R));
    }
    const r1 = readRoot12(roots[1]), base = Geometry.encodeUpper(g.lowerPose(L[1], r1.P, r1.R), r1.P, r1.R);
    const state = new ParryState(); state.initialize(L[0], U[0], roots[0], L[1], U[1], roots[1], base);
    const ctx = newContext(); ctx.target = [...s.target]; for (let i = 0; i < 5; i++) ctx.controls[i] = labels[i];
    this.p = { s, state, ctx, collider, attackerFrame: s.frame - 1, steps: 0, maxSteps: 90, shown: [hist.pair[0], hist.pair[1]] };
    this.want = null; this.fk.cancel();
    this.events.push({ t: 'start', family: s.family, frame: s.frame, box: this.model.attackBoxes[collider].name });
    return true;
  }
  stop(agent, reason, fkOn = true) {
    const p = this.p; if (!p) return;
    this.p = null; agent.shown = null;
    this.last = { s: p.s, steps: p.steps, reason };
    this.events.push({ t: 'end', family: p.s.family, reason, steps: p.steps });
    if (fkOn) this.fk.begin('parry', p.shown[0], p.shown[1]);
  }
  // one 30 Hz step, after the attacker's and the victim's locomotion steps. atk: the Attacker; pair: its visible
  // world poses (previous, current); hist: the victim's poses before its step (for a start); opt: opt.atk
  step(agent, atk, pair, hist, opt = {}) {
    this.events = [];
    const s = atk.slash, delay = 0, afterHit = opt.parryAfterHit ?? 2;
    if (!this.p && this.want) {
      if (!s || s !== this.want.s || (s.hitFrame >= 0 && s.frame - s.hitFrame >= afterHit)) this.want = null;  // past its deadline
      else if (s.armedFrame >= 0 && 2 * (s.frame - s.armedFrame) >= delay) this.start(agent, s, hist);
    }
    if (!this.p) { this.returnStep(agent); return false; }
    const p = this.p;
    if (!s || s !== p.s) { this.stop(agent, 'attack ended', opt.fk !== false); this.returnStep(agent); return false; }
    if (s.hitFrame >= 0 && s.frame - s.hitFrame >= afterHit) { this.stop(agent, 'hit', opt.fk !== false); this.returnStep(agent); return false; }
    if (p.steps >= p.maxSteps) { this.stop(agent, 'max duration', opt.fk !== false); this.returnStep(agent); return false; }
    if (s.frame === p.attackerFrame) return true;
    const g = this.model.geom, r = this.rig, root = this.frame(agent.pubRoot, agent.pubYaw), nextLower = Float64Array.from(agent.pub);
    // the frozen pose: the training skeleton on the new lower, with the accepted locomotion pelvis and legs
    const frozen = g.lowerPose(nextLower, root.P, root.R), base = new Float64Array(90);
    r.upperBaseFromLower(agent.pub, base);
    const cl = { foot: agent.opts.clampFoot, calf: agent.opts.clampCalf, calfLeeway: agent.opts.calfLeeway };
    const loco = r.toWorld(r.decode(agent.pub, base, cl), agent.pubRoot, agent.pubYaw);
    for (const b of [0, 17, 18, 19, 20, 21, 22, 23, 24]) { frozen.P[b] = [...loco.P[this.map[b]]]; frozen.R[b] = rowsOf(loco.R[this.map[b]]); }
    const nextBaseline = Geometry.encodeUpper(frozen, root.P, root.R);
    // the attacker's pelvis and one training box, previous and current
    const ctx = p.ctx, pb = this.map[0], cb = this.map[this.model.attackBoxes[p.collider].bone];
    for (let f = 0; f < 2; f++) {
      const ap = pair[f], PR = rowsOf(ap.R[pb]), box = this.model.attachedBox(ap.P[cb], rowsOf(ap.R[cb]), p.collider);
      ctx.pelvis[f].set([...ap.P[pb], ...PR[0], ...PR[1]]);
      ctx.collider[f].set([...box.center, ...box.axes[0], ...box.axes[1]]);
    }
    ctx.event = s.frame >= 2 ? 1 : 0;
    if (s.half && opt.halfVelocity !== false) removeAttackerRootHorizontalVelocity(ctx, sub(atk.agent.pubRoot, atk.agent.prevPubRoot));
    ctx.target = [...s.target];
    const planned = this.frame(agent.curRoot, agent.curYaw);
    p.state.initialWorldDelta = sub(planned.P, root.P); p.state.initialYawDelta = wrapA(yawOf(planned.R) - yawOf(root.R));
    const input = new Float64Array(258);
    if (!p.state.prepare(nextLower, nextBaseline, root, ctx, opt.drawn ? 1 : 0, input)) { this.stop(agent, 'failed', false); return false; }
    p.attackerFrame = s.frame;
    const delta = this.model.net.run(input);
    const pose = p.state.complete(delta, nextLower, nextBaseline, root, frozen, g, this.model.exactForearms);
    if (!pose) { this.stop(agent, 'failed', false); return false; }
    // published: the parry pose (lab bones); the locomotion upper continues from the parry's upper state
    const cur = { P: new Array(25), R: new Array(25) };
    for (let j = 0; j < 25; j++) { cur.P[this.map[j]] = pose.P[j]; cur.R[this.map[j]] = flat(pose.R[j]); }
    this.rig.defenseForearms(cur);  // the forearm roll convention, the hands on their fixed attachment (DefenseForearmRoll)
    p.shown = [p.shown[1], cur]; agent.shown = [p.shown[0], cur];
    const atCur = new Float64Array(90); rebaseUpper(p.state.curUpper, atCur, root.P, root.R, planned.P, planned.R);
    agent.uPub = this.toLoco(p.state.curUpper); agent.uCur = this.toLoco(atCur);
    p.steps++;
    return true;
  }
  // the parry FK return on the victim's locomotion (the accepted mixture published and fed back to the upper NN)
  returnStep(agent) {
    if (!this.fk.active) return;
    const pose = agent.published()[1];
    if (this.fk.apply(pose)) { agent.uPub = this.rig.encode(pose, agent.pubRoot, agent.pubYaw).upper; agent.uCur = this.rig.encode(pose, agent.curRoot, agent.curYaw).upper; }
  }
}
registerClasses(LiveParry, ParryState);
