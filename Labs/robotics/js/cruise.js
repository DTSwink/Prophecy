// lab/robotics: how close the physical robot is to cruising locomotion, per body group, for the robot -> NN hand-off.
// Features (training frame, turned into the pelvis heading frame, so facing and position don't count; the command
// isn't in them): the pelvis split four ways (height; rotation = its up axis and the pitch of its forward axis;
// COM velocity; angular velocity), then per group the joint rotations (6D, rest-relative, as the policy reads them),
// the joint angular velocities (child-local) and the group's key body offset from the pelvis (head, hands, feet).
// Model (data/robot/cruise.json, tools/fit_cruise.py): one whole-body PCA fitted on cruising loco (steady idle /
// walk / run, turns and command changes included, no perturbations). A group's score is its share of the PCA
// reconstruction error, plus how far its features go past their cruising range, normalised so that 1 is the 99th
// percentile of cruising: below its threshold a group looks like cruising.
import { Q } from './robot.js';

export const GROUPS = ['pelvisHeight', 'pelvisRotation', 'pelvisVelocity', 'pelvisAngvel', 'torso', 'armL', 'armR', 'legL', 'legR'];
export const GROUP_LABELS = { pelvisHeight: 'Pelvis height', pelvisRotation: 'Pelvis rotation', pelvisVelocity: 'Pelvis velocity', pelvisAngvel: 'Pelvis ang. velocity',
  torso: 'Torso + head', armL: 'Left arm', armR: 'Right arm', legL: 'Left leg', legR: 'Right leg' };
const BODY_GROUP = { torso: 'torso', head: 'torso', right_upper_arm: 'armR', right_lower_arm: 'armR', right_hand: 'armR', left_upper_arm: 'armL', left_lower_arm: 'armL',
  left_hand: 'armL', right_thigh: 'legR', right_shin: 'legR', right_foot: 'legR', left_thigh: 'legL', left_shin: 'legL', left_foot: 'legL' };

// the feature layout for a rig: [{ group, body, what }] in order
export function layout(rig) {
  const out = [], add = (group, body, what, n) => { for (let k = 0; k < n; k++) out.push({ group, body, what: n > 1 ? what + k : what }); };
  add('pelvisHeight', 'pelvis', 'z', 1); add('pelvisRotation', 'pelvis', 'tilt', 4); add('pelvisVelocity', 'pelvis', 'v', 3); add('pelvisAngvel', 'pelvis', 'w', 3);
  for (let i = 1; i < rig.names.length; i++) {
    const n = rig.names[i], g = BODY_GROUP[n];
    add(g, n, 'rot', 6); add(g, n, 'vel', rig.ball[i] ? 3 : 1);
    if (rig.keys.includes(i)) add(g, n, 'offset', 3);
  }
  return out;
}
// body states (Robot.state(): training frame) -> features
export function features(rig, st, local) {
  const P = rig.parents, root = st[0], f = Q.rot(root.q, [1, 0, 0]), h = Math.atan2(f[1], f[0]);
  const c = Math.cos(-h), s = Math.sin(-h), H = (v) => [c * v[0] - s * v[1], s * v[0] + c * v[1], v[2]];
  const up = H(Q.rot(root.q, [0, 0, 1]));
  const out = [root.p[2], up[0], up[1], up[2], f[2], ...H(root.v), ...H(root.w)];
  const tn = (q) => [...Q.rot(q, [1, 0, 0]), ...Q.rot(q, [0, 0, 1])];
  for (let i = 1; i < st.length; i++) {
    out.push(...tn(Q.mul(local[i], Q.mul(Q.conj(st[P[i]].q), st[i].q))));
    const w = Q.rot(Q.conj(st[i].q), [st[i].w[0] - st[P[i]].w[0], st[i].w[1] - st[P[i]].w[1], st[i].w[2] - st[P[i]].w[2]]);
    if (rig.ball[i]) out.push(...w); else out.push(w[2]);
    if (rig.keys.includes(i)) out.push(...H([st[i].p[0] - root.p[0], st[i].p[1] - root.p[1], st[i].p[2] - root.p[2]]));
  }
  return out;
}

export class CruiseModel {
  constructor(m) {
    this.m = m; this.n = m.mean.length; this.k = m.k;
    this.groupOf = m.group.map((g) => GROUPS.indexOf(m.groups[g]));
    this.count = GROUPS.map((g, gi) => this.groupOf.filter((x) => x === gi).length);
    this.d = new Float64Array(this.n); this.z = new Float64Array(this.k);
  }
  // features -> { pelvisHeight: score, ... } (1 = the 99th percentile of cruising)
  score(x) {
    const { mean, std, range, P, norm } = this.m, n = this.n, k = this.k, d = this.d, z = this.z;
    for (let i = 0; i < n; i++) d[i] = (x[i] - mean[i]) / std[i];
    for (let j = 0; j < k; j++) { let a = 0; const o = j * n; for (let i = 0; i < n; i++) a += P[o + i] * d[i]; z[j] = a; }
    const sum = new Float64Array(GROUPS.length);
    for (let i = 0; i < n; i++) {
      let rec = 0; for (let j = 0; j < k; j++) rec += P[j * n + i] * z[j];
      const r = d[i] - rec, over = Math.max(0, Math.abs(d[i]) - range[i]);
      sum[this.groupOf[i]] += r * r + over * over;
    }
    const out = {};
    GROUPS.forEach((g, gi) => { out[g] = Math.sqrt(sum[gi] / this.count[gi]) / norm[gi]; });
    return out;
  }
}
