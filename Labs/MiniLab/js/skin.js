// Skinned characters (tools/export_skins.py): the UEFN mannequin and the Boss keeper, linear blend skinning in
// three.js. The NN's 25 bones are placed where MiniLab shows them (kinematic or simulated); every other bone of the
// 88-bone UEFN skeleton (fingers, twist and IK bones) keeps its bind offset from its parent, as nothing drives it.
// Like the game, the Boss's own fitted mesh is skinned onto the bones the NN places; its feet and toes keep their own
// rest roll (their rest frames are rolled against the mannequin's, which would tilt the sole).
import * as M from './math.js';

export async function loadSkin(THREE, key) {
  const [meta, buf] = await Promise.all([
    fetch(`data/skin_${key}.json`).then((r) => { if (!r.ok) throw new Error(key + ' ' + r.status); return r.json(); }),
    fetch(`data/skin_${key}.bin`).then((r) => { if (!r.ok) throw new Error(key + ' bin ' + r.status); return r.arrayBuffer(); }),
  ]);
  return { meta, buf };
}

// row matrix R (rows = local axes in world) and position p -> THREE.Matrix4
function matrix(THREE, R, p, out = new THREE.Matrix4()) {
  return out.set(R[0], R[3], R[6], p[0], R[1], R[4], R[7], p[1], R[2], R[5], R[8], p[2], 0, 0, 0, 1);
}

export class SkinView {
  // tint: one colour for every material (the simulated body), else the materials' own flat colours
  constructor(THREE, scene, { meta, buf }, tint = null) {
    this.meta = meta;
    const n = meta.vertices, L = meta.layout, g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(buf, L.position[0], L.position[1]), 3));
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(buf, L.index[0], L.index[1]), 1));
    g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(new Uint16Array(buf, L.skinIndex[0], L.skinIndex[1]), 4));
    g.setAttribute('skinWeight', new THREE.BufferAttribute(new Float32Array(buf, L.skinWeight[0], L.skinWeight[1]), 4));
    for (const gr of meta.groups) g.addGroup(gr.start, gr.count, gr.material);
    g.computeVertexNormals();
    // the eye shell and edge are transparent overlays in Unreal: without their shaders they would hide the eyes
    this.materials = meta.materials.map((m) => {
      const hidden = /eyeshell|eyeEdge/.test(m.name);
      return new THREE.MeshLambertMaterial({ color: tint ?? m.color, skinning: true, transparent: true, opacity: 1, visible: !hidden });
    });
    this.bones = meta.bones.map(() => { const b = new THREE.Bone(); b.matrixAutoUpdate = false; return b; });
    const inverses = meta.bind.map((b) => matrix(THREE, b.R, b.t).invert());
    this.mesh = new THREE.SkinnedMesh(g, this.materials);
    this.mesh.frustumCulled = false; this.mesh.castShadow = true; this.mesh.receiveShadow = true;
    this.mesh.bind(new THREE.Skeleton(this.bones, inverses), new THREE.Matrix4());
    this.mesh.visible = false; scene.add(this.mesh);
    // bind offsets of every bone from its parent (row matrices), and of the root from the pelvis
    this.local = meta.bind.map((b, i) => {
      const p = meta.parents[i]; if (p < 0) return null;
      const P = meta.bind[p], Rp = P.R;
      return { R: M.mul(b.R, M.transpose(Rp)), t: M.tr(M.sub(b.t, P.t), M.transpose(Rp)) };
    });
    this.pelvis = meta.bones.indexOf('pelvis');
    // rest roll of the feet/toes against the mannequin (export_skins.py restDelta): applied on top of the NN rotation
    this.delta = meta.bones.map((n) => (meta.restDelta && meta.restDelta[n]) || null);
    this.THREE = THREE; this.R = new Array(meta.bones.length); this.P = new Array(meta.bones.length);
  }
  set visible(v) { this.mesh.visible = v; }
  set opacity(a) { for (const m of this.materials) if (m.opacity !== a) { m.opacity = a; m.depthWrite = a === 1; } }
  update(pose) {
    const { meta, R, P } = this;
    R.fill(null); P.fill(null);
    for (let i = 0; i < meta.bones.length; i++) if (meta.nn[i] >= 0) {
      R[i] = this.delta[i] ? M.mul(this.delta[i], pose.R[meta.nn[i]]) : pose.R[meta.nn[i]]; P[i] = pose.P[meta.nn[i]];
    }
    // the bones above the pelvis (root): the inverse of the pelvis's bind offset, upward
    for (let c = this.pelvis, a = meta.parents[c]; a >= 0; c = a, a = meta.parents[a]) {
      const l = this.local[c]; R[a] = M.mul(M.transpose(l.R), R[c]); P[a] = M.sub(P[c], M.tr(l.t, R[a]));
    }
    // every other bone keeps its bind offset from its parent (parents come first in the exported order)
    for (let i = 0; i < meta.bones.length; i++) if (!R[i]) {
      const p = meta.parents[i], l = this.local[i];
      if (p < 0 || !R[p]) { R[i] = R[this.pelvis]; P[i] = P[this.pelvis]; continue; }
      R[i] = M.mul(l.R, R[p]); P[i] = M.add(P[p], M.tr(l.t, R[p]));
    }
    for (let i = 0; i < meta.bones.length; i++) { matrix(this.THREE, R[i], P[i], this.bones[i].matrixWorld); }
  }
}
