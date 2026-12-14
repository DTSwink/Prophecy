// Same math as the game's NN runtime (ProphecyNNLocomotionManager.cpp, anonymous namespace).
// Matrices are row-major arrays of 9 with ROW-vector convention: world = local · M (the game's TransformRow).
// Quaternions are [x, y, z, w] with Unreal semantics (q.rotate(v) = v · QuatToMatrix(q)).

export const v3 = (x = 0, y = 0, z = 0) => [x, y, z];
export const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const scale = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const len = (a) => Math.sqrt(dot(a, a));
export const lerp3 = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
export const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);

export function safeNormal(v, fallback = [1, 0, 0]) {
  const s = dot(v, v);
  return s > 1e-16 ? scale(v, 1 / Math.sqrt(s)) : fallback;
}
export function stablePerpendicular(axis) {
  const n = safeNormal(axis);
  const ref = Math.abs(n[2]) < 0.8 ? [0, 0, 1] : [1, 0, 0];
  return safeNormal(cross(n, ref), [0, 1, 0]);
}

export const I3 = () => [1, 0, 0, 0, 1, 0, 0, 0, 1];
export const row = (m, r) => [m[r * 3], m[r * 3 + 1], m[r * 3 + 2]];
export const fromRows = (a, b, c) => [a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]];
export function transpose(m) { return [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]]; }
export function mul(a, b) {
  const o = new Array(9);
  for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++)
    o[r * 3 + c] = a[r * 3] * b[c] + a[r * 3 + 1] * b[3 + c] + a[r * 3 + 2] * b[6 + c];
  return o;
}
// TransformRow(v, M) = v · M
export function tr(v, m) {
  return [v[0] * m[0] + v[1] * m[3] + v[2] * m[6], v[0] * m[1] + v[1] * m[4] + v[2] * m[7], v[0] * m[2] + v[1] * m[5] + v[2] * m[8]];
}
export function mirrorY(m) {  // S·M·S, S = diag(1,-1,1)
  return [m[0], -m[1], m[2], -m[3], m[4], -m[5], m[6], -m[7], m[8]];
}
export function yawMatrix(yaw) {
  const c = Math.cos(yaw), s = Math.sin(yaw);
  return [c, 0, s, 0, 1, 0, -s, 0, c];
}
export function rotateAroundAxis(v, axisValue, angle) {
  const a = safeNormal(axisValue), c = Math.cos(angle), s = Math.sin(angle);
  return add(add(scale(v, c), scale(cross(a, v), s)), scale(a, dot(a, v) * (1 - c)));
}
// ProphecyAttackWrist::Constrain (the training WristNeutral): R = the hand's rows (row 0 its X axis); its X axis kept
// within maxBend degrees of elbow -> wrist by the shortest swing of the excess (all rows rotated in place); in-cone
// rotations untouched, axial twist free; antipodes turn about row 1. Returns whether it changed R.
export function wristConstrain(R, elbow, wrist, maxBend = 55) {
  const d = sub(wrist, elbow), L = len(d);
  if (L <= 1e-8) return false;
  const dir = scale(d, 1 / L), x = R[0];
  const c = Math.max(-1, Math.min(1, dot(x, dir))), cr = cross(x, dir), s = len(cr);
  const excess = Math.atan2(s, c) - maxBend * Math.PI / 180;
  if (excess <= 1e-7) return false;
  const axis = s > 1e-8 ? scale(cr, 1 / s) : R[1];
  for (let i = 0; i < 3; i++) R[i] = rotateAroundAxis(R[i], axis, excess);
  return true;
}
// the same on a pose { P, R } (lab matrices, rows = the bone's axes): the left hand against lowerarm_l -> hand_l
export function clampLeftWrist(pose, names, maxBend) {
  const h = names.indexOf('hand_l'), e = names.indexOf('lowerarm_l'); if (h < 0 || e < 0) return pose;
  const m = pose.R[h], rr = [[m[0], m[1], m[2]], [m[3], m[4], m[5]], [m[6], m[7], m[8]]];
  if (!wristConstrain(rr, pose.P[e], pose.P[h], maxBend)) return pose;
  const R = pose.R.slice(); R[h] = [...rr[0], ...rr[1], ...rr[2]];
  return { ...pose, R };
}
export function axisAngleMatrix(axis, angle) {
  return fromRows(rotateAroundAxis([1, 0, 0], axis, angle), rotateAroundAxis([0, 1, 0], axis, angle), rotateAroundAxis([0, 0, 1], axis, angle));
}

export function matrixFromRot6(s, o = 0) {
  let first = [s[o], s[o + 1], s[o + 2]];
  let second = [s[o + 3], s[o + 4], s[o + 5]];
  first = dot(first, first) <= 1e-16 ? [1, 0, 0] : safeNormal(first);
  second = sub(second, scale(first, dot(first, second)));
  if (dot(second, second) <= 1e-16) {
    let k = 0;
    if (Math.abs(first[1]) < Math.abs(first[k])) k = 1;
    if (Math.abs(first[2]) < Math.abs(first[k])) k = 2;
    const f = [0, 0, 0]; f[k] = 1;
    second = sub(f, scale(first, dot(first, f)));
  }
  second = safeNormal(second, stablePerpendicular(first));
  return fromRows(first, second, cross(first, second));
}
export function writeRot6(m, s, o = 0) {
  s[o] = m[0]; s[o + 1] = m[1]; s[o + 2] = m[2];
  s[o + 3] = m[3]; s[o + 4] = m[4]; s[o + 5] = m[5];
}
export const readV3 = (s, o) => [s[o], s[o + 1], s[o + 2]];
export function writeV3(s, o, v) { s[o] = v[0]; s[o + 1] = v[1]; s[o + 2] = v[2]; }

export function rotationVectorBetween(from, to) {
  const r = mul(to, transpose(from));
  const vee = [r[5] - r[7], r[6] - r[2], r[1] - r[3]];
  const n = len(vee);
  const c = clamp((r[0] + r[4] + r[8] - 1) * 0.5, -1, 1);
  const angle = Math.atan2(n * 0.5, c);
  return scale(vee, n > 1e-7 ? angle / Math.max(n, 1e-7) : 0.5);
}

export function calfRotationFromHinge(localThighAxis, localCalfAxis, localThighPole, localCalfPole, thighRot, kneeToFoot) {
  const localMain = safeNormal(localCalfAxis);
  const localHinge = safeNormal(cross(localMain, localCalfPole), stablePerpendicular(localMain));
  const thighMain = safeNormal(localThighAxis);
  const worldHinge = tr(safeNormal(cross(thighMain, localThighPole), stablePerpendicular(thighMain)), thighRot);
  const worldMain = safeNormal(kneeToFoot, tr(localMain, thighRot));
  const sideRaw = cross(worldHinge, worldMain);
  let side;
  if (dot(sideRaw, sideRaw) > 1e-12) side = safeNormal(sideRaw);
  else side = safeNormal(cross(tr(thighMain, thighRot), worldMain), stablePerpendicular(worldMain));
  const normal = safeNormal(cross(worldMain, side));
  side = safeNormal(cross(normal, worldMain));
  const localSide = safeNormal(cross(localHinge, localMain));
  const localBasis = fromRows(localMain, localSide, safeNormal(cross(localMain, localSide)));
  return mul(transpose(localBasis), fromRows(worldMain, side, normal));
}

// ---- quaternions (Unreal FQuat)
export function quatNormalize(q) {
  const n = Math.hypot(q[0], q[1], q[2], q[3]);
  return n > 1e-8 ? [q[0] / n, q[1] / n, q[2] / n, q[3] / n] : [0, 0, 0, 1];
}
export function matrixToQuat(m) {  // FQuat(FMatrix) then GetNormalized
  const M = (r, c) => m[r * 3 + c];
  const t = M(0, 0) + M(1, 1) + M(2, 2);
  let q;
  if (t > 0) {
    const invS = 1 / Math.sqrt(t + 1), s = 0.5 * invS;
    q = [(M(1, 2) - M(2, 1)) * s, (M(2, 0) - M(0, 2)) * s, (M(0, 1) - M(1, 0)) * s, 0.5 / invS];
  } else {
    let i = 0;
    if (M(1, 1) > M(0, 0)) i = 1;
    if (M(2, 2) > M(i, i)) i = 2;
    const nxt = [1, 2, 0], j = nxt[i], k = nxt[j];
    const invS = 1 / Math.sqrt(M(i, i) - M(j, j) - M(k, k) + 1), s = 0.5 * invS;
    q = [0, 0, 0, 0];
    q[i] = 0.5 / invS; q[3] = (M(j, k) - M(k, j)) * s; q[j] = (M(i, j) + M(j, i)) * s; q[k] = (M(i, k) + M(k, i)) * s;
  }
  return quatNormalize(q);
}
export function quatToMatrix(q0) {
  const [x, y, z, w] = quatNormalize(q0);
  const x2 = x + x, y2 = y + y, z2 = z + z;
  const xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2, wx = w * x2, wy = w * y2, wz = w * z2;
  return [1 - (yy + zz), xy + wz, xz - wy, xy - wz, 1 - (xx + zz), yz + wx, xz + wy, yz - wx, 1 - (xx + yy)];
}
export function quatMul(a, b) {  // a * b: rotate by b, then by a
  return [
    a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
    a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
    a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
  ];
}
export function quatRotate(q, v) {
  const u = [q[0], q[1], q[2]], t = scale(cross(u, v), 2);
  return add(add(v, scale(t, q[3])), cross(u, t));
}
export function quatSlerp(a, b, t) {
  let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
  const s = d < 0 ? -1 : 1; d = Math.abs(d);
  if (d > 0.9999) return quatNormalize([0, 1, 2, 3].map((i) => a[i] + (s * b[i] - a[i]) * t));
  const o = Math.acos(d), so = Math.sin(o), k0 = Math.sin((1 - t) * o) / so, k1 = s * Math.sin(t * o) / so;
  return [0, 1, 2, 3].map((i) => a[i] * k0 + b[i] * k1);
}

export function wrapAngle(a) { return Math.atan2(Math.sin(a), Math.cos(a)); }
