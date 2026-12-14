// Realtime slope adaptation of the NN pose. Closed form, no iteration, no state except one pelvis spring.
// The NN keeps walking on its flat ground (the root plane); each rendered frame this maps its legs onto the terrain:
//   1. each foot keeps its NN horizontal position and its NN clearance above the ground, measured on the sole;
//   2. the ground under each sole is a least-squares plane through terrain heights at the sole corners, and a
//      foot near the ground turns onto that plane (fully when planted, not at all 15 cm up);
//   3. the pelvis drops just enough that no planted leg (NN pin) is longer than in the NN pose (spring smoothed, hard
//      limited by full leg length), so the stretched leg keeps the NN's knee bend and the other leg bends more;
//   4. analytic two-bone IK with the knee in the NN's knee plane; thigh swing keeps the NN twist, calf and toes
//      are rebuilt exactly like the game's DecodeLocomotionPose.
// On flat ground every step reduces to the identity. Everything is in the lab world (Y up, metres).
import * as M from './math.js';

// a below a limit b, with a C1 corner of width k (exact when a <= b; follows b + k/2 once far above it)
const softCap = (a, b, k) => { const x = a - b; return x <= 0 ? a : x < k ? a - x * x / (2 * k) : b + k / 2; };
const smooth = (a, b, x) => { const t = M.clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const LEG_BONES = new Set([17, 18, 19, 20, 21, 22, 23, 24]);

// The physics asset's foot box split at the ball joint: heel..ball on the foot bone, ball..tip on the ball bone.
// Returned in each bone's policy-local frame (metres, row matrix), plus the sole corners used by the IK.
export function footGeometry(contract, rig) {
  return rig.limbs.map((limb, li) => {
    const s = contract.body_shapes[rig.names[limb.end]].find((x) => x.kind === 'box');
    const q = s.quat, qi = [-q[0], -q[1], -q[2], q[3]], h = s.half_extent_cm, c = s.pos;
    const ballU = [limb.toeOffset[0] * 100, -limb.toeOffset[1] * 100, limb.toeOffset[2] * 100];  // Unreal foot local
    const b = M.quatRotate(qi, M.sub(ballU, c));  // ball joint in box local
    const sole = Math.sign(b[0]) || -1;          // box local X side that faces the ground
    const toU = (boxLocal) => M.add(c, M.quatRotate(q, boxLocal));
    const pol = (u) => [u[0] / 100, -u[1] / 100, u[2] / 100];
    const rs = M.mirrorY(M.quatToMatrix(q));
    const footHalf = [h[0], (b[1] + h[1]) / 2, h[2]], footCenter = [0, (b[1] - h[1]) / 2, 0];
    // the toe part keeps the foot box height (an extension of it); its sole stays on the foot sole
    const toeHx = h[0], toeHalf = [toeHx, (h[1] - b[1]) / 2, h[2] * 0.95], toeCenter = [sole * (h[0] - toeHx), (b[1] + h[1]) / 2, 0];
    // The ball bone's bind frame is the foot's turned by the toe hinge at toe = -1 (-90°): the NN's neutral toe
    // (the game publishes the decoded ball rotation as is, so the mesh's toes are skinned to that frame).
    const bindT = M.transpose(M.axisAngleMatrix(limb.toeAxis, -rig.toeAlpha));
    const corners = (center, half, ballRel) => {
      const out = [];
      for (const sy of [-1, 1]) for (const sz of [-1, 1]) {
        const u = toU([center[0] + sole * half[0], center[1] + sy * half[1], center[2] + sz * half[2]]);
        out.push(ballRel ? M.tr(pol(M.sub(u, ballU)), bindT) : pol(u));
      }
      return out;
    };
    return {
      foot: { rs, p: pol(toU(footCenter)), size: footHalf.map((x) => x / 50) },
      toe: { rs: M.mul(rs, bindT), p: M.tr(pol(M.sub(toU(toeCenter), ballU)), bindT), size: toeHalf.map((x) => x / 50) },
      footSole: corners(footCenter, footHalf, false),  // foot bone local
      toeSole: corners(toeCenter, toeHalf, true),      // ball bone local
    };
  });
}

const SLOPE_STATE = ['off', 'vel', 'primed', 'ry', 'rv', 'lastRoot', 'ext', 'extV', 'follow', 'tilt', 'ty', 'tyV'];
export class SlopeIK {
  constructor(rig, geo) {
    this.rig = rig; this.geo = geo;
    this.a = rig.limbs.map((l) => M.len(rig.offsets[l.mid]));
    this.b = rig.limbs.map((l) => M.len(rig.offsets[l.end]));
    this.reset();
  }
  // In medias res (js/medias.js): the springs and their memory (everything reset() sets)
  getState() { const o = {}; for (const k of SLOPE_STATE) o[k] = structuredClone(this[k]); return o; }
  setState(o) { for (const k of SLOPE_STATE) if (o[k] !== undefined) this[k] = structuredClone(o[k]); }
  reset() { this.off = 0; this.vel = 0; this.primed = false; this.ry = 0; this.rv = 0; this.lastRoot = 0; this.ext = [0, 0]; this.extV = [0, 0]; this.follow = [1, 1]; this.tilt = [1, 1]; this.ty = [0, 0]; this.tyV = [0, 0]; }
  hz = +(globalThis.process?.env?.PELHZ ?? 4);  // pelvis spring frequency going down
  hzUp = +(globalThis.process?.env?.PELUP ?? 0.7);  // and going back up
  landRange = +(globalThis.process?.env?.LAND ?? 0.35);  // a landing foot starts to count this high above the ground
  softStart = +(globalThis.process?.env?.SOFTCAP ?? 0.97);  // extension (of the chain) above which the soft reach starts
  kneeHz = +(globalThis.process?.env?.KNEEHZ ?? 8);  // knee straightening damping
  followHz = +(globalThis.process?.env?.FOLLOWHZ ?? 4);  // how fast a foot is handed between terrain and NN height
  tiltHz = +(globalThis.process?.env?.TILTHZ ?? 5);  // foot turning onto the slope
  swingHz = +(globalThis.process?.env?.SWINGHZ ?? 10);  // a foot in the air follows terrain-height changes
  sole(li, P, R) {
    const l = this.rig.limbs[li], g = this.geo[li];
    return [...g.footSole.map((p) => M.add(P[l.end], M.tr(p, R[l.end]))), ...g.toeSole.map((p) => M.add(P[l.toe], M.tr(p, R[l.toe])))];
  }
  // pose: world {P, R}; toe: NN toe values [l, r]; rootY: the NN's ground height; height(x, z): terrain.
  // pin: the NN's planted probability per foot (a foot it is lifting may stretch its leg to full length).
  // fwd: horizontal travel direction (a foot ahead of the hip is landing, one behind is leaving).
  solve(pose, toe, rootY, height, dt, cut, pin = [1, 1], fwd = null) {
    const rig = this.rig, P = pose.P.slice(), R = pose.R.slice(), info = { legs: [] };
    const legs = [0, 1].map((li) => {
      // heel and ball corners carry the foot; the toe tips are handled by the toe joint below
      const l = rig.limbs[li], S = this.sole(li, P, R).slice(0, 6), A = P[l.end];
      const clear = Math.min(...S.map((p) => p[1])) - rootY;
      // least-squares plane y = gm + ga (x - xm) + gb (z - zm) through the terrain under the sole corners
      const g = S.map((p) => height(p[0], p[2]));
      let xm = 0, zm = 0, gm = 0;
      for (let k = 0; k < S.length; k++) { xm += S[k][0]; zm += S[k][2]; gm += g[k]; }
      xm /= S.length; zm /= S.length; gm /= S.length;
      let sxx = 0, sxz = 0, szz = 0, sxg = 0, szg = 0;
      for (let k = 0; k < S.length; k++) {
        const dx = S[k][0] - xm, dz = S[k][2] - zm, dg = g[k] - gm;
        sxx += dx * dx; sxz += dx * dz; szz += dz * dz; sxg += dx * dg; szg += dz * dg;
      }
      const det = sxx * szz - sxz * sxz;
      const ga = det > 1e-12 ? (sxg * szz - szg * sxz) / det : 0, gb = det > 1e-12 ? (szg * sxx - sxg * sxz) / det : 0;
      const plane = (x, z) => gm + ga * (x - xm) + gb * (z - zm);
      const n = M.safeNormal([-ga, 1, -gb]);
      // turn the foot onto the plane, by how close it is to the ground
      // tilt weight from the height above the ground, smoothed per leg: a landing foot turns onto the slope over a
      // few frames instead of within the one or two frames it takes to cross the last centimetres
      const wt = 1 - smooth(0.03, 0.2, clear);
      if (cut || !this.primed || dt <= 0) { if (cut || !this.primed) this.tilt[li] = wt; }
      else this.tilt[li] += (wt - this.tilt[li]) * (1 - Math.exp(-dt * 2 * Math.PI * this.tiltHz));
      const w = this.tilt[li];
      const tilt = Math.acos(M.clamp(n[1], -1, 1)) * w;
      const axis = M.safeNormal(M.cross([0, 1, 0], n), [1, 0, 0]);
      const Q = M.axisAngleMatrix(axis, tilt);  // row matrix: v . Q rotates v about axis
      const Rf = M.mul(R[l.end], Q);
      // ankle height that keeps the NN clearance on the tilted sole
      let need = -Infinity;
      for (const p of S) {
        const s = M.tr(M.sub(p, A), Q);
        need = Math.max(need, plane(A[0] + s[0], A[2] + s[2]) - s[1]);
      }
      // How much the foot follows the terrain (else it keeps its NN height, never closer than 2 cm to the terrain):
      // fully while the NN keeps it planted, and while it comes down ahead of the hip to land; a foot leaving behind
      // is let go as the NN lifts it (no knee snapping straight to chase lower ground behind), a foot high in the
      // swing keeps its NN height (no extra folding of a leg kicked up behind). Smoothed per leg.
      const H0 = P[l.start], planted = M.clamp(pin[li], 0, 1), near = 1 - smooth(0.03, 0.15, clear);
      const ahead = fwd ? smooth(-0.05, 0.1, (A[0] - H0[0]) * fwd[0] + (A[2] - H0[2]) * fwd[2]) : 1;
      const support = near * planted, follow = Math.max(support, ahead * (1 - smooth(0.2, 0.5, clear)));
      if (cut || !this.primed || dt <= 0) { if (cut || !this.primed) this.follow[li] = follow; }
      else this.follow[li] += (follow - this.follow[li]) * (1 - Math.exp(-dt * 2 * Math.PI * this.followHz));
      const yTerrain = clear + need, yFloor = yTerrain - clear + 0.02;
      let ty = Math.max(A[1] + (yTerrain - A[1]) * this.follow[li], Math.min(yTerrain, yFloor));
      // a foot in the air reaches its terrain-adapted height through a fast spring (the terrain under a swinging
      // foot can change abruptly at a crease or a wall corner); a planted foot is exact; never below its floor
      if (cut || !this.primed || dt <= 0) { if (cut || !this.primed) { this.ty[li] = ty - A[1]; this.tyV[li] = 0; } }
      else {
        const w0 = 2 * Math.PI * this.swingHz, goal = ty - A[1];
        for (let t = dt; t > 1e-9; t -= 1 / 240) {
          const h = Math.min(t, 1 / 240);
          this.tyV[li] += (w0 * w0 * (goal - this.ty[li]) - 2 * w0 * this.tyV[li]) * h; this.ty[li] += this.tyV[li] * h;
        }
      }
      ty = Math.max(ty + (A[1] + this.ty[li] - ty) * (1 - support), Math.min(yTerrain, yFloor));
      const T = [A[0], ty, A[2]];
      // the NN's own chain: thigh from the rig, calf as decoded (the calf clamp leaves it a few cm of leeway), so
      // the IK reproduces the NN leg exactly where nothing changes
      const b = M.len(M.sub(A, P[l.mid])), R0 = this.a[li] + b, lf = M.len(M.sub(P[l.start], A));
      // soft reach: beyond the NN's own extension (and 94% of the chain), extension slows down exponentially
      // toward a 99.9% straight knee, removing the straight-knee singularity (knee pop)
      const start = Math.max(0.94 * R0, Math.min(lf, this.softStart * R0)), band = 0.999 * R0 - start;
      return { li, l, A, T, Rf, Q, clear, w, n, p0: [xm, gm, zm], lf, b, start, band, support, ahead, near, planted };
    });
    // pelvis: each leg asks for the drop that keeps it no longer than in the NN pose, weighted by how much it
    // matters: a foot near the ground ahead of the hip is about to land (full weight, so the pelvis is already
    // down at contact); one behind counts as long as the NN keeps it planted, so a leaving foot that cannot reach
    // stays a little above the ground as when it pushes off. The hard limit keeps a planted foot reachable.
    let target = 0, hard = 0;
    for (const L of legs) {
      const H = P[L.l.start], max = L.start + 0.3 * L.band;  // planted feet stay where the soft reach still reaches them (< 2 mm)
      const nearLanding = 1 - smooth(0.03, this.landRange, L.clear), support = L.support, weight = Math.max(support, nearLanding * L.ahead);
      const dh = Math.hypot(L.T[0] - H[0], L.T[2] - H[2]);
      const reach = (len) => Math.min(0, L.T[1] + Math.sqrt(Math.max(0, len * len - dh * dh)) - H[1]);
      target = Math.min(target, weight * reach(Math.min(L.lf, max))); hard = Math.min(hard, support * reach(max));
      L.support = support;
    }
    target = Math.max(target, -0.5); hard = Math.max(hard, -0.6);
    if (cut || !this.primed) { this.off = target; this.vel = 0; this.ry = rootY; this.rv = 0; this.lastRoot = rootY; this.primed = true; }
    else {  // critically damped spring, substepped for any frame rate
      // down quickly, back up slowly: on a slope the pelvis settles at the drop the gait keeps needing instead of
      // bobbing back up between steps
      for (let t = dt; t > 1e-9; t -= 1 / 240) {
        const h = Math.min(t, 1 / 240), w0 = 2 * Math.PI * (target < this.off ? this.hz : this.hzUp);
        this.vel += (w0 * w0 * (target - this.off) - 2 * w0 * this.vel) * h;
        this.off += this.vel * h;
      }
      // the body follows the root height through a spring that also tracks its speed: no lag on a slope, no jolt
      // where the slope starts or ends (the feet stay exactly on the terrain)
      const tv = dt > 0 ? (rootY - this.lastRoot) / dt : 0, w1 = 2 * Math.PI * 5;
      for (let t = 0; t < dt - 1e-9; t += 1 / 240) {
        const h = Math.min(dt - t, 1 / 240), y = this.lastRoot + tv * (t + h);  // the root moves during the frame
        this.rv += (w1 * w1 * (y - this.ry) + 2 * w1 * (tv - this.rv)) * h;
        this.ry += this.rv * h;
      }
      this.lastRoot = rootY;
    }
    const off = softCap(this.off + (this.ry - rootY), hard, 0.02);  // no kink when the reach limit takes over
    for (let i = 0; i < P.length; i++) if (!LEG_BONES.has(i) || i === 17 || i === 21) P[i] = [P[i][0], P[i][1] + off, P[i][2]];
    // legs
    for (const L of legs) {
      const l = L.l, H = P[l.start], a = this.a[L.li], b = L.b;
      const Knn = [pose.P[l.mid][0], pose.P[l.mid][1] + off, pose.P[l.mid][2]];
      const v = M.sub(L.T, H), d0 = M.len(v), dir = M.safeNormal(v, [0, -1, 0]);
      // knee damping: the extension the IK adds to the NN leg straightens through a critically damped spring
      // (bending stays immediate, so a foot never goes into the ground), then the soft reach
      const want = d0 - L.lf;
      if (cut || dt <= 0) { if (cut) { this.ext[L.li] = want; this.extV[L.li] = 0; } }
      else {
        const w0 = 2 * Math.PI * this.kneeHz;
        for (let t = dt; t > 1e-9; t -= 1 / 240) {
          const h = Math.min(t, 1 / 240);
          this.extV[L.li] += (w0 * w0 * (want - this.ext[L.li]) - 2 * w0 * this.extV[L.li]) * h;
          this.ext[L.li] += this.extV[L.li] * h;
        }
      }
      // the damping matters only where the knee nears straight; elsewhere the foot follows its target directly
      const wDamp = smooth(L.start - 0.08, L.start, L.lf + want);
      this.ext[L.li] = want + (this.ext[L.li] - want) * wDamp;
      if (this.ext[L.li] > want) { this.ext[L.li] = want; this.extV[L.li] = Math.min(this.extV[L.li], 0); }
      const dk = L.lf + this.ext[L.li];
      const ds = dk > L.start && L.band > 1e-6 ? L.start + L.band * (1 - Math.exp(-(dk - L.start) / L.band)) : dk;
      const d = M.clamp(ds, Math.abs(a - b) + 1e-4, a + b - 1e-4);
      // knee side: the NN knee's offset from its own hip-ankle line (biased by the rig pole so a straight leg
      // keeps its side), carried by the same rotation that takes the NN leg line onto the new one
      const dnn = M.safeNormal(M.sub(L.A, [pose.P[l.start][0], pose.P[l.start][1], pose.P[l.start][2]]), dir);
      const k = M.sub(Knn, H), pole = M.tr(l.poles[0], R[l.start]);
      let pn = M.add(M.sub(k, M.scale(dnn, M.dot(k, dnn))), M.scale(pole, 0.02));
      pn = M.sub(pn, M.scale(dnn, M.dot(pn, dnn)));
      let p = M.tr(pn, swingMatrix(dnn, dir));
      p = M.safeNormal(M.sub(p, M.scale(dir, M.dot(p, dir))), M.stablePerpendicular(dir));
      const ca = M.clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1), sa = Math.sqrt(1 - ca * ca);
      const K = M.add(H, M.add(M.scale(dir, a * ca), M.scale(p, a * sa)));
      const ankle = M.add(H, M.scale(dir, d));
      // thigh: swing the NN thigh onto the new knee direction
      const u0 = M.safeNormal(M.sub(Knn, H)), u1 = M.safeNormal(M.sub(K, H));
      const sw = swingMatrix(u0, u1);
      R[l.start] = M.mul(R[l.start], sw);
      P[l.mid] = K;
      R[l.mid] = M.calfRotationFromHinge(rig.offsets[l.mid], rig.offsets[l.end], l.poles[0], l.poles[1], R[l.start], M.sub(ankle, K));
      P[l.end] = ankle; R[l.end] = L.Rf;
      P[l.toe] = M.add(ankle, M.tr(l.toeOffset, L.Rf));
      R[l.toe] = M.mul(M.axisAngleMatrix(l.toeAxis, M.clamp(toe[L.li], -1, 1) * rig.toeAlpha), L.Rf);
      info.legs.push({ clear: L.clear, w: L.w, normal: L.n, reach: d0 - d, target: L.T, support: L.support, dbg: [d0, L.lf, want, this.ext[L.li], ds, L.T[1], L.A[1], this.follow[L.li], L.w, H[1]] });
    }
    // toes: a toe tip that would go into the ground bends up at the toe joint until it touches it (closed form)
    for (const L of legs) {
      const l = L.l, ball = P[l.toe], k = M.safeNormal(M.tr(l.toeAxis, R[l.end])), n = L.n;
      let bend = 0;
      for (const c of this.geo[L.li].toeSole.slice(2)) {
        const r = M.tr(c, R[l.toe]), kr = M.dot(k, r), kn = M.dot(k, n);
        const base = M.dot(n, M.sub(ball, L.p0));
        if (base + M.dot(n, r) >= 0) continue;
        // n.(ball + r(t) - p0) = 0 with r(t) the tip turned by t about k:  A cos t + B sin t = D
        const Ac = M.dot(n, r) - kn * kr, Bc = M.dot(n, M.cross(k, r)), D = -base - kn * kr, rr = Math.hypot(Ac, Bc);
        if (rr < 1e-9 || Math.abs(D) > rr) continue;
        const ph = Math.atan2(Bc, Ac), dlt = Math.acos(M.clamp(D / rr, -1, 1));
        const t1 = M.wrapAngle(ph + dlt), t2 = M.wrapAngle(ph - dlt), t = Math.abs(t1) < Math.abs(t2) ? t1 : t2;
        if (Math.abs(t) > Math.abs(bend)) bend = t;
      }
      if (bend) R[l.toe] = M.mul(R[l.toe], M.axisAngleMatrix(k, bend));
      info.legs[L.li].toeBend = bend;
    }
    // what the result stands on: lowest sole corner above the terrain under it
    for (const L of legs) {
      const S = this.sole(L.li, P, R);
      info.legs[L.li].soleGap = Math.min(...S.map((s) => s[1] - height(s[0], s[2])));
    }
    info.pelvis = off; info.pelvisTarget = target; info.hard = hard; info.spring = this.off; info.ry = this.ry - rootY;
    return { P, R, info };
  }
}

// row matrix taking unit a to unit b by the shortest rotation (a . M = b)
function swingMatrix(a, b) {
  const c = M.cross(a, b), d = M.clamp(M.dot(a, b), -1, 1);
  if (d > 0.999999) return M.I3();
  if (d < -0.999999) return M.axisAngleMatrix(M.stablePerpendicular(a), Math.PI);
  return M.axisAngleMatrix(c, Math.atan2(M.len(c), d));
}
