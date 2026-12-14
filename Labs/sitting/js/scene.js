// The three test shapes, analytic so later solvers can query them in closed form (no physics, no raycasts).
// Training frame: Y up, metres. The character starts at the origin facing +Z.
const D2R = Math.PI / 180;

// lab/sitting: an empty lab (just the floor and a chair, js/sit.js). The incline and the wall are moved far away
// and not drawn, so every system that queries them (root gravity, wall run, sim statics) is left unchanged.
export const EMPTY = true;
const FAR = EMPTY ? 1e4 : 0;
export const SHAPES = {
  // Incline: rises along +Z from (z0, height 0) to z1, then a flat top of the same width.
  incline: { x0: -12 + FAR, x1: -4 + FAR, z0: 2, z1: 10, angleDeg: 20, topDepth: 3 },
  // Wall: an upright slab facing -Z (toward the start).
  wall: { x0: 2 + FAR, x1: 8 + FAR, z: 9, thickness: 0.4, height: 4 },
};

export function inclineHeight(s, z) {
  const h = (s.z1 - s.z0) * Math.tan(s.angleDeg * D2R);
  if (z <= s.z0) return 0;
  if (z <= s.z1) return (z - s.z0) * Math.tan(s.angleDeg * D2R);
  if (z <= s.z1 + s.topDepth) return h;
  return 0;
}
// Ground height and normal under (x, z): floor, incline (with its top) and the wall's top face.
export function ground(x, z) {
  const s = SHAPES.incline, w = SHAPES.wall;
  let h = 0, n = [0, 1, 0], surface = 'floor';
  if (x >= s.x0 && x <= s.x1) {
    const hi = inclineHeight(s, z);
    if (hi > h) {
      h = hi; surface = z <= s.z1 ? 'incline' : 'incline top';
      if (z <= s.z1) { const a = s.angleDeg * D2R; n = [0, Math.cos(a), -Math.sin(a)]; }
    }
  }
  if (x >= w.x0 && x <= w.x1 && z >= w.z && z <= w.z + w.thickness && w.height > h) { h = w.height; n = [0, 1, 0]; surface = 'wall top'; }
  return { h, n, surface };
}

// Top of the highest surface under (x, z) that the root at height y can stand on: anything at most stepUp above y
// (walking up the incline), never a face higher than that (the side of the incline top, the wall).
export function groundBelow(x, z, y, stepUp = 0.3) {
  const s = SHAPES.incline, w = SHAPES.wall, tops = [0];
  if (x >= s.x0 && x <= s.x1) tops.push(inclineHeight(s, z));
  if (x >= w.x0 && x <= w.x1 && z >= w.z && z <= w.z + w.thickness) tops.push(w.height);
  let best = 0;
  for (const t of tops) if (t <= y + stepUp && t > best) best = t;
  return best;
}

export function build(THREE, scene) {
  const group = new THREE.Group();
  if (EMPTY) { scene.add(group); return { group, label: 'empty floor (lab/sitting)' }; }
  const mat = (c) => new THREE.MeshLambertMaterial({ color: c });
  const s = SHAPES.incline, a = s.angleDeg * D2R, len = (s.z1 - s.z0) / Math.cos(a), h = (s.z1 - s.z0) * Math.tan(a), wdt = s.x1 - s.x0;
  // incline as a wedge (triangular prism) so the side shows the angle
  const shape = new THREE.Shape();
  shape.moveTo(0, 0); shape.lineTo(s.z1 - s.z0, 0); shape.lineTo(s.z1 - s.z0, h); shape.lineTo(0, 0);
  const wedge = new THREE.ExtrudeGeometry(shape, { depth: wdt, bevelEnabled: false });
  const ramp = new THREE.Mesh(wedge, mat(0x9a8f7f));
  ramp.rotation.y = -Math.PI / 2; ramp.position.set(s.x1, 0, s.z0);  // shape x -> world +Z, extrusion -> world -X
  const top = new THREE.Mesh(new THREE.BoxGeometry(wdt, h, s.topDepth), mat(0x8c8273));
  top.position.set((s.x0 + s.x1) / 2, h / 2, s.z1 + s.topDepth / 2);
  const w = SHAPES.wall;
  const wall = new THREE.Mesh(new THREE.BoxGeometry(w.x1 - w.x0, w.height, w.thickness), mat(0x7f8a99));
  wall.position.set((w.x0 + w.x1) / 2, w.height / 2, w.z + w.thickness / 2);
  for (const m of [ramp, top, wall]) { m.castShadow = true; m.receiveShadow = true; group.add(m); }
  // slope stripes help to read the incline in motion
  const stripes = new THREE.Group();
  for (let d = 1; d < len; d += 1) {
    const st = new THREE.Mesh(new THREE.BoxGeometry(wdt, 0.01, 0.04), mat(0x6f665a));
    const z = s.z0 + d * Math.cos(a); st.position.set((s.x0 + s.x1) / 2, (z - s.z0) * Math.tan(a) + 0.006, z); st.rotation.x = -a;
    stripes.add(st);
  }
  group.add(stripes);
  scene.add(group);
  return { group, label: `incline ${s.angleDeg}° (${h.toFixed(2)} m), wall ${w.height} m` };
}
