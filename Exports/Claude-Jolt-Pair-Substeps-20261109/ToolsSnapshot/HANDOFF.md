# Superseding decision — November 9

The user rejected the +79.7% overhead over one-step for two selected fighters.
The performance objective remains unmet. Any earlier "viable" wording below
refers only to the limited native tests, not acceptance for gameplay. Continue
from `Exports/Claude-Jolt-Pair-Substeps-20261109/START_HERE.md`; it consolidates
baseline, candidate and failed attempts. Training will be supplied later.

# Two-fighter selective Jolt substeps — native prototype

## Result and acceptance boundary

November 9, 2026. Implemented and tested in an isolated native executable. **Not
installed in Unreal, not a gameplay-ready plugin.** No production DLL, project
Jolt source, Blueprint, PHAT, map, robot minimum or training run was changed.

The viable version keeps **one shared physics system and real dynamic masses**.
Only the explicitly selected fighters get four integration/joint steps per outer
frame. Their mutual contacts and contacts with static scenery are solved at that
rate. Contacts involving an unselected dynamic body resolve with that body's
joints on the ordinary 60 Hz tick. Thus an outside contact can wait up to one
frame (about 16.7 ms at 60 Hz). No obstacle proxies, no infinite-mass substitution,
no automatic promotion of a third fighter, no migration between physics worlds.

An earlier candidate solved boundary contacts at 240 Hz but outside joints at
60 Hz. It conserved momentum but changed rebounds against jointed objects. That
version is rejected. The supplied code uses **60 Hz boundary contact solving**.

The native evidence supports proceeding to an Unreal integration/visual test.
It does **not** establish that arbitrary third-body impacts look acceptable or
that trained robot policies work at 60 Hz. Do not claim either.

## Measured cost

Same executable, synthetic 100-character scene: 2,300 active dynamic boxes,
2,200 swing/twist joints, static floor, periodic impulses; no sleeping. Exactly
two characters (46 bodies / 44 joints) selected. Seven Jolt workers plus caller,
caller restricted to Windows' highest efficiency-class cores (mask 255 on this
host); worker affinities and process priority untouched. Each trial runs 360
frames, discarding the first 60 for timing. Order 1/pair/4, then 4/pair/1.

| Mode | Trial means, ms | Mean physics update, ms |
|---|---:|---:|
| Global one step | 3.397 / 3.683 | **3.540** |
| Selected pair four steps | 5.972 / 6.749 | **6.360** |
| Global four steps | 12.150 / 14.280 | **13.215** |

Pair-only is **51.9% cheaper than global four-step**, but **79.7% more expensive
than one-step**. The idealized 6% body-step count was not a CPU prediction and
was not achieved. This is physics-only timing, not Unreal FPS. Do not combine
these absolute numbers with the previous UE NN/PHAT crowd benchmark. These are
synthetic rigs, not the authored UEFN character, and no NN, presentation, queries
or hit-delivery integration runs here. Host variation remains despite the caller
affinity restriction.

A prior single-thread diagnostic was slower overall (about 12.16 / 15.34 / 47.66
ms for 1/pair/4); disabling normal world parallelism is not the recommendation.
Current savings come from skipping outside integration/joint work, preserving
outside contact caches instead of rerunning collision queries, and reducing
microstep job fan-out. Some full active-body scans and cache copies remain.

## Physics checks

- 36 mass/restitution/constraint cases: masses 0.2/2/20 kg against a 2 kg body,
  restitution 0/0.5, free target and target welded to an equal-mass second body,
  each under one-step/four-step/pair-only. Pair-only final boundary velocities
  match the one-step reference within 1e-5 m/s. Maximum measured momentum error
  across all cases is 1.91e-6 kg m/s. No measured kinetic-energy amplification.
- Off-centre frictional impact: outside linear and angular velocity match the
  one-step reference within 1e-6; momentum error 2.38e-7 kg m/s.
- Two selected articulated rigs in contact: all sampled positions, rotations,
  linear and angular velocities match global four-step **exactly**, over 180
  frames. The complete trace digest also matches the **installed project Jolt
  DLL**, independently linked as a baseline control.
- Disabled one-step baseline's complete boundary trace also matches the installed
  project DLL. The comparison is not just against a modified baseline.
- Distant crowd probe and maximum joint-error metric match one-step exactly in
  both final crowd trials. This is not an assertion that every unrecorded crowd
  state was compared.
- Step listener confirms four advances for a selected body and one for an
  outsider. Constant force integrates the same elapsed time for both; force is
  cleared at outer-frame completion.
- Promotion toggled every 30 frames in an articulated-contact run; no nonfinite
  state or physics error. Selection helper preserves existing lower user-data
  bits and declines a crossing joint without modifying the world.

The chaotic two-rig boundary test follows a different trajectory from uniform
one-step (maximum pose separation about 93 cm after three seconds). Different
internal stepping changes the trajectory; this is **not visual equivalence**.
Peak joint-anchor error in that stress case was 6.16 cm for selective versus
8.60 cm for one-step. The synthetic fixture itself has substantial joint error
even in baseline, so these figures are not acceptable gameplay error limits.

## Files and building

Repository implementation: `Tools/Jolt/PairSubstepLab/`.

The export folder contains:

- `Code/main.cpp`, CMake configuration and `PairPromotion.h`: executable harness
  and explicit two-list selection helper.
- `JoltSource/`: complete isolated Jolt source snapshot, including existing
  project modifications and this candidate. Its LICENSE is included.
- `pair-substeps.patch`: just this feature's seven-file diff against the
  project's pre-task Jolt source. Check `Evidence/source-receipt.json` input
  hashes before applying; this is **not** a patch against plain upstream 5.6.0.
- `Evidence/`: raw checks, final timings, baseline-control traces, provenance
  and machine-readable verification.
- `Bin/PairSubstepLab.exe`: self-contained static lab build; no replacement
  production Jolt DLL.
- `Build.ps1`: build from the bundled source into a caller-selected directory.
- `MANIFEST.json`: SHA256 for exported artifacts. `Code/verify.py Evidence`
  checks the measured evidence.

Reproduce from the project with `python Tools/Jolt/PairSubstepLab/prepare.py`
(refuses an existing candidate source directory), then configure/build its CMake
target. The source recipe was reproduced independently and all seven patched
files matched. The export build does not need that preparation step; it uses the
bundled snapshot. Requires VS2022 C++ tools and CMake; tested MSVC 14.44.35207.

Executable arguments: no argument runs impact tests; `interaction` runs cadence,
selection, glancing and articulated cases; `crowd 7` runs the six timing trials.
Outputs are JSONL on stdout, affinity/assert diagnostics on stderr. Check exit
status and reports; do not accept an empty or truncated report.

## Integration contract for the receiving agent

1. Keep this isolated until the actual Unreal punch scene passes. Use the
   existing remote tooling and preserve user wiring, tuning and Play.
2. At an outer-frame boundary, explicitly supply both complete fighter body
   lists to `PairPromotion::Begin`. Include their attached physical equipment
   where appropriate. The helper does not choose targets or coordinate actors.
   On success call the patched `PhysicsSystem::Update(dt, 4, ...)`; when inactive
   use the existing baseline stepping. Call `End` after the hit/reaction window,
   before destroying the physics world. Enable before impact, not after the
   contact was already missed. A declined selection returns a reason; it does
   not crash or change gameplay settings.
3. The lab uses a reserved high bit in `Body::UserData`, checking for conflicts
   and preserving the other bits. A production port should use an explicit
   per-body flag/selection table if the existing user-data contract cannot spare
   this bit. Never overwrite owner handles or pointers.
4. Validate a complete articulated selection. A dynamic joint crossing to an
   outside actor (grab, spear, etc.) is outside the accepted prototype scope.
   The helper declines it, rather than secretly promoting the other actor or
   disconnecting its constraint. Select owned equipment explicitly; do not
   implement automatic actor coordination unless the user asks.
5. Baseline one step is assumed by the measured mode. Do not silently remove
   project minimums. In particular, current robot mode enforces global four
   steps. Decide how that contract changes before using selective stepping for
   robots; old checkpoint compatibility is not established by this benchmark.
6. **Drive timestep must match each body.** Coarse joint motor/servo preparation
   uses outer dt; selected bodies use dt/4. Existing game step listeners must be
   audited so they do not update every outsider four times or apply additional
   force/motor work. The patch itself integrates forces over the right duration.
7. Use only the tested domain initially: discrete rigid bodies, static scenery,
   sleeping disabled, fixed 60 Hz outer frame. No soft bodies, CCD/LinearCast,
   moving kinematic scenery, sensors, vehicle/path/custom constraints, mid-step
   insertion/removal or callbacks that change poses. The helper declines several
   unsupported types; it is not a complete general-purpose compatibility audit.
8. This changes private native layouts and contact-state serialization. **Normal
   dependency/consumer build and clean restart are required**, not Live Coding.
   Do not load old serialized native physics snapshots into this candidate.
   Policy checkpoints are unrelated to native Jolt state serialization.
9. Test exact authored PHAT/motor settings, armed punch window, head/hand overlap,
   hit callbacks/impulses, third fighter and dynamic prop, repeated promotion,
   equipment/grab refusal, actor teardown, and actual CPU world time before
   enabling gameplay. The lab's native success does not cover these integrations.

## Implementation details worth preserving

The first microstep solves coarse contacts and coarse joints with the outer dt,
and selected joints with dt/4. Coarse bodies integrate once; selected bodies
integrate on every microstep. Outside contact caches are carried unchanged across
the remaining microsteps and validated again on the next ordinary tick. Fast
contacts are queried/solved normally. Do not replace cache preservation with
contact deletion: that loses warm-start history and changes outsiders' behavior.

Each joint/contact retains its actual last solved dt for warm-start scaling,
including promotion/demotion. Forces clear only at outer-frame completion.
No mass, inertia, restitution, friction, solver iteration count or collider shape
is tuned to make the tests pass. The candidate preserves the project's other
Jolt changes. It is a prototype stepping patch, not a new contact solver.
