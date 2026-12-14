// lab/robotics: hits on the character, for the switch to the physical robot. The character's colliders are the
// physics asset shapes the Colliders display draws (contract.body_shapes), feet excluded; the bar (js/cylinder.js) and
// thrown cubes (cubeHit) are tested against them on a pose (25 bones, lab world, row matrices).
import * as M from './math.js';

// the character's colliders for the hit tests (Cylinder.hit, cubeHit): the physics asset shapes of contract.body_shapes as the Colliders display
// places them (js/app.js), minus the feet (a foot touching the bar is not a hit)
export function limbShapes(contract, names) {
  const out = [];
  for (const [name, shapes] of Object.entries(contract.body_shapes)) {
    const bone = names.indexOf(name);
    if (bone < 0 || name.startsWith('foot_') || name.startsWith('ball_')) continue;
    for (const s of shapes) {
      const base = { bone, name, kind: s.kind, rs: M.mirrorY(M.quatToMatrix(s.quat)), p: [s.pos[0] / 100, -s.pos[1] / 100, s.pos[2] / 100] };
      if (s.kind === 'capsule') out.push({ ...base, r: s.radius_cm / 100, half: s.cylinder_length_cm / 200 });
      else if (s.kind === 'box') out.push({ ...base, half: s.half_extent_cm.map((v) => v / 100) });
      else out.push({ ...base, kind: 'capsule', r: s.radius_cm / 100, half: 0 });
    }
  }
  return out;
}
// closest distance between a capsule's axis segment and the bar's (s: along the bar)
export function capsuleSegment(w, ctr, e, L) {
  const a = M.row(w.R, 2), h = w.sh.half, P0 = M.sub(w.C, M.scale(a, h)), u = M.scale(a, 2 * h), Q0 = M.sub(ctr, M.scale(e, L)), v = M.scale(e, 2 * L);
  const r = M.sub(P0, Q0), A = M.dot(u, u), E = M.dot(v, v), F = M.dot(v, r);
  let sp, tq;
  if (A < 1e-12) { sp = 0; tq = M.clamp(F / E, 0, 1); } else {
    const C = M.dot(u, r), B = M.dot(u, v), den = A * E - B * B;
    sp = den > 1e-12 ? M.clamp((B * F - C * E) / den, 0, 1) : 0;
    tq = (B * sp + F) / E;
    if (tq < 0) { tq = 0; sp = M.clamp(-C / A, 0, 1); } else if (tq > 1) { tq = 1; sp = M.clamp((B - C) / A, 0, 1); }
  }
  const p = M.add(P0, M.scale(u, sp)), q = M.add(Q0, M.scale(v, tq));
  return { dist: M.len(M.sub(p, q)), s: -L + 2 * L * tq };
}
// closest distance between a box and the bar's axis segment (alternating projections; convex, converges in a few)
export function boxSegment(w, ctr, e, L) {
  let t = M.clamp(M.dot(M.sub(w.C, ctr), e), -L, L), q = null;
  for (let i = 0; i < 6; i++) {
    const p = M.add(ctr, M.scale(e, t)), d = M.sub(p, w.C);
    q = w.C; for (let k = 0; k < 3; k++) { const ax = M.row(w.R, k); q = M.add(q, M.scale(ax, M.clamp(M.dot(d, ax), -w.sh.half[k], w.sh.half[k]))); }
    t = M.clamp(M.dot(M.sub(q, ctr), e), -L, L);
  }
  return { dist: M.len(M.sub(M.add(ctr, M.scale(e, t)), q)), s: t };
}

// A thrown cube's path from p0 to p1 this frame (lab, centre; q its rotation x, y, z, w; edge size) against the
// colliders, sampled every 4 cm (a 20 m/s cube moves 33 cm per frame at 60 fps): the first contact { bone, name, t
// (0..1 along the path) } or null. Hand boxes count as capsules along their long axis (within a few mm here).
export function cubeHit(pose, shapes, p0, p1, q, size, margin = 0.01) {
  const n = Math.max(1, Math.ceil(M.len(M.sub(p1, p0)) / 0.04)), h = size / 2, R = M.quatToMatrix(q);
  const W = shapes.map((sh) => {
    const Rs = M.mul(sh.rs, pose.R[sh.bone]), C = M.add(pose.P[sh.bone], M.tr(sh.p, pose.R[sh.bone]));
    if (sh.kind !== 'box') return { sh, C, axis: M.row(Rs, 2), half: sh.half, r: sh.r };
    const k = sh.half.indexOf(Math.max(...sh.half)), rest = sh.half.filter((x, i) => i !== k);
    return { sh, C, axis: M.row(Rs, k), half: sh.half[k] - Math.min(...rest), r: Math.max(...rest) };
  });
  for (let k = 0; k <= n; k++) {
    const c = M.lerp3(p0, p1, k / n), box = { C: c, R, sh: { half: [h, h, h] } };
    for (const w of W) {
      if (M.len(M.sub(w.C, c)) > w.half + w.r + h * 1.75 + margin) continue;
      if (boxSegment(box, w.C, w.axis, w.half).dist < w.r + margin) return { bone: w.sh.bone, name: w.sh.name, t: k / n };
    }
  }
  return null;
}
