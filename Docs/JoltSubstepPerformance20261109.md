# One, two and four Jolt substeps: articulated crowd benchmark

Measured on November 9, 2026 using the current normal UE 5.7 Development editor
build on the user's Intel Core i5-12450H laptop. This is an isolated CPU benchmark;
no gameplay assets, Blueprint wiring, saved settings or cloud training changed.

## One-step follow-up: controlled game-thread placement

Zero **actual** physics steps would not advance gravity, contacts or joints.
Zero **additional** substeps normally means one physics step per game frame.
The current robot minimum of four is independent and remains unchanged.

Three initial one-step repeats U/W/X varied from 14.98 to 34.98 ms world time.
Processor telemetry explains a major confound: U began 299/300 timed frames on
performance-class logical processors, while W and X began all 300 on efficiency
cores. The interleaved two-step control V used both classes and measured 26.31 ms.
These unrestricted runs pass physics checks but must not be pooled into a clean
substep comparison or compared directly with the earlier absolute timings.

The follow-up therefore used the existing `-PClassGameThread` benchmark option
for **all** variants, in order 1, 2, 4, 4, 2, 1. This restricts only the measured
game thread to logical processors 0–7 (OS efficiency class 1). The original
affinity was restored after every trial. Process/worker affinity, power policy,
priority and gameplay defaults were unchanged. All other workload settings and
the 300-frame steady timing window match the original series below.

| Mean of two trials per setting | 1 step / 60 Hz | 2 steps / 120 Hz | 4 steps / 240 Hz |
|---|---:|---:|---:|
| Complete Jolt step | 4.65 ms | 8.16 ms | 17.98 ms |
| CPU world tick | 18.85 ms | 22.71 ms | 35.68 ms |
| World trial-mean range | 15.80–21.89 ms | 19.81–25.62 ms | 35.15–36.20 ms |

**One step saves 3.87 ms / 17.0% world time relative to two in this series.**
The adjacent comparisons agree: PA/PB differ by 3.73 ms, PF/PE by 4.01 ms.
There is still host/worker/frequency variation: main-thread affinity alone does
not control the whole machine, and these means are not universal frame budgets.
Use this table for the same-placement 1/2/4 comparison; do not mix it with the
unrestricted results below. This does not validate learned robot behavior at 60 Hz.

All six controlled runs passed 360 measured-frame checks with 2,300 active
bodies, 2,200 joints, 180 NN steps and zero native faults. One-step runs each
delivered 52,833 physical hit callbacks. The observed step counts are 1/2/4;
no robot was present to impose its separate four-step minimum.

Evidence: `Saved/Benchmarks/SubstepsPClassComparison20261109.json` and raw
`substeps{1,2,4}_contact100_{PA,PB,PC,PD,PE,PF}_20261109.json.gz` (matching execution
order above). U/V/W/X diagnostics are retained too. All ten follow-up reports
were losslessly compressed from 1.52 GB to 190 MB with SHA256 readback verification;
manifest: `Saved/Benchmarks/OneStepArchiveManifest20261109.json`.

## Original unrestricted 2-versus-4 series

**Four substeps nearly double the Jolt step cost and increase total CPU world
time by 29.4% in this workload: an extra 11.01 ms per 60 Hz simulation frame.**

| Scope, mean over three independent trials | 2 substeps | 4 substeps | Increase |
|---|---:|---:|---:|
| Native physics update, including servo listener | 9.68 ms | 19.69 ms | 103.3% |
| Complete synchronous Jolt step, including preparation/capture | 10.48 ms | 20.53 ms | 95.8% |
| Total CPU world tick, including NN and presentation | 37.49 ms | 48.51 ms | 29.4% |

| Trial, execution order | Steps | World mean | World median | World p95 | Jolt mean |
|---|---:|---:|---:|---:|---:|
| O | 2 | 36.92 ms | 38.46 ms | 45.77 ms | 10.35 ms |
| P | 4 | 49.28 ms | 50.23 ms | 61.81 ms | 20.85 ms |
| Q | 4 | 48.71 ms | 49.27 ms | 58.94 ms | 20.61 ms |
| R | 2 | 37.12 ms | 37.50 ms | 45.06 ms | 10.36 ms |
| S | 2 | 38.44 ms | 39.08 ms | 48.88 ms | 10.75 ms |
| T | 4 | 47.52 ms | 47.85 ms | 58.08 ms | 20.12 ms |

Trial world means span 36.92–38.44 ms at two steps and 47.52–49.28 ms at four.
Paired increases are 33.5%, 31.2% and 23.6%; this supports a substantial cost,
not an exact universal factor. Both exceed the 16.67 ms CPU budget for 60 FPS
at this deliberately heavy 100-character load. Do not infer rendered FPS or a
per-character linear scaling law.

All six accepted reports contain 360 validated frames, exactly 2,300 active
bodies and 2,200 joints throughout, no native update error/fault, and 180 NN
updates / 18,000 physical-feedback samples. Each two-step run delivered 61,679
physical hit callbacks; each four-step run delivered 65,669. Different timestep
trajectories can change contact counts; workload dimensions and inputs were
otherwise identical. Feedback/render and query/body pose agreement passed.
These checks do **not** measure maximum joint-anchor error or floor penetration,
and do not establish that trained robot policies work at 120 Hz.

Machine-readable summary: `Saved/Benchmarks/SubstepsComparison20261109.json`.
Full reports: `Saved/Benchmarks/substeps{2,4}_contact100_{O,P,Q,R,S,T}_20261109.json.gz`
(matching pairs listed above). Logs and per-trial summaries remain beside them.
`Saved/Benchmarks/SubstepsArchiveManifest20261109.json` records raw SHA256 values;
every gzip was decompressed and hash-verified before removing its uncompressed
duplicate. All task reports, including failed setup diagnostics, were preserved
in about 133 MB instead of 1.07 GB. The comparison tool reads JSON or gzip JSON.

## Workload and interpretation

- 100 native UEFN articulated characters: 2,300 active rigid bodies, 2,200 joints,
  plus one static floor; all 88 skeleton bones presented per character.
- Actual CPU NN manager at 30 Hz, physical feedback, root movement queries,
  completed skeletal poses, native query publication and physical hit delivery.
- Game timestep fixed at 1/60 second. Only requested collision substeps differ:
  two means 120 Hz integration; four means 240 Hz integration. Each report checks
  the **observed** substep count on every measured frame.
- Existing contact-stress fixture: native Jolt floor raised 20 cm relative to
  the unchanged mover inputs. This is deliberate artificial floor-contact load,
  not a production floor change. Self/inter-character contacts and arbitrary
  downstream Blueprint hit handlers are outside this fixture.
- Seven Jolt workers, ORT intra-op one, original physical-feedback path,
  DuringPhysics scheduling, no-lock idle reads, native query padding 40 cm.
  Normal process priority; no CPU affinity or machine power settings changed.
- NullRHI, no rendering/audio. World time is elapsed CPU world-tick time including
  the NN and presentation. Jolt step includes servo preparation and capture;
  the narrower physics-update timer includes the native servo listener.
- 120 initial warmup frames, 360 validated measurement frames per process.
  The legacy fixture warms up in Chaos and then hands off to Jolt. Analysis
  excludes the first 60 post-handoff frames, comparing the remaining 300.
  Full raw timings are retained, including those excluded frames.
- Original series: six separate trials in order 2, 4, 4, 2, 2, 4. Other desktop applications remain
  open, so absolute timings include ordinary host contention. These are not
  shipping-build or GPU/rendered-FPS estimates, nor a robot-policy success test.

## Reproduction

Use `Tools/NN/RunSterilePhysicsBenchmark.ps1` with a unique label:

```powershell
& Tools/NN/RunSterilePhysicsBenchmark.ps1 -Count 100 -Warmup 120 -Samples 360 `
  -Repeats 1 -Methods NNJoltCrowd -FloorOnly -MovementOnly `
  -ContactFloorLiftCm 20 -HitEvents -TimingOnly -DuringPhysics -NoLockIdleReads `
  -JoltWorkerThreads 7 -OrtIntraOpThreads 1 -QueryTreePaddingCm 40 `
  -ApplyNativeQueryPadding -CollisionSubsteps 2 -Label UNIQUE_LABEL
```

Repeat with `-CollisionSubsteps 4`. The launcher refuses to disturb an existing
editor. `Tools/Jolt/CompareSubstepPerformance.py` rejects failed reports, incomplete
measurement windows, physics faults and mixed observed substep counts.

For the controlled follow-up, add `-PClassGameThread` consistently to **every**
variant and test `-CollisionSubsteps 1`, `2` and `4`. Do not aggregate trials with
different processor-placement policies.

## Harness repairs and validation scope

The retained September fixture needed updates for current startup behavior:

1. Disable editor Python startup in this isolated native benchmark process;
   the project's editor asset-metadata startup script requires an actual editor.
2. Disable `Prophecy.Jolt.DefaultPhysics` in benchmark BeginPlay, **before tick
   zero**. The fixture explicitly owns its Chaos-to-Jolt handoff; the newer
   gameplay auto-owner otherwise admits all characters during warmup. An
   `ExecCmds` override occurs too late. Normal gameplay retains its default.
3. Explicitly register the unused, non-ticking camera subtree retained by this
   fixture, preserving world transforms when detaching it from the moving root.
4. Add benchmark-only collision-substep selection and validate actual steps
   against the shared timestep helper rather than the old hardcoded one-step
   assumption.
5. Add explicit `-TimingOnly`: all measured physics/body/pose/query/NN/contact
   checks remain enabled; subsequent destructive lifecycle regression tests are
   outside this performance run. The unmodified post-measurement callback-removal
   test failed with `Callback removal did not finish a safe same-frame NN
   restoration.` This is recorded, not declared fixed or passed.

Early attempts A-H failed setup and provide no performance evidence. Trial I
completed measurement but failed the separate teardown regression; it is also
excluded from the accepted comparison. Final accepted trials use suffixes O-T.
