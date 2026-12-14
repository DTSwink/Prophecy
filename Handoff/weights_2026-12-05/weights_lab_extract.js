// Extract of Labs/DialogueLab/app.js (v80, Nov 10 2026), lines 143-424: every skin-weight fix the Dialogue Lab applies at load.
// three.js r170. Bind space = glTF space of data/boss.glb: metres, +Y up, the character faces +Z, +X = character left.
// Reference copy only: the live code is in app.js (search the same function names).

// ---------- neck skin weights (Nov 7): the fitted Boss head mesh is 100 % 'head' from mid-neck up (the MetaHuman neck
// joints were collapsed onto 'head' in the UEFN fit), so the whole upper neck moved rigidly with the skull and a turned
// / lifted head showed a hard edge where the weights jump (~5 cm above neck_01). Re-spread them along the chain:
// neck_01 -> neck_02 -> head by height along the neck, only on the neck tube (not the jaw / chin), blended out softly.
// Runs once on the shared geometry (all characters). The Unreal asset needs the same fix in its source FBX.
function fixNeckWeights(C) {
  let H = null; C.root.traverse((o) => { if (o.isSkinnedMesh && C.head.includes(o.material)) H = o; });
  if (!H || H.geometry.userData.neckFixed) return null;
  C.root.updateMatrixWorld(true);
  const B = H.skeleton.bones, ix = (n) => B.findIndex((b) => b.name === n);
  const i1 = ix('neck_01'), i2 = ix('neck_02'), i3 = ix('head'); if (i1 < 0 || i2 < 0 || i3 < 0) return null;
  const P1 = B[i1].getWorldPosition(new THREE.Vector3()), P2 = B[i2].getWorldPosition(new THREE.Vector3()), P3 = B[i3].getWorldPosition(new THREE.Vector3());
  const ax = P3.clone().sub(P1).normalize(), Ln = P3.distanceTo(P1), u2 = P2.clone().sub(P1).dot(ax) / Ln;
  const nodes = [[u2 / 2, i1], [(u2 + 1) / 2, i2], [1.05, i3]];   // segment middles: 100 % that bone
  const g = H.geometry, P = g.attributes.position, SI = g.attributes.skinIndex, SW = g.attributes.skinWeight, v = new THREE.Vector3();
  const sstep = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  let changed = 0;
  for (let i = 0; i < P.count; i++) {
    v.fromBufferAttribute(P, i); H.applyBoneTransform(i, v); v.applyMatrix4(H.matrixWorld);
    const rel = v.clone().sub(P1), u = rel.dot(ax) / Ln, r = rel.clone().addScaledVector(ax, -rel.dot(ax)).length();
    if (u < nodes[0][0] || u > nodes[2][0]) continue;
    const f = sstep(0.078, 0.062, r) * sstep(nodes[0][0], nodes[0][0] + 0.12, u);   // neck tube only, fade in from below
    if (f <= 0.01) continue;
    const tgt = {};
    for (let k = 0; k < 2; k++) { const [ua, ba] = nodes[k], [ub, bb] = nodes[k + 1]; if (u >= ua && u <= ub) { const a = (u - ua) / (ub - ua); tgt[ba] = 1 - a; tgt[bb] = a; } }
    const w = {};
    for (let k = 0; k < 4; k++) { const b = SI.getComponent(i, k), x = SW.getComponent(i, k); if (x > 0) w[b] = (w[b] || 0) + x * (1 - f); }
    for (const [b, x] of Object.entries(tgt)) w[b] = (w[b] || 0) + x * f;
    const top = Object.entries(w).sort((a, b) => b[1] - a[1]).slice(0, 4), sum = top.reduce((a, [, x]) => a + x, 0);
    for (let k = 0; k < 4; k++) { SI.setComponent(i, k, top[k] ? +top[k][0] : 0); SW.setComponent(i, k, top[k] ? top[k][1] / sum : 0); }
    changed++;
  }
  SI.needsUpdate = SW.needsUpdate = true; g.userData.neckFixed = true;
  return changed;
}
// ---------- upper-arm twist distribution (Nov 8): the Boss weights nearly the whole upper arm, shoulder included, to
// upperarm (+ twist_01 at the shoulder), and the poses / clips leave the twist bones at rest, so a twist of the humerus
// (Angry 1 max: ~110 deg) wrings the shoulder skin against the clavicle / chest weights ("candy wrapper", the classic
// linear-blend-skinning artefact; rigs fix it with twist bones that share the twist along the arm).
// Bones: upperarm keeps its swing + TW.a of its twist, twist_01 / twist_02 get TW.b / TW.c (rotated about the arm
// axis), lowerarm gets the rest back so the forearm and hand stay exactly where the pose puts them.
// Weights (once, shared geometry, the asset is untouched): each vertex's upperarm + twist weight is re-spread along
// the arm (shoulder -> upperarm, middle -> twist_01, elbow -> twist_02); clavicle / chest / forearm weights untouched.
// At rest (no twist) every level is identical, so nothing changes there. Layers checkbox "Shoulder twist fix" (A/B).
const TW = { on: true,   // (the saved choice is applied once the settings store exists, see lyArmTw)
  a: 0.12, b: 0.5, c: 0.88, nodes: [0.12, 0.5, 0.92] };
function bindQ(sk, n) { const i = sk.bones.findIndex((b) => b.name === n), q = new THREE.Quaternion(); if (i < 0) return null; sk.boneInverses[i].clone().invert().decompose(new THREE.Vector3(), q, new THREE.Vector3()); return q; }
function bindP(sk, n) { const i = sk.bones.findIndex((b) => b.name === n), v = new THREE.Vector3(); if (i >= 0) sk.boneInverses[i].clone().invert().decompose(v, new THREE.Quaternion(), new THREE.Vector3()); return v; }
function setupArmTwist(C) {   // bones of one character
  let sk = null; C.root.traverse((o) => { if (o.isSkinnedMesh && !sk && o.skeleton.bones.some((b) => b.name === 'upperarm_twist_01_l')) sk = o.skeleton; });
  if (!sk) return; C.armTw = []; C.apre = []; setupForeTwist(C, sk);
  for (const s of ['l', 'r']) {
    const ua = C.bones['upperarm_' + s], la = C.bones['lowerarm_' + s], t1 = C.bones['upperarm_twist_01_' + s], t2 = C.bones['upperarm_twist_02_' + s];
    if (ua && la && t1 && t2) C.armTw.push({ ua, la, t1, t2, rest: bindQ(sk, 'clavicle_' + s).invert().multiply(bindQ(sk, 'upperarm_' + s)), axis: la.position.clone().normalize() });
  }
}
function reweightArm(mesh) {   // one geometry (shared by the characters): returns the vertices changed
  const sk = mesh.skeleton, g = mesh.geometry, P = g.attributes.position, SI = g.attributes.skinIndex, SW = g.attributes.skinWeight, v = new THREE.Vector3(); let changed = 0;
  const ix = (n) => sk.bones.findIndex((b) => b.name === n);
  for (const s of ['l', 'r']) {
    const iu = ix('upperarm_' + s), i1 = ix('upperarm_twist_01_' + s), i2 = ix('upperarm_twist_02_' + s); if (iu < 0 || i1 < 0 || i2 < 0) continue;
    const A = bindP(sk, 'upperarm_' + s), E = bindP(sk, 'lowerarm_' + s), ax = E.clone().sub(A), Ln = ax.length(); ax.normalize();
    const set = new Set([iu, i1, i2]), N = TW.nodes, B3 = [iu, i1, i2];
    for (let i = 0; i < P.count; i++) {
      let S = 0; for (let k = 0; k < 4; k++) if (set.has(SI.getComponent(i, k))) S += SW.getComponent(i, k);
      if (S <= 0) continue;
      v.fromBufferAttribute(P, i).applyMatrix4(mesh.bindMatrix);   // bind-space position (same space as the bone bind matrices)
      const u = v.clone().sub(A).dot(ax) / Ln;
      const tgt = {}; if (u <= N[0]) tgt[iu] = 1; else if (u >= N[2]) tgt[i2] = 1;
      else for (let k = 0; k < 2; k++) if (u >= N[k] && u <= N[k + 1]) { const a = (u - N[k]) / (N[k + 1] - N[k]), sa = a * a * (3 - 2 * a); tgt[B3[k]] = 1 - sa; tgt[B3[k + 1]] = sa; }
      const w = {};
      for (let k = 0; k < 4; k++) { const b = SI.getComponent(i, k), x = SW.getComponent(i, k); if (x > 0 && !set.has(b)) w[b] = (w[b] || 0) + x; }
      for (const [b, x] of Object.entries(tgt)) w[b] = (w[b] || 0) + x * S;
      const top = Object.entries(w).sort((a, b) => b[1] - a[1]).slice(0, 4), sum = top.reduce((a, [, x]) => a + x, 0);
      for (let k = 0; k < 4; k++) { SI.setComponent(i, k, top[k] ? +top[k][0] : 0); SW.setComponent(i, k, top[k] ? top[k][1] / sum : 0); }
      changed++;
    }
  }
  return changed;
}
const _tq = new THREE.Quaternion(), _tw = new THREE.Quaternion();
function armTwist() {   // after every body layer (clips, idle, poses, gestures, fight), before the gaze
  if (!TW.on || !L.body) return;
  for (const id of activeIds()) {
    const C = chars[id]; if (!C.armTw) continue;
    for (const A of C.armTw) {
      _tq.copy(A.rest).invert().multiply(A.ua.quaternion);   // local delta from the bind pose
      const u = A.axis, dp = _tq.x * u.x + _tq.y * u.y + _tq.z * u.z, th = 2 * Math.atan2(dp, _tq.w);   // its twist about the arm axis
      if (Math.abs(th) < 1e-3) continue;
      for (const b of [A.ua, A.la, A.t1, A.t2]) C.apre.push([b, b.quaternion.clone()]);
      A.ua.quaternion.multiply(_tw.setFromAxisAngle(u, -(1 - TW.a) * th));   // the upper arm keeps TW.a of the twist
      A.la.quaternion.premultiply(_tw.setFromAxisAngle(u, (1 - TW.a) * th));   // the forearm gets it back (stays put)
      A.t1.quaternion.premultiply(_tw.setFromAxisAngle(u, (TW.b - TW.a) * th));
      A.t2.quaternion.premultiply(_tw.setFromAxisAngle(u, (TW.c - TW.a) * th));
    }
  }
  scene.updateMatrixWorld(true);
}
// ---------- upper back / nape weight smoothing (Nov 9): seated and slumped, the weights of the upper back jump from
// spine_04 (0.94) to clavicle (0.6) between neighbouring vertices around the shoulder blades, and the nape skin is
// ~85% head right above the neck: these hard steps fold into corners when the spine bends forward / the head looks up.
// Fix: a few rounds of neighbour averaging (on the welded mesh) of the weight SHARES among the torso / neck bones only,
// inside a back-of-torso mask (the nape mask stays behind the neck and below the skull: the jaw / face are not touched);
// each vertex keeps its total torso weight, so the forearm / twist-bone weights (and the twist fix) are untouched; the
// body and head meshes are smoothed as ONE welded surface so they keep meeting at their seam (base of the neck). Layers checkbox "Back / nape smoothing".
const BW = { on: true };
function smoothBack(list) {   // list = [{mesh}] (body + head + ...): smoothed together across the head / body seam
  const NAMES = ['spine_03', 'spine_04', 'spine_05', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r', 'neck_01', 'neck_02', 'head'], K = NAMES.length;
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const maskAt = (p) => {   // upper back + shoulder tops (not the arms, not the chest) | nape (behind the neck, below the skull)
    // (v3, Nov 9: v1/v2 let the back mask reach the front of the neck and the nape mask the skull: the jawline smeared and
    // the occiput deformed when the head looked up. The neck tube is now out of the back mask, the nape stays behind the
    // neck below the head pivot, and nothing above the neck base in front of the nape line is ever touched.)
    const neck = ss(1.35, 1.39, p.y) * (1 - ss(0.075, 0.105, Math.abs(p.x)));   // the neck tube (front, sides and back)
    const back = (1 - ss(0.03, 0.07, p.z)) * ss(1.1, 1.15, p.y) * (1 - ss(1.44, 1.48, p.y)) * (1 - ss(0.22, 0.27, Math.abs(p.x))) * (1 - neck);
    const nape = BW.napeDiff * (1 - ss(-0.035, -0.015, p.z)) * ss(1.38, 1.41, p.y) * (1 - ss(BW.mTop[0], BW.mTop[1], p.y)) * (1 - ss(0.06, 0.09, Math.abs(p.x)));
    const keep = ss(1.44, 1.47, p.y) * ss(-0.03, -0.01, p.z);   // above the neck base and not behind the nape line: never
    return Math.max(back, nape) * (1 - keep); };
  const v = new THREE.Vector3(), wm = new Map(), M = [];
  let N = 0; for (const G of list) { const P = G.mesh.geometry.attributes.position; G.off = N; N += P.count; }
  const rep = new Int32Array(N), pos = [];
  for (const G of list) { const P = G.mesh.geometry.attributes.position;
    for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(G.mesh.bindMatrix); const k = Math.round(v.x * 4000) + ',' + Math.round(v.y * 4000) + ',' + Math.round(v.z * 4000);
      if (!wm.has(k)) { wm.set(k, G.off + i); pos[G.off + i] = v.clone(); } rep[G.off + i] = wm.get(k); } }
  const nb = new Map();
  for (const G of list) { const ix = G.mesh.geometry.index.array;
    for (let t = 0; t < ix.length; t += 3) for (let e = 0; e < 3; e++) { const a = rep[G.off + ix[t + e]], b = rep[G.off + ix[t + (e + 1) % 3]]; if (a === b) continue;
      (nb.get(a) || nb.set(a, new Set()).get(a)).add(b); (nb.get(b) || nb.set(b, new Set()).get(b)).add(a); } }
  // shares per welded vertex (taken from its first copy; copies of a welded vertex carry the same weights)
  const S = new Float32Array(N), D = new Float32Array(N * K), mask = new Float32Array(N), done = new Uint8Array(N);
  for (const G of list) { const sk = G.mesh.skeleton, a = G.mesh.geometry.attributes, toK = sk.bones.map((b) => NAMES.indexOf(b.name));
    G.toK = toK; G.fromK = NAMES.map((n) => sk.bones.findIndex((b) => b.name === n));
    for (let i = 0; i < a.position.count; i++) { const r = rep[G.off + i]; if (done[r]) continue; done[r] = 1; mask[r] = maskAt(pos[r]);
      for (let k = 0; k < 4; k++) { const kk = toK[a.skinIndex.getComponent(i, k)], w = a.skinWeight.getComponent(i, k); if (kk >= 0) { S[r] += w; D[r * K + kk] += w; } }
      if (S[r] > 0) for (let k = 0; k < K; k++) D[r * K + k] /= S[r]; } }
  const D0 = D.slice(), HK0 = NAMES.indexOf('head'), rigid = (r) => D0[r * K + HK0] >= 0.999;   // 100% head in the original rig
  if (BW.guard) for (let r = 0; r < N; r++) if (rigid(r)) mask[r] = 0;
  // nape: first a height gradient (Nov 9, user: the neck base bulged when the head looked up seated): diffusion alone
  // leaked head weight down to the neck base, so the base swung back with the skull. Behind the neck only (fades out
  // toward the sides).
  if (BW.nape) { const sk0 = list[0].mesh.skeleton, py = (n) => bindP(sk0, n).y;
    const y1 = py('neck_01'), y2 = py('neck_02'), y3 = py('head'); BW.skullY = y3;   // the skull (above the head pivot) stays 100% head
    // Nov 9 (v4): vertices the original rig keeps 100% on the head (the skull, down to its lowest row at y 1.516) are never
    // re-graded nor diffused (BW.guard): v3 let 11 of them lose head weight, and the bottom of the skull cut in when he looked up.
    const nodes = BW.napeNodes.map(([dy, n]) => [y1 + dy, NAMES.indexOf(n)]);
    for (let r = 0; r < N; r++) {
      if (!done[r] || S[r] <= 0) continue; const p = pos[r];
      const g = (BW.guard && rigid(r)) ? 0 : (1 - ss(-0.035, -0.015, p.z)) * ss(y1 - 0.05, y1 - 0.02, p.y) * (1 - ss(BW.gTop[0], BW.gTop[1], p.y)) * (1 - ss(BW.napeX[0], BW.napeX[1], Math.abs(p.x)));
      if (g <= 0) continue;
      const tg = new Float32Array(K);
      if (p.y <= nodes[0][0]) tg[nodes[0][1]] = 1; else if (p.y >= nodes[nodes.length - 1][0]) tg[nodes[nodes.length - 1][1]] = 1;
      else for (let k = 0; k + 1 < nodes.length; k++) if (p.y >= nodes[k][0] && p.y <= nodes[k + 1][0]) { const a = ss(nodes[k][0], nodes[k + 1][0], p.y); tg[nodes[k][1]] += 1 - a; tg[nodes[k + 1][1]] += a; break; }
      for (let k = 0; k < K; k++) D[r * K + k] = (1 - g) * D[r * K + k] + g * tg[k];
      mask[r] = Math.max(mask[r], g);
    } }
  const D2 = new Float32Array(N * K), acc = new Float32Array(K);
  for (let it = 0; it < BW.iters; it++) {
    D2.set(D);
    for (const [i, ns] of nb) { const f = mask[i] * BW.lambda; if (f <= 0 || S[i] <= 0) continue;
      let c = 0; acc.fill(0); for (const j of ns) if (S[j] > 0.02) { c++; for (let k = 0; k < K; k++) acc[k] += D[j * K + k]; }
      if (c) for (let k = 0; k < K; k++) D2[i * K + k] = (1 - f) * D[i * K + k] + f * acc[k] / c; }
    D.set(D2);
  }
  if (BW.ramp) for (let r = 0; r < N; r++) { if (mask[r] <= 0) continue; const p = pos[r];
    const t = ss(BW.ramp[0], BW.ramp[1], p.y) * (1 - ss(-0.02, 0.0, p.z));   // behind the neck, toward the skull: the original weights
    if (t > 0) for (let k = 0; k < K; k++) D[r * K + k] = (1 - t) * D[r * K + k] + t * D0[r * K + k]; }
  let changed = 0;
  for (const G of list) { const a = G.mesh.geometry.attributes, SI = a.skinIndex, SW = a.skinWeight;
    for (let i = 0; i < a.position.count; i++) { const r = rep[G.off + i]; if (mask[r] <= 0 || S[r] <= 0) continue;
      const w = {};
      for (let k = 0; k < 4; k++) { const b = SI.getComponent(i, k), x = SW.getComponent(i, k); if (x > 0 && G.toK[b] < 0) w[b] = (w[b] || 0) + x; }
      for (let k = 0; k < K; k++) if (D[r * K + k] > 1e-4 && G.fromK[k] >= 0) w[G.fromK[k]] = (w[G.fromK[k]] || 0) + D[r * K + k] * S[r];
      const top = Object.entries(w).sort((x, y) => y[1] - x[1]).slice(0, 4), sum = top.reduce((x, [, y]) => x + y, 0);
      for (let k = 0; k < 4; k++) { SI.setComponent(i, k, top[k] ? +top[k][0] : 0); SW.setComponent(i, k, top[k] ? top[k][1] / sum : 0); }
      changed++; } }
  return changed;
}
// Nov 9 05:40, user: the neck stays as it was before any fix (the nape versions v2 -> v4 all traded one artifact for another
// seated looking up); only the upper back is smoothed. BW.nape = true brings the v3 nape back (with the skull guard).
BW.nape = false; BW.iters = 16; BW.lambda = 0.5; BW.skullY = 1.52; BW.napeDiff = 0; BW.napeX = [0.045, 0.08]; BW.guard = true; BW.ramp = null;
BW.mTop = [1.50, 1.52]; BW.gTop = [1.50, 1.52];   // nape mask / gradient fade out under the skull
BW.napeNodes = [[-0.03, 'spine_05'], [0.022, 'neck_01'], [0.07, 'neck_02'], [0.091, 'head']];   // heights above the neck_01 pivot (1.424): the v3 gradient
// ---------- nape spike softening (Nov 9, user's slider "Nape spike"): seated looking up, the row of nape vertices ~7 cm
// under the skull (84% neck_01) stays behind while the rows above fold away with the head -> a pointed tent behind the neck.
// The slider hands a share of that row's weights one bone up the neck chain (spine_05 -> neck_01 -> neck_02 -> head), fading
// out to the rows above / below and toward the sides, so it tucks in with the rows above. 0 = the original weights.
// Vertices that are 100% head (the skull) are never touched; the jaw / front of the neck are outside the band.
const NSOFT = { s: 0, y: [1.425, 1.445, 1.46, 1.48], x: [0.03, 0.065] };
function softenNape(G) {
  const sk = G.mesh.skeleton, CH = ['spine_05', 'neck_01', 'neck_02', 'head'].map((n) => sk.bones.findIndex((b) => b.name === n));
  if (CH.some((i) => i < 0) || NSOFT.s <= 0) return 0;
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const P = G.a.position, SI = G.a.skinIndex, SW = G.a.skinWeight, v = new THREE.Vector3(); let n = 0;
  for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(G.mesh.bindMatrix);
    if (v.z > -0.01 || v.y < NSOFT.y[0] || v.y > NSOFT.y[3] || Math.abs(v.x) > NSOFT.x[1]) continue;
    const f = NSOFT.s * (1 - ss(-0.03, -0.01, v.z)) * ss(NSOFT.y[0], NSOFT.y[1], v.y) * (1 - ss(NSOFT.y[2], NSOFT.y[3], v.y)) * (1 - ss(NSOFT.x[0], NSOFT.x[1], Math.abs(v.x)));
    if (f <= 1e-4) continue;
    const w = new Map(); for (let k = 0; k < 4; k++) { const b = SI.getComponent(i, k), x = SW.getComponent(i, k); if (x > 0) w.set(b, (w.get(b) || 0) + x); }
    if ((w.get(CH[3]) || 0) >= 0.999) continue;   // skull: never
    const c = CH.map((b) => w.get(b) || 0); if (c[0] + c[1] + c[2] < 1e-4) continue;
    const nc = [(1 - f) * c[0], (1 - f) * c[1] + f * c[0], (1 - f) * c[2] + f * c[1], c[3] + f * c[2]];   // share f moves one bone up
    CH.forEach((b, r) => { if (nc[r] > 1e-6) w.set(b, nc[r]); else w.delete(b); });
    const top = [...w.entries()].sort((p, q) => q[1] - p[1]).slice(0, 4), sum = top.reduce((a, [, x]) => a + x, 0);
    for (let k = 0; k < 4; k++) { SI.setComponent(i, k, top[k] ? top[k][0] : 0); SW.setComponent(i, k, top[k] ? top[k][1] / sum : 0); }
    n++; }
  return n;
}
// weight fixes are rebuilt from the original weights each time a checkbox changes: original -> arm twist -> back / nape
// ---------- wrist twist fix (Nov 9, user: Angry 7's palm-up hand pinches at the wrist, "looks totally broken"): the pose
// turns the hand ~150 deg about the forearm, but the forearm skin is ~93% lowerarm (the two forearm twist bones carry
// 5-15%) and the wrist jumps to 100% hand within ~2 cm: the whole turn folds in that ring (candy wrapper). Same cure as the
// shoulder: the hand's turn about the forearm is shared along the forearm (lowerarm_twist_02 gets WT.b of it, twist_01
// WT.c; the hand keeps its exact orientation) and the forearm skin is re-spread along the forearm (elbow -> lowerarm,
// middle -> twist_02, wrist -> twist_01; the hand's own weight untouched). Layers checkbox "Wrist twist fix".
const WT = { on: true, b: 0.35, c: 0.7, nodes: [0.12, 0.45, 0.85] };
function reweightFore(mesh) {
  const sk = mesh.skeleton, g = mesh.geometry, P = g.attributes.position, SI = g.attributes.skinIndex, SW = g.attributes.skinWeight, v = new THREE.Vector3(); let changed = 0;
  const ix = (n) => sk.bones.findIndex((b) => b.name === n);
  for (const s of ['l', 'r']) {
    const il = ix('lowerarm_' + s), i2 = ix('lowerarm_twist_02_' + s), i1 = ix('lowerarm_twist_01_' + s); if (il < 0 || i1 < 0 || i2 < 0) continue;
    const E = bindP(sk, 'lowerarm_' + s), W = bindP(sk, 'hand_' + s), ax = W.clone().sub(E), Ln = ax.length(); ax.normalize();
    const set = new Set([il, i2, i1]), N = WT.nodes, B3 = [il, i2, i1];
    for (let i = 0; i < P.count; i++) {
      let S = 0; for (let k = 0; k < 4; k++) if (set.has(SI.getComponent(i, k))) S += SW.getComponent(i, k);
      if (S <= 0) continue;
      v.fromBufferAttribute(P, i).applyMatrix4(mesh.bindMatrix);
      const u = v.clone().sub(E).dot(ax) / Ln;
      const tgt = {}; if (u <= N[0]) tgt[il] = 1; else if (u >= N[2]) tgt[i1] = 1;
      else for (let k = 0; k < 2; k++) if (u >= N[k] && u <= N[k + 1]) { const a = (u - N[k]) / (N[k + 1] - N[k]), sa = a * a * (3 - 2 * a); tgt[B3[k]] = 1 - sa; tgt[B3[k + 1]] = sa; }
      const w = {};
      for (let k = 0; k < 4; k++) { const b = SI.getComponent(i, k), x = SW.getComponent(i, k); if (x > 0 && !set.has(b)) w[b] = (w[b] || 0) + x; }
      for (const [b, x] of Object.entries(tgt)) w[b] = (w[b] || 0) + x * S;
      const top = Object.entries(w).sort((a, b) => b[1] - a[1]).slice(0, 4), sum = top.reduce((a, [, x]) => a + x, 0);
      for (let k = 0; k < 4; k++) { SI.setComponent(i, k, top[k] ? +top[k][0] : 0); SW.setComponent(i, k, top[k] ? top[k][1] / sum : 0); }
      changed++;
    }
  }
  return changed;
}
function setupForeTwist(C, sk) {
  C.foreTw = [];
  for (const s of ['l', 'r']) {
    const la = C.bones['lowerarm_' + s], t2 = C.bones['lowerarm_twist_02_' + s], t1 = C.bones['lowerarm_twist_01_' + s], h = C.bones['hand_' + s];
    if (!la || !t1 || !t2 || !h) continue;
    const laB = bindQ(sk, 'lowerarm_' + s).invert(), rl = (n) => laB.clone().multiply(bindQ(sk, n));   // rest local (all three are children of lowerarm)
    C.foreTw.push({ t1, t2, h, axis: h.position.clone().normalize(), rH: rl('hand_' + s), r1: rl('lowerarm_twist_01_' + s), r2: rl('lowerarm_twist_02_' + s) });
  }
}
const _fd = new THREE.Quaternion(), _fa = new THREE.Vector3(), _fr = new THREE.Quaternion();
const twistOf = (q, rest, axis) => { _fd.copy(rest).invert().multiply(q); _fa.copy(axis).applyQuaternion(_fr.copy(rest).invert());   // about axis (parent frame)
  return [2 * Math.atan2(_fd.x * _fa.x + _fd.y * _fa.y + _fd.z * _fa.z, _fd.w), _fa.clone()]; };
function foreTwist() {   // after the arm twist fix, before the gaze
  if (!WT.on || !L.body) return;
  for (const id of activeIds()) {
    const C = chars[id]; if (!C.foreTw) continue;
    for (const A of C.foreTw) {
      let [th] = twistOf(A.h.quaternion, A.rH, A.axis); th = Math.atan2(Math.sin(th), Math.cos(th));
      for (const [b, r, f] of [[A.t2, A.r2, WT.b], [A.t1, A.r1, WT.c]]) {
        const [cur, aL] = twistOf(b.quaternion, r, A.axis), d = f * th - Math.atan2(Math.sin(cur), Math.cos(cur));
        if (Math.abs(d) < 1e-4) continue;
        C.apre.push([b, b.quaternion.clone()]); b.quaternion.multiply(_fr.setFromAxisAngle(aL.normalize(), d));   // in its own frame
      }
    }
  }
  scene.updateMatrixWorld(true);
}
let ARMTW = 0, BACKW = 0; TW.geo = [];
{ const seen = new Set();
  for (const id in chars) { setupArmTwist(chars[id]);
    chars[id].root.traverse((o) => { if (!o.isSkinnedMesh || seen.has(o.geometry.uuid) || !o.skeleton.bones.some((x) => x.name === 'upperarm_twist_01_l')) return; seen.add(o.geometry.uuid);
      const a = o.geometry.attributes; TW.geo.push({ mesh: o, a, isHead: chars[id].head.includes(o.material), SI0: a.skinIndex.array.slice(), SW0: a.skinWeight.array.slice() }); }); }
  TW.rebuild = () => { ARMTW = BACKW = 0;
    for (const G of TW.geo) { G.a.skinIndex.array.set(G.SI0); G.a.skinWeight.array.set(G.SW0);
      if (TW.on) ARMTW += reweightArm(G.mesh); if (WT.on) reweightFore(G.mesh); }
    if (BW.on) BACKW = smoothBack(TW.geo.filter((G) => G.a.position.count > 500));   // body + head (not eyes, teeth, lashes)
    for (const G of TW.geo) if (G.a.position.count > 500) softenNape(G);
    for (const G of TW.geo) G.a.skinIndex.needsUpdate = G.a.skinWeight.needsUpdate = true; };
  TW.apply = (on) => { TW.on = on; TW.rebuild(); }; WT.apply = (on) => { WT.on = on; TW.rebuild(); }; BW.apply = (on) => { BW.on = on; TW.rebuild(); }; BW.set = (k, v) => { BW[k] = v; TW.rebuild(); };
  TW.rebuild(); }
console.log('weight fixes: arm twist', ARMTW, 'vertices, back / nape', BACKW);
const NECKFIX = /neckfix=1/.test(location.search) ? fixNeckWeights(chars.S1) : 0;   // REVERTED (Nov 7): it softened the jawline; original weights by default
console.log('neck weights re-spread on', NECKFIX, 'vertices');
