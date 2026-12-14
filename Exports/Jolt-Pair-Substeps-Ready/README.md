# Jolt pair substeps: ready, switched OFF

## Status: November 9, 2026, user decision

- **Off. Do not port or enable this until the user asks.** It is planned for
  training attacks and hit windows, later.
- **Robots are being fine-tuned to 60 Hz.** Until that is done, keep the current
  rule: global ≥4 collision steps while a robot is active, plus the lab's 240 Hz
  robot world. Nothing here changes that.
- **Native lab only.** It is validated in the lab and has never been built into
  Unreal. No project file, DLL, Blueprint or session was changed.
- **This folder supersedes** Codex's performance-rejected candidate in
  `Exports/Claude-Jolt-Pair-Substeps-20261109/`. That folder keeps the full
  history and the baseline source; its `ClaudeFast/` subfolder holds the same code
  as here. The physics is bit for bit the same; only the cost changed.
- **Before a port:** read the repository's current `ProjectJournal.md` and
  `AGENTS.md`.

## What it does

The world stays one shared world at the ordinary rate. Two explicitly selected
fighters get N collision steps per frame (`PhysicsSystem::Update(dt, N)`, N = 2
or 4 tested); every other body steps once.

- **Fighter–static and fighter–fighter contacts and joints** are solved at dt/N.
- **A contact with any unselected dynamic body** is solved once per frame, with
  that body's real mass and joints. That means up to one frame of delay at the
  boundary. There are no infinite-mass proxies, no automatic third-fighter
  promotion and no removed collisions.
- **With no selection** (`PhysicsSettings::mSelectiveSubstepMask == 0`) the
  patched Jolt gives exactly the project's current results.
  - `Evidence/interaction-stock-control.jsonl` comes from a control built from the
    unpatched baseline source. Its one-step and four-step traces, contact events
    and wake-ups are identical to those in `interaction-4steps.jsonl`.
  - The two trace digests also equal Codex's control linked against the installed
    project DLL.

## Cost

Native lab: 100 synthetic 23-body rigs (2,300 bodies, 2,200 joints), 2 rigs
selected. Extra cost against the ordinary one-step world. The two worlds run in
one process and alternate frame by frame (`paired`). Linux, 2 cores.

| | One step | Codex extra | **This extra** |
|---|---:|---:|---:|
| 4 steps, single thread | ~7.0 ms | +1.49 ms (+21%) | **+0.39 ms (+6%)** |
| 4 steps, 1 worker | ~5.5 ms | +2.21 ms (+43%) | **+0.52 ms (+9%)** |
| 4 steps, 1 worker + contact listener | ~6.3 ms | +2.76 ms (+44%) | **+0.45 ms (+7%)** |
| 2 steps, single thread | ~7.0 ms | +0.53 ms (+8%) | **+0.18 ms (+2.5%)** |
| 2 steps, 1 worker | ~5.4 ms | +0.89 ms (+17%) | **+0.33 ms (+6%)** |

- **Crowd size doesn't matter now.** With 25 to 150 rigs the extra stays
  +0.35–0.43 ms (4 steps); Codex's grew from +0.52 to +2.30 ms.
- **Each extra step costs ~0.1–0.15 ms.** That is the two fighters' own solver and
  collision work.
- **i5-12450H not measured yet.** Codex measured 3.54 ms one-step / 6.36 ms pair
  (7 workers). There the extra steps stay serial while the one-step world uses 7
  workers, so expect a larger percentage than above. Measure with
  `PairSubstepLab.exe paired 7`.
- **2 vs 4 steps.** `Docs/JoltCollisionSubsteps.md` found 2 shared-world steps
  already removed the visible hand/head overlap in the hook scenario. If that holds
  for attacks, promote with N = 2 at about half the cost.

## Files

- **`Patch/pair-substeps.patch`:** the whole feature, 15 files, against the
  project's Jolt source. That source is upstream v5.6.0 (`e77f175…`) plus
  `Tools/Jolt/Patches/NumericalSafety.patch`, the same tree as
  `Intermediate/JoltMigration/Upstream` and `BaselineSource`. Line endings are
  ignored, so use `git apply --ignore-whitespace` if needed.
- **`Patch/JoltFiles/`:** the 15 complete patched files.
  `Patch/baseline-sha256.json` holds CR-insensitive hashes of the originals they
  replace. Overlay the files only if those hashes match; otherwise apply the
  patch.
- **`Patch/PairPromotion.h`:** the host selection helper (Codex's, unchanged).
  Its `Begin(world, fighterA, fighterB)` and `End()` calls go at frame boundaries.
  It sets bit 63 of each selected body's `UserData` and the mask in
  `PhysicsSettings`. It refuses unsupported scenes without changing anything.
- **`Lab/`:** the native harness with tests and benchmarks, plus `Build.ps1`.
- **`Evidence/`:** the outputs quoted here.

## How it works

The patch is in `PhysicsSystem.cpp` and `ContactConstraintManager.cpp`, with
small parts in `BodyManager`, `LockFreeHashMap`, `ConstraintManager` and the new
`MicrostepJobSystem.h`.

- **First step:** the whole world runs.
  - Unselected bodies integrate with the frame dt.
  - Unselected joints and contacts are solved with the frame dt.
  - Selected joints are solved at dt/N.
  - Each joint and contact keeps its last solved dt for warm starting (Codex's
    design).
- **Extra steps (2..N):**
  - The selected bodies are swapped to the front of Jolt's active body list
    (`BodyManager::SelectiveBeginFront`). Every per-body stage only processes that
    block. A selected body that wakes mid-update joins the block, and the original
    order is restored at the end of the update.
  - The selected joints found in the first step are reused, so the steps don't
    scan all joints.
  - Contacts:
    - The first step's contact cache is kept as is, for the deferred pairs.
    - The extra steps only pass selected pairs between two other caches.
    - At the end of the update the last step's pairs replace the selected pairs in
      the first step's cache.
    - Removed-contact callbacks only look at selected pairs.
    - `WereBodiesInContact` still sees deferred pairs.
  - The extra steps' jobs run as one serial chain on the thread that finished the
    previous step (`MicrostepJobSystem`). They don't go through the pool.
  - Unselected bodies' force/torque are cleared once, at the end of the update.

## Turning it on later: checklist for the receiving agent

1. **Get the user's go-ahead.** Read `ProjectJournal.md` / `AGENTS.md` and keep
   to their build rules.
2. **Dependency.**
   - `Tools/Jolt/BuildJolt.ps1` accepts only the exact `NumericalSafety.patch`
     diff, and will refuse anything else.
   - Add `Patches/PairSubsteps.patch` (this patch) as a second reviewed patch,
     applied after NumericalSafety, and make the exact-diff check expect both.
   - Rebuild Development (asserts on) and Shipping.
   - The game DLL builds Jolt with all warnings as errors (`/Wall /WX`), which the
     lab doesn't by default. Run `Lab/Build.ps1 -Strict` first; it was not tested
     on MSVC (clang `-Wall -Werror` and `-Weverything` are clean).
   - The patch changes private native layouts: do a normal build and restart, no
     Live Coding. Old serialized native physics state is incompatible.
3. **Prove "off" in the game.** With no selection, results must not change. Run
   the existing Jolt/benchmark checks. The lab already shows trace identity with
   the unpatched baseline.
4. **The selection bit.**
   - `ProphecyJoltWorldSubsystem.cpp` uses `UserData`: the low 4 bits are
     material modes, and attached bodies store a pointer plus markers (~3690).
   - Around line 1212, `SetUserData(..., GetUserData(...) & 15)` **clears bit 63**.
     That would silently drop a fighter's body from the selection.
   - Either reserve bit 63 in the project's user-data contract (and fix such
     writes), or move the selection to a per-body flag. The patch reads the mask
     in about 18 places (grep `GetUserData()` near `mSelectiveSubstepMask` /
     `mSelectiveFrontMask`): `BodyManager.cpp`, `ContactConstraintManager.cpp` and
     `PhysicsSystem.cpp`.
5. **Sleeping (decision needed).**
   - The prototype and `PairPromotion` require world sleeping off. The game
     creates bodies with sleeping allowed (~2171, ~2314).
   - Option (a): turn world sleeping off only during a promotion window. Some
     bodies then stay awake longer.
   - Option (b): extend the patch to support sleeping. This is not done. Outsiders
     would get no sleep check during promoted frames, and selected bodies sleeping
     at the last extra step is supported by the code but untested.
   - **Ask the user.**
6. **The step call.**
   - `UProphecyJoltWorldSubsystem::Step` calls
     `Native->Physics.Update(DeltaSeconds, CollisionSteps, ...)`. While a pair is
     promoted pass N there; otherwise use the ordinary count.
   - The `Schedule` path (fractional releases) calls `Update(Dt, 1)` several times.
     Each of those is a whole-world step, so pair substeps don't apply there. Don't
     promote while a schedule is active, or redesign that path.
   - `HitContinuation::Prepare(..., CollisionSteps, ...)` also assumes one dt per
     step. Audit it.
7. **The velocity servo (step listener, ~577) and activation prep (`DeltaSeconds
   / CollisionSteps`) treat every body alike.**
   - With promotion, extra steps must drive only the selected bodies; outsiders
     don't integrate on those steps.
   - Outsiders' drive must use the frame dt on the first step.
     `PhysicsStepListenerContext` gives first/last step and dt.
8. **Hit callbacks.**
   - Selected contacts report on every step, deferred ones once per frame. That
     covers both the project's `ContactImpulseListener` and the normal contact
     listener.
   - The subsystem already aggregates subshapes and substeps per pair (~4157).
     Check that the hit logic tolerates the mix.
9. **Supported domain** (as `PairPromotion` checks): discrete rigid bodies, static
   scenery, sleeping off.
   - No soft bodies, CCD/LinearCast or kinematic movers.
   - No joint crossing between a fighter and an outsider: grabs and attached props
     either get selected with their fighter, or promotion is declined.
   - Audit swords/welds (`WeldParent`) and other kinematic bodies before enabling.
10. **Memory:** one more contact cache, the size of each of Jolt's two existing
    ones. That is ~4.5 MB at 32,768 pairs / 16,384 contacts; it scales with
    `PhysicsSystem::Init`'s limits. It is allocated the first time a pair is
    promoted.
11. **Known difference from Codex's version:** a selected joint that a step
    listener *enables* mid-update is picked up from the next update. Disabling one
    still takes effect immediately.
12. **In-game tests before gameplay use** (Codex's list): exact PHAT/motor
    settings, an armed punch window, head/hand overlap
    (`Prophecy.Debug.MeasureHandHead`), hit callbacks/impulses, a third fighter
    and a dynamic prop, repeated promotion, equipment/grab refusal, actor
    teardown, and the real CPU world time.

## Verifying the lab (Windows, VS2022 + CMake)

```powershell
./Lab/Build.ps1 -BuildDirectory C:/somewhere/new-empty-dir [-Strict]
$exe = 'C:/somewhere/new-empty-dir/cmake/Release/PairSubstepLab.exe'
& $exe interaction        # cadence, selection, glancing, articulated pair, toggling, contact events, late wake-ups
& $exe                    # 36 mass/restitution/weld impacts
& $exe paired 7           # cost: one-step vs selected pair, alternating frames, 7 workers
$env:PAIRLAB_STEPS = 2    # 2 steps instead of 4 for modes 1 and 2
```

**Interaction run.** Pass means a clean exit plus:

- `selected_pair_vs_global4` all zeros. With `PAIRLAB_STEPS` set it compares
  against global N.
- The two `contact_events` lines of modes 1 and 2 without outsiders identical.
- The late-activation digests of modes 1 and 2 identical.

**Against the earlier runs.**

- Interaction and impacts outputs match `Evidence/` line for line.
- Every line they share with Codex's `Candidate/Evidence/*-accepted.jsonl` is
  identical. Codex's Windows/MSVC results and these Linux/clang results agree
  exactly.
- `-Stock` builds the control against the installed project DLL. Its digests
  equal this build's one-step / four-step lines.

Other options:

- `PAIRLAB_RIGS=25..170` sets the crowd size (the pair stays 2).
- `PAIRLAB_LISTENER=1` adds a contact listener.
- `PAIRLAB_WORKERS` runs the interaction tests on a thread pool; the digests must
  not change.

Run one benchmark at a time.

## Suggested journal note, for when it is ported

> Pair substeps (Exports/Jolt-Pair-Substeps-Ready): two promoted fighters at N
> steps in the shared 60 Hz world, outsiders at 1 with real mass, ≤1 frame delay
> at the boundary. Off unless promoted; with no selection identical to the stock
> project Jolt. Native cost +0.4–0.5 ms (4 steps) / +0.2–0.3 ms (2 steps) for 2 of
> 100 rigs. Requires sleeping off during the window, bit 63 of UserData reserved,
> servo driving only selected bodies on extra steps.
