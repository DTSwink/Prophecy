// The labs' one Jolt, the game's engine (vendor/jolt.mjs; vendor/provenance.json): Prophecy's patched Jolt 5.6.0,
// double precision, cross-platform deterministic, in WebAssembly (tools/jolt/build_jolt.ps1; from lab/robotics,
// 2026-11-11). Load it only through loadJolt(): no fallback to another build (the CDN's stock jolt-physics), since a
// different engine would silently change the physics. Each call is a new instance.
// Double precision: every position argument is a J.RVec3 (body creation, SetPosition*, MoveKinematic, SixDOF
// mPosition1/2...); RVec3 and Vec3 are different classes and a Vec3 there reads garbage silently. A constraint removed
// from the system is freed if the system held its only reference: AddRef() one you mean to add back.
let mod = null;
export function __set(m) { mod = Promise.resolve(m); }  // tests: another build (tests/robot_falls.mjs JOLT=)
export async function loadJolt() {
  if (!mod) mod = import('../vendor/jolt.mjs');
  return (await mod).default();
}
