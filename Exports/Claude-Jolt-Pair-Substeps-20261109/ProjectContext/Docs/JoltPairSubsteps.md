# Two-fighter selective stepping — November 9 native prototype

**Latest decision: performance rejected; continue with Claude.** The +79.7%
cost over ordinary one-step for only two selected fighters is not acceptable to
the user. The objective remains unmet; passing native correctness checks is not
performance or gameplay approval. Start with
`Exports/Claude-Jolt-Pair-Substeps-20261109/START_HERE.md`. That consolidated folder
includes baseline source/install, current candidate, every retained experiment
log/result and the prior Unreal benchmarks. Training is deferred. No attributed
phase profile exists yet; source-based bottleneck suggestions remain hypotheses.

User requested only the designated two fighters be promoted during a hit, without
automatic third-actor coordination, accepting approximately one outer-tick delay
at the boundary. User then asked to preserve outsiders' normal mass response.

Implemented an **isolated shared-world Jolt prototype**. Selected fighters and
static scenery solve at 240 Hz; contacts with other dynamic bodies resolve at
60 Hz together with those bodies' joints. No kinematic/infinite-mass replacement
and no automatic promotion. The earlier attempt to solve boundary contacts faster
than outside joints changed rebounds and was rejected.

Native synthetic crowd, 100 articulated rigs / 2,300 active bodies / 2,200 joints,
two repeats each, seven workers: **3.54 ms one-step, 6.36 ms pair-only, 13.22 ms
global four-step**. Pair-only saves **51.9% versus four-step**, but still costs
**79.7% over one-step**. These are physics-only native timings, not the previous
Unreal PHAT/NN benchmark or a measured game-frame improvement.

Mass, welded-target rebound, friction/angular response, explicit integration
cadence/force accounting, promotion/demotion and selection-refusal checks pass.
The selected articulated pair's full trace equals the installed project DLL's
four-step trace. Disabled baselines also match the installed DLL. An unselected
crowd probe matches one-step exactly. Chaotic boundary trajectories differ;
actual gameplay appearance and third-body penetration are not signed off.

**Hand-off folder:** `Exports/JoltPairSubsteps20261109/`, starting at `HANDOFF.md`.
Includes code, complete isolated native source snapshot, exact seven-file patch,
build script, executable, raw evidence and SHA256 manifest. Canonical development
files are `Tools/Jolt/PairSubstepLab/`; work/builds are under
`Intermediate/PairSubstepLab/`. The source recipe reproduced all patched files.

**Not installed in Unreal.** Production Jolt source/DLLs, Blueprint wiring,
assets, active sessions, global robot minimum and training were untouched. Do not
swap this dependency into gameplay based only on lab checks. Follow the handoff's
drive-timestep, native-layout/rebuild, body-selection, unsupported-feature and
actual punch-scene integration checklist. This is a tested prototype for the
receiving agents, not a universally accepted runtime solver.
