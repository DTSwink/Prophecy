// lab/robotics: draws the physical robot (js/robot.js) from body states in the training frame: its 23 primitives,
// placed through W (training Z up -> lab Y up, a reflection: three.js flips the face winding for it).
import { Q, W } from './robot.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

export class RobotView {
  constructor(THREE, scene, rig, capsuleGeometry) {
    this.rig = rig;
    // colour = the checkpoint driving it: red Get Up, purple loco; left a shade lighter, right a shade darker
    this.colors = { getup: new THREE.Color(0xc8413b), loco: new THREE.Color(0x8b4fc8) };
    this.shade = (name) => name.startsWith('left') ? 1.18 : name.startsWith('right') ? 0.82 : 1;
    this.mats = []; this.ctl = null;
    this.meshes = [];
    rig.bodies.forEach((b, i) => {
      const mat = new THREE.MeshLambertMaterial({ color: 0xc8413b }); this.mats.push({ mat, shade: this.shade(b.name) });
      for (let s = b.shapes[0]; s < b.shapes[1]; s++) {
        const sh = rig.shapes[s];
        // Jolt capsules lie along local Y and the fixture turns them by +90 about X: the same as a Z capsule turned by sh.q
        const geo = sh.kind === 'capsule' ? capsuleGeometry(sh.size[0], sh.size[1]) : sh.kind === 'box'
          ? new THREE.BoxGeometry(2 * sh.size[0], 2 * sh.size[1], 2 * sh.size[2]) : new THREE.SphereGeometry(sh.size[0], 16, 12);
        const mesh = new THREE.Mesh(geo, mat);
        mesh.castShadow = true; mesh.receiveShadow = true; mesh.matrixAutoUpdate = false; mesh.visible = false; scene.add(mesh);
        this.meshes.push({ mesh, body: i, p: sh.p, q: sh.q });
      }
    });
  }
  hide() { for (const m of this.meshes) m.mesh.visible = false; }
  setController(ctl) {
    if (ctl === this.ctl) return;
    this.ctl = ctl; const c = this.colors[ctl] || this.colors.getup;
    for (const m of this.mats) m.mat.color.copy(c).multiplyScalar(m.shade);
  }
  // st: packed Float32Array(15 x 7: p, q) in the training frame; ctl: 'getup' (red) or 'loco' (purple)
  draw(st, ctl = 'getup') {
    this.setController(ctl);
    for (const m of this.meshes) {
      const o = 7 * m.body, bp = [st[o], st[o + 1], st[o + 2]], bq = [st[o + 3], st[o + 4], st[o + 5], st[o + 6]];
      const p = W(Q.rot(bq, m.p).map((x, k) => x + bp[k])), c = Q.toMat(Q.mul(bq, m.q)).map(W);  // columns, mapped
      const e = m.mesh.matrix.elements;
      e[0] = c[0][0]; e[1] = c[0][1]; e[2] = c[0][2]; e[3] = 0; e[4] = c[1][0]; e[5] = c[1][1]; e[6] = c[1][2]; e[7] = 0;
      e[8] = c[2][0]; e[9] = c[2][1]; e[10] = c[2][2]; e[11] = 0; e[12] = p[0]; e[13] = p[1]; e[14] = p[2]; e[15] = 1;
      m.mesh.matrixWorldNeedsUpdate = true; m.mesh.visible = true;
    }
  }
}
// pack / blend body states (training frame) for drawing and the recording
export function packRobot(states) {
  const out = new Float32Array(7 * states.length);
  states.forEach((s, i) => { out.set(s.p, 7 * i); out.set(s.q, 7 * i + 3); });
  return out;
}
export function blendRobot(a, b, t) {
  const out = new Float32Array(a.length);
  for (let i = 0; i < a.length; i += 7) {
    for (let k = 0; k < 3; k++) out[i + k] = a[i + k] + (b[i + k] - a[i + k]) * t;
    let qa = [a[i + 3], a[i + 4], a[i + 5], a[i + 6]], qb = [b[i + 3], b[i + 4], b[i + 5], b[i + 6]];
    const d = qa[0] * qb[0] + qa[1] * qb[1] + qa[2] * qb[2] + qa[3] * qb[3];
    if (d < 0) qb = qb.map((x) => -x);
    const q = Q.norm(qa.map((x, k) => x + (qb[k] - x) * t));  // nlerp: a 30 Hz step is a small rotation
    out.set(q, i + 3);
  }
  return out;
}
// lab position of the pelvis body origin, and its facing yaw (lab: 0 = +Z, the NN's start) from the pelvis body's +X
export function robotRoot(st) {
  const p = W([st[0], st[1], st[2]]), f = W(Q.rot([st[3], st[4], st[5], st[6]], [1, 0, 0]));
  return { p, yaw: Math.atan2(f[0], f[2]) };
}

// ---------------------------------------------------------------- robot -> the NN's 25 bones (so every display
// works on the robot and the hand-offs are seamless). A robot body carries the UEFN bones of its group rigidly
// (rig.groups: pelvis + spine_01/02, torso = spine_03 + spine_04/05 + clavicles, head = neck_01 + neck_02 + head,
// the foot + ball). The anchor bone takes the body's frame (minus the rest bone -> body offset); every other bone keeps
// the transform to its anchor it had in the NN pose at the hand-off (capture), so the first robot frame is that pose.
export class BoneMap {
  constructor(rig, M, boneNames, trainToBone, Wf) {
    this.rig = rig; this.M = M; this.names = boneNames; this.trainToBone = trainToBone; this.W = Wf;
    const idx = Object.fromEntries(boneNames.map((n, i) => [n, i]));
    this.anchorBone = rig.names.map((n) => idx[rig.anchor[n]]);
    this.owner = new Array(boneNames.length).fill(-1);  // bone -> robot body
    rig.names.forEach((n, i) => { for (const b of rig.groups[n]) if (b in idx) this.owner[idx[b]] = i; });
    for (const [ball, foot] of [['ball_l', 'left_foot'], ['ball_r', 'right_foot']]) this.owner[idx[ball]] = rig.names.indexOf(foot);
    if (this.owner.some((o) => o < 0)) throw new Error('bone without a robot body: ' + boneNames.filter((n, i) => this.owner[i] < 0).join(', '));
    this.offsetInv = rig.names.map((n) => Q.mul(Q.conj(rig.frames[n].body.quaternion), rig.frames[n].bone.quaternion));  // body -> bone
    this.rel = null;
  }
  // the NN pose at the hand-off: each carried bone's transform relative to its anchor bone (bone local)
  capture(pose) {
    const M = this.M;
    this.rel = this.names.map((n, b) => {
      const a = this.anchorBone[this.owner[b]];
      if (a === b) return null;
      const RaT = M.transpose(pose.R[a]);
      return { R: M.mul(pose.R[b], RaT), p: M.tr(M.sub(pose.P[b], pose.P[a]), RaT) };
    });
  }
  // packed robot state (training frame) -> { P, R } of the 25 bones in the lab
  pose(st) {
    const M = this.M, P = new Array(this.names.length), R = new Array(this.names.length);
    this.rig.names.forEach((n, i) => {
      const o = 7 * i, b = this.anchorBone[i];
      R[b] = this.trainToBone(Q.mul([st[o + 3], st[o + 4], st[o + 5], st[o + 6]], this.offsetInv[i]));
      P[b] = this.W([st[o], st[o + 1], st[o + 2]]);
    });
    for (let b = 0; b < this.names.length; b++) {
      const r = this.rel && this.rel[b];
      if (P[b]) continue;
      const a = this.anchorBone[this.owner[b]];
      if (!r) { P[b] = P[a]; R[b] = R[a]; continue; }
      R[b] = M.mul(r.R, R[a]); P[b] = M.add(P[a], M.tr(r.p, R[a]));
    }
    return { P, R };
  }
}
registerClasses(BoneMap);
