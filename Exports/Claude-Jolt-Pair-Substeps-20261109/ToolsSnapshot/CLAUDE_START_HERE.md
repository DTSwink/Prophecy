# Continue the two-fighter substep experiment

## Current user decision — supersedes the optimistic earlier handoff

The user **rejected the performance of this prototype**. Promoting only two of
100 fighters costs **6.36 ms instead of 3.54 ms: +2.82 ms / +79.7%**. Comparing it
only with global four-step's 13.22 ms obscures that failure. The cheap selective
stepping objective is **not met**. Do not treat this as an accepted implementation
or deploy it just because its basic mass-response tests passed.

The user is continuing with Claude. Continue the physics/performance experiment
from this folder. **Training/checkpoints will be supplied later**; this package
contains none and does not authorize starting training or renting a GPU.

## What the user wants

- A normal 60 Hz shared world. Temporarily promote the designated two fighters
  during a hit window, then demote them.
- No automatic coordination/third-fighter promotion for now.
- Approximately one ordinary tick of delayed response to outsiders is acceptable
  if the reaction looks reasonable. Arbitrary visible clipping is not approved.
- Preserve outside bodies' real mass/inertia response. The user rejected the
  shortcut of treating other dynamic bodies as moving, infinitely heavy obstacles.
- If a consequential tradeoff is unresolved, stop and ask the user.
- Do not change gameplay/Blueprints/active sessions while experimenting. Read
  the actual repository's current ProjectJournal.md and AGENTS.md before a port.

## What is here

- `Candidate/`: prior complete package: current candidate source, small native
  executable, selection helper, seven-file patch, tests, build script, original
  detailed handoff and evidence. Read this new document first: the candidate is
  **performance-rejected**, irrespective of older "viable" wording.
- `BaselineSource/`: exact pre-experiment project Jolt source (Jolt/Build/LICENSE),
  including the project's existing modifications. Not plain upstream 5.6.0.
- `BaselineInstall/`: original installed Development headers, import library,
  DLL, license and manifest. Used for independent baseline trace verification.
- `ExperimentHistory/`: every retained top-level experiment result, stderr and
  build log, plus final source/provenance receipts. Failed approaches included.
  Earlier intermediate source/binary revisions were not separately archived;
  do not pretend these logs give a complete source history.
- `ToolsSnapshot/`: exact current experiment scripts, including preparation,
  optimizations, timestep-history patch, packaging and verifier.
- `PriorUnrealBenchmarks/`: all retained November 9 one/two/four-step benchmark
  reports (raw compressed data, summaries, logs and run scripts).
- `ProjectContext/`: relevant documentation and read-only snapshots of current
  Unreal stepping and benchmark code. This is context, not a complete standalone
  Unreal project or an instruction to overwrite newer repository files.
- `MANIFEST.json`: checksums and byte sizes for this consolidated folder.

No full Unreal project/assets, training data, policy checkpoint, cloud credentials
or build caches are included. All code needed to build the native candidate is
included. Unreal reproduction still needs the actual project and its assets.

## Actual implementation

One PhysicsSystem, no body migration or ghost/proxy world. The first microstep
solves unselected joints/contacts using the outer dt and integrates outsiders
once. Selected joints/integration use dt/4 on all four microsteps. Contacts between
selected bodies and static scenery also use dt/4. Any contact with an unselected
dynamic body resolves only on the ordinary tick, with that body's real joints
and mass. Deferred contact caches are copied across intervening microsteps.

The first attempt resolved boundary impulses every microstep while outside joints
ran once. That preserved momentum but **changed welded-body rebounds**. It was
rejected. `ExperimentHistory/impacts.jsonl` records it; the current source instead
uses the 60 Hz boundary rule.

Code entry points:

- `Candidate/Code/main.cpp`: synthetic fixtures, tests, benchmarks, timing.
- `Candidate/Code/PairPromotion.h`: explicit two-list selection helper; reserves
  a checked high user-data bit and preserves lower bits. Declines crossing dynamic
  joints and several unsupported scene types without mutation. No actor manager.
- `Candidate/Code/prepare.py`: initial selective stepping source transformations.
- `Candidate/Code/optimize.py`: deferred-cache copying, selected-only collision
  queries on extra steps, reduced job fan-out and redundant bounds work.
- `Candidate/Code/history.py`: actual timestep history for contact warm starts.
- `Candidate/pair-substeps.patch`: diff against BaselineSource, seven files.

This prototype changes private class layouts and native state serialization.
Do not Live Code it into Unreal or substitute its static executable for a proper
dependency rebuild. Current production Jolt source and installed DLLs were not
modified by this experiment.

## Measurements, without overstating them

Final seven-worker trials (100 synthetic 23-body/22-joint rigs; 46 bodies selected):

| Mode | Trial 1 ms | Trial 2 ms | Mean ms |
|---|---:|---:|---:|
| Whole world one step | 3.397 | 3.683 | 3.540 |
| Selected pair four steps | 5.972 | 6.749 | 6.360 |
| Whole world four steps | 12.150 | 14.280 | 13.215 |

Physics-only time: no Unreal frame, NN, authored PHAT, animation drive, rendering
or hit callback integration. The crowd is a synthetic articulated floor-contact
stress fixture with periodic impulses and sleeping disabled. **The two selected
rigs are separated in the timing crowd.** Pair interaction is checked separately,
not timed as a complete realistic fight. Seven workers plus caller; main thread
restricted to P-class logical processors 0–7 on this i5-12450H. Workers retain
normal scheduling. Host variance is visible. Do not extrapolate these numbers
directly to real gameplay FPS.

The global Unreal 1/2/4 benchmarks are a different workload (real NN and PHAT,
presentation/query publication). Read their report before comparing. Core
placement confounded early runs; controlled trials are marked PClass. They do
not establish robot-policy quality at a lower timestep.

Validated narrowly: 36 mass/restitution/welded-target cases, off-centre friction
and angular response, force/time accounting, promotion/demotion, selection refusal.
Selected two-rig 180-frame trace equals global four-step, including an independent
control linked against the installed project DLL. Disabled one-step control also
matches that DLL. Distant crowd probe matches one-step, not an all-state audit.

The three-second mixed-rate articulated boundary rollout diverges substantially
from uniform stepping (up to ~93 cm pose separation). That is not by itself a
blow-up, but **visual boundary behavior is not signed off**. The synthetic rigs
have nontrivial baseline joint error. Do not infer gameplay-quality acceptance
from finite numbers or conservation checks.

## Where to continue

First measure the remaining cost instead of claiming a fully established
bottleneck. No phase-by-phase profiler capture exists. The previous assistant's
explanation about shared-world work was based on source inspection and timings
of variants, not an attributed critical-path profile.

Concrete remaining work visible in source:

- Extra steps still build/dispatch a world-update job graph.
- Gravity/integration and active-constraint work still scan outside bodies/joints
  before skipping them.
- Island finalization still sees the full active-body population.
- `CarryDeferredContacts` enumerates/sorts/copies the deferred cache every extra
  step. This is a likely scaling cost, not a measured dominant culprit.
- Broadphase bookkeeping and allocation/synchronization are still shared-world
  work even though extra collision queries are filtered to selected bodies.

Use first-step versus extra-step critical-path timings, not a sum of overlapping
worker durations. Test scaling with crowd size while holding two selected rigs
fixed. Keep ordinary one-step as the key cost baseline; reporting only savings
against global four-step repeats the original misleading framing. No numerical
overhead target was approved, but +80% for two fighters was explicitly rejected.

Possible next avenues are compact selected work lists and preserving deferred
data without whole-cache copying, or a genuinely bounded local execution path.
These are suggestions, not implemented/proven solutions. Do not reintroduce
infinite-mass outsiders, silently promote third actors or remove collisions to
obtain an attractive timing result. Ask if the physics tradeoff changes.

## Reproduction

Run `Candidate/Bin/PairSubstepLab.exe interaction` for correctness checks,
without arguments for impacts, or `crowd 7` for the six timing trials. Run only
one benchmark process at a time. Check exit status and complete reports.

From this folder, rebuild the native candidate with:

```powershell
./Candidate/Build.ps1 -BuildDirectory C:/path/to/separate-build
python Candidate/Code/verify.py Candidate/Evidence
```

VS2022 C++ tools and CMake required. Original tested toolset:14.44.35207. The
candidate snapshot and patch recipe were checked against one another. The
exported executable was run and reproduced the recorded interaction output.

For the independent installed-DLL control, configure `Candidate/Code` with
`-DPAIRLAB_STOCK=ON` and `-DJolt_DIR=<this folder>/BaselineInstall/lib/cmake/Jolt`.
That build uses the bundled imported dependency and copies its DLL beside the
executable. Run its `interaction` mode and compare trace digests in
`ExperimentHistory/stock-interaction.jsonl`.

Canonical original workspace:
`C:/Users/singerie/Documents/Unreal Projects/Prophecy`.
Current native task source: `Tools/Jolt/PairSubstepLab`.
Work artifacts: `Intermediate/PairSubstepLab`.
No experiment process is intended to remain running after this handoff.
