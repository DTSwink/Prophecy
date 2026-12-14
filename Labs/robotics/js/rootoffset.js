// lab/robotics: where the NN root goes under the robot's pelvis at the robot -> NN hand-back (Options > Robot to NN
// root from animations). data/robot/rootoffset.json (tools/export_rootoffset.py) holds the base animations' average
// pelvis-minus-root offset (horizontal, facing frame: forward, left; metres): 16 travel directions per gait from the
// 26 UE omni loops (M_Neutral_Walk/Run_Loop_*), and the idle. At the hand-back: the direction of the root velocity
// relative to the facing picks the walk and run entries (linear between bins), the speed blends idle -> walk -> run
// (each gait at its own speed for that direction), and the root goes at pelvis - offset. A handful of flops.
export function animPelvisOffset(tab, vf, vl) {
  const s = Math.hypot(vf, vl), n = tab.bins;
  if (s < 1e-6) return tab.idle;
  let a = Math.atan2(vl, vf) / (2 * Math.PI) * n; if (a < 0) a += n;
  const i = Math.floor(a) % n, j = (i + 1) % n, u = a - Math.floor(a);
  const at = (g) => ({ s: g.speed[i] + (g.speed[j] - g.speed[i]) * u, o: [0, 1].map((k) => g.offset[i][k] + (g.offset[j][k] - g.offset[i][k]) * u) });
  const w = at(tab.walk), r = at(tab.run), mix = (A, B, t) => [A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t];
  if (s <= w.s) return mix(tab.idle, w.o, s / w.s);
  if (s >= r.s) return r.o;
  return mix(w.o, r.o, (s - w.s) / (r.s - w.s));
}
// the root (lab xz) for a pelvis position, velocity v (lab, m/s) and facing yaw (forward = [sin, cos], left = [cos, -sin])
export function animRootXZ(tab, pelvis, v, yaw) {
  const sn = Math.sin(yaw), cs = Math.cos(yaw);
  const o = animPelvisOffset(tab, v[0] * sn + v[2] * cs, v[0] * cs - v[2] * sn);
  return [pelvis[0] - o[0] * sn - o[1] * cs, pelvis[2] - o[0] * cs + o[1] * sn];
}
