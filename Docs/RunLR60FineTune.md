# Original locomotion: runLR at 60 Hz

November 9, 2026. User explicitly confirmed 60 Hz physics and unchanged 30 Hz
policy, latest original walk/run/idle checkpoint, vanilla runLR only, no
perturbations. First establish whether frozen weights fail, assess sensible
timestep adjustments, then fine-tune if necessary. Retain the RTX 4000 Ada
allocation continuously for subsequent training; no scheduled GPU shutdown.

## Current status

### November 9 — checkpoint 330139 tested in production Jolt at 60 Hz

The live trainer stayed running. Latest verified backup at test start330139 was
downloaded locally, ZIP/SHA verified:
`d47995da28433bb2dd2aad4a8e4dffe071d76a220619eda558b893f46c8b3bb6`.
Trainer advanced330199→330639 during testing, final throughput36.7k transitions/s.
This is a pinned evaluation snapshot, not a claim about all subsequent weights.

Paired tests use32 evenly spaced reference starts per equipment stance, including
frame0, ten seconds each. The isolated Jolt fixture calls `Update(1/60,1)` exactly
twice per30Hz action. Loaded DLL path was inspected; its hash matches the installed
plugin gameplay copy. Production spherical32Hz limits,40/8 solver iterations,
actual rig/caps, drag, zero floor restitution, friction1 and per-point contact
opt-out are retained. No custom MuJoCo solver or selective-substeps prototype.

Strict authored-clock tracking: **Jolt63/64 (98.4375%)**, CPU MuJoCo62/64 (96.875%).
Jolt unarmed31/32, drawn32/32; MuJoCo31/32 in each stance. Jolt's sole failure is
unarmed phase0.53125 at tick14: left-foot collider-center error27.1029cm exceeds
the unchanged27cm sphere. MuJoCo fails different starts: unarmedphase0.5625 at
tick4/right foot27.071cm; drawnphase0.65625 at tick3/left foot29.774cm. Do not call
these the same failure or claim zero transfer-specific misses. CPU/GPU physics
are not claimed bit-identical.

Gameplay feeds back predicted next-phase. A separate8-phase-per-stance suite plus
those three difficult starts gives **19/19 ten-second runs without falling**.
Criterion: pelvis>=0.6m throughout and>1m commanded travel. This does not require
staying inside spheres around an independently advancing authored clock: some
feedback runs exceed those spheres while continuing to run. Native Jolt/CPU-policy
test, **not actual Unreal-world/NNE integration**. Fully enforced limits from
reset; admission blending, obstacles, interactions and other motions untested.

Export trap: old `Tools/Robotics/PreparePolicies.py` clips every action to2*pi,
but this checkpoint has larger per-axis command bounds. About2.6% of commands
in the first feedback examples exceed that old cap. Prepared
`Saved/MimicKitRunLR60/jolt60/runlr60_330139.onnx` preserves saved bounds,
normalizers and normalized next-phase output. ONNX Runtime/PyTorch256 synthetic
two-sigma vectors: maximum action error0.0007191rad/s, phase4.57e-6. Not installed;
future integration must retain these bounds instead of reusing the fixed-cap
exporter verbatim. No torque/gain rescaling, gameplay assets/settings/DLL/editor
changes, cloud trainer restart or allocation interruption.

Evidence: `Saved/MimicKitRunLR60/jolt60/report.json`, per-case NPZ trajectories,
`{jolt,mujoco,jolt-gameplay,jolt-gameplay-edge}-results.json`, `build.json`,
`loaded-jolt-module.json`, `checkpoint.json`, `export.json`. Reproducer:
`Labs/MimicKitTraining/test_runlr60_jolt.py`. Uses the frozen training environment's
observations/targets/done code with a Jolt step adapter. Jolt normalizes incoming
float32 authored quaternions; initial rotations are compared after normalization,
positions/velocities still checked at1e-5. FK-to-joint observation roundoff recorded
per case and bounded below0.002 SI units; no termination threshold was relaxed.

Production `20261109_032214_runLR_60hz_vanilla_2048` is verified running from
untouched329638. Full2048world preflight passed two finite discarded PPO updates.
Production advanced329659->329689, approximately37.8ktransitions/s. First new
checkpoint329639 passed independent persistent readback:
`85ac2df89f1faecbb518ea42d11871866dafcad6489a4aa40e4f924b39285f3e`.
Owned RTX 4000 Ada `agvm1bwopoo431`, Secure $0.28/hour. The separate slow-loco
pod `afp0gy42twdg26` is untouched. Capacity succeeded on the second attempt;
no availability schedule needed. Do not release the owned GPU between tests.

Checkpoint329638,14,561,116,160samples, original October30 run190537.
SHA256 `92db8d1861390fe1dcbbe018ba055c4b56dfdcfe7ce04765417b2a0fe1e84f6a`.
Persistent latest manifest, local ZIP CRC/hash, and pod download SHA/CRC match.
Original archive remains immutable. Not a slow-loco or recovery checkpoint.

State, plan, package and evidence: `Saved/MimicKitRunLR60`.
Helpers: `Labs/MimicKitTraining/{prepare_runlr60,operate_runlr60,
preflight_runlr60,runlr60_metrics}.py`.

## Physics and policy contract

Both native model timestep and Newton engine microstep count change together:
2 physics steps per30Hz policy tick at60Hz instead of8at240Hz. Never claim a
launch-config-only change is enough; native model configuration was hard-coded.
Velocity commands remain rad/s, torque caps Nm, and velocity-motor gains retain
their physical units. No blanket x4 action/torque scaling. Policy cadence,
observation/action normalizers, phase encoding, reward cadence, gamma/lambda,
noise, optimizer state, learning rates and joint limits remain unchanged.

MuJoCo implicitfast, Newton solver and elliptic contacts remain. Positive solref
is timestep-sensitive: refsafe bounds its time constant by2dt, so contact.0175s
and joint-limit.02s become effectively softer at60Hz in the naive candidate.
The selected measured adjustment converts positive entries into equivalent
direct-format negative pairs: `[-1/(timeconst²*dampratio²), -2/timeconst]`.
Already-negative entries stay unchanged. Contact/limit stiffness and damping
therefore retain the original continuous-time values. The global refsafe flag
is unchanged, but direct-format entries bypass its timeconstant clamp. This is
not a guarantee of stability at arbitrary timesteps;60Hz was measured and full
PPO preflight passed. No extra physics steps are hidden. Independent readback
confirms identical motor gains, caps and passive damping and exact solref
conversion (`scaling-audit.json`). Authoritative
reference: https://mujoco.readthedocs.io/en/3.8.0/modeling.html#solver-parameters

Existing physics dispatch optimizations are retained with intercept counts
derived from actual substeps. The old reward/done graph path assumes AE buffers
and is bypassed for this no-AE task; ordinary physics still uses CUDA graphs.
All changes are isolated to the prepared package. No gameplay frequency,
Blueprint, robot minimum, live Unreal state or production Jolt DLL changed.
MuJoCo results alone do not certify60Hz Jolt transfer.

## Sampling and telemetry

All2048 training worlds are unperturbed runLR, half unarmed/half drawn. Full
original motion library stays loaded to preserve action bounds/normalization;
only the two exact LR motions receive world assignments. Other motions get no
training rows. Original reference-pose/velocity random-phase starts are retained;
no kicks, yaw/pose/velocity perturbations, recovery rows, idle rows or AE inference.
All existing vanilla losses and failure rules are retained.

Frozen-policy baseline:32fixed start phases per stance, includingframe0,
first episode per world, deterministic actions,10seconds per episode. Original
240Hz control passes64/64. Naive60Hz passes0/64,mean1.643s; preserved stiffness
passes24/64,mean5.219s. Full2048world selected baseline passes34.7168%,mean5.1067s.
GPU batching/nondeterminism changes some outcomes despite the same64unique
starts, so use the full-batch baseline for subsequent learning comparisons.
Repeated episodes from quickly
failing worlds are excluded from the evaluation denominator.

The dedicated `runLR_eval` completion and survival cards use samples since this
fine-tune, not14.56B historical samples. Step0 is the frozen60Hz baseline.
Training counters every10updates; deterministic evaluation every100updates.
Evaluation completes one first episode in every world;2048worlds repeat64distinct
start scenarios.100% means all completed10seconds under the existing failure
rules, not proof of all-motion generalization or Unreal compatibility.

Dedicated TensorBoard: http://127.0.0.1:8040/
Filter `^runLR_eval/(unarmed|drawn)_completion_percent$` for just two curves,
without smoothing. Both HTTP scalar arrays verified with step0 and first-update
points. Initially33.84% combined completion after one update; at329739 (first
100-update evaluation interval), **87.5% for both unarmed and drawn**, combined
mean survival8.7604s. Latest status329759,37.86ktransitions/s, finite/running.
This is measured improvement on these fixed scenarios, not full mastery or a
60Hz Jolt validation. Existing TB8035 and its other experiment are unchanged.
New local bridge uses30second incremental polling and receives no checkpoints.
Replays are four rows using the existing evaluation, no extra rollout worker.

Before production, full-batch PPO, untouched resume SHA, advancing iterations,
persistent backups and TensorBoard were verified. Keep GPU allocated on any
setup failure, preserve evidence, and report an actionable failure rather than
silently releasing it.
