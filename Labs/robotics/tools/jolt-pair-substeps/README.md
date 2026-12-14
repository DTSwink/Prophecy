# Jolt pair substeps for MiniLab (ready, not triggered)

Two selected fighters get N collision steps per frame in the shared world; everything else steps once. Taken from
`Prophecy/Exports/Jolt-Pair-Substeps-Ready` (2026-11-09), rebased onto the lab's own Jolt, and extended to work with
world sleeping on (the user's option B). **Nothing triggers it.** Every lab calls `Step(dt, 1)` and selects nothing;
with no selection, the patched Jolt is stock Jolt (proven below).

## Status

**2026-11-11: the labs' engine changed.** `vendor/jolt.mjs` is now the game's own Jolt (Prophecy's patched 5.6.0,
double precision, cross-platform deterministic; `tools/jolt/build_jolt.ps1`), the base the export itself was written
against. So: the export's patch applies to the labs' engine as it is; the option B sleeping work below was done on
6f8bc72 and has to be carried onto 5.6.0 (same rules, same tests); the build is `tools/jolt/build_jolt.ps1` with the
patch applied to the Jolt tree it builds, not `build-wasm.sh`. Until then the rest of this file describes the 6f8bc72
version.


- [x] Patch rebased onto the lab's Jolt and tested natively (this folder).
- [x] Sleeping support (option B) and its tests.
- [ ] `vendor/jolt.mjs` rebuilt with the patch (`build-wasm.sh`). This needs an Emscripten 6.0.13 toolchain; in the
      cloud session of 2026-11-09 running a downloaded toolchain needed the user's OK, so this is not done yet.
- [ ] `js/sim.js`: a dormant `promotePair(a, b, steps)` / `endPair()` nobody calls, once the WASM has the binding.

## Files

- `jolt/pair-substeps-minilab.patch`: the feature against **Jolt 6f8bc72**, the Jolt inside `jolt-physics` 1.1.1
  (`vendor/jolt.mjs`), 15 files. Apply with `patch -p1` in a Jolt tree at that commit.
- `jolt/PairPromotion.h`: the export's host helper, with one change: it no longer refuses world sleeping.
- `joltjs/joltjs-binding.patch`: a `PairSubsteps` class for JS (JoltJS.h / JoltJS.idl of JoltPhysics.js 1.1.1).
- `build-wasm.sh`: builds `jolt.mjs` from the above (Emscripten 6.0.13 environment needed).
- `native/`: the export's test harness (`main.cpp`) with the sleeping tests added, a Linux CMake file, and
  `evidence/` (clang 18, Linux, double precision, cross platform deterministic, asserts on).

## How it differs from the export

1. **Base.** The export is against the game's Jolt (v5.6.0 + `NumericalSafety.patch`); the lab runs Jolt 6f8bc72
   (71 upstream commits later, no NumericalSafety). The patch was three-way merged onto 6f8bc72 keeping only the
   pair-substep changes; 6 conflicts, all NumericalSafety lines mixed into the export's hunks. Upstream changes that
   met the patch: the warm start ratio clamp (#2136), `mDeterministicSimulation` removed, cached contact tangents,
   per-body friction lever arms, the CCD/bounds cleanup in `JobIntegrateVelocity`.
2. **Warm starting when off.** The export gives every joint and contact its own warm start ratio
   (dt / last solved dt), even with no selection. On the lab's Jolt that is not stock: stock clamps the ratio at 4,
   and a joint that slept (or was parked by the lab) keeps a stale dt while the lab's frame dt varies. Now a joint or
   contact uses its own ratio (clamped at 4) only in an update with a selection and in the update right after; else
   the update's global ratio, i.e. stock.
3. **Sleeping (option B).** The export required world sleeping off during a promotion. Now, in an update with
   microsteps and sleeping on (`PhysicsSystem::CheckSleepAndUpdateBounds`, `SelectiveResolveSleep`):
   - a first step island without selected bodies gets its sleep check in that step, with the frame delta time, as in
     an ordinary one step frame;
   - an island of selected bodies only sleeps in the last microstep, as with N global steps (note: stock Jolt counts
     sleep time with the step dt, so N steps sleep N times later; same here);
   - a first step island with selected bodies and outsiders is a group: the outsiders' timers update in the first
     step, the last step's islands holding its selected bodies are recorded, and after the update the group and those
     islands sleep all together or not at all (union find), like any island.

## Tests (`native/evidence`)

| | |
|---|---|
| interaction: cadence, selection | pass |
| selected pair vs global N (4 and 2) | all zeros |
| contact events, late wake-ups: global vs selected | identical |
| stock control (unpatched 6f8bc72), every shared trace | identical (sleeping off and on) |
| sleep: fighters only, selected vs global N | identical traces and sleep frames (46/46 asleep) |
| sleep: outsiders apart vs global 1 / fighters vs global N | identical, sleep frames included (69/69, 46/46) |
| sleep: fighter lying on a dynamic slab (a group) | never sleeps in parts; a knock wakes it; sleeps again whole; also with the promotion toggled every 37 frames |
| the group test against a deliberately broken rule (slab sleeps alone) | fails, 266 frames |
| 3 workers | identical to single threaded |
| 36 impacts | momentum error ≤ 2e-6 |

Run: `cmake -S native -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DJOLT_SOURCE=<patched Jolt tree>` (add
`-DPAIRLAB_STOCK=ON` with an unpatched tree for the control), then `PairSubstepLab interaction`, `PairSubstepLab sleep`,
`PairSubstepLab` (impacts). `PAIRLAB_STEPS=2`, `PAIRLAB_WORKERS=3` as in the export.

## Using it later (attacks)

- JS: `const ps = new Jolt.PairSubsteps(physicsSystem); ps.AddFirst(id)…; ps.AddSecond(id)…; if (!ps.Begin()) console.log(ps.GetReason());`
  then `joltInterface.Step(dt, N)` while promoted, `ps.End()` after. Begin / End only between steps.
- The helper accepts only discrete dynamic bodies and static scenery: no LinearCast, no kinematic bodies, no joint
  between a fighter and an outsider. The lab's character and the thrown cubes are LinearCast and the robotics bar is
  kinematic, so a lab that promotes must switch those for the window (or the helper's checks must be widened and
  tested).
- Outsiders' contacts with fighters are solved once per frame with real masses: up to one frame of delay at that
  boundary (the export's design). Seen in the slab test: a fighter lying on an outsider settles more slowly.
